"""Submission package generation aligned with Hackathon 303.

One submission is a seed domain plus claims.json and a text dossier PDF. Item
codes follow CONTEXT.md (the official list). Pages are numbered physically, cover
is page 1, the copied claims block is page 2, evidence starts at page 3.
"""

from __future__ import annotations

import json
import os
import re
from datetime import timezone

from . import ANALYSIS_VERSION
from .config import Settings
from .models import Candidate, Classification, Evidence, ScrapedPage

VALID_CATEGORIES = {"judol", "penipuan", "ilegal_lain", "tidak_yakin"}

ITEM_KEYWORDS: dict[str, list[str]] = {
    "EVID_KEYWORD": ["slot", "togel", "judi", "rtp", "maxwin", "gacor", "jackpot", "scatter", "pasaran"],
    "LINK_ALT": ["link alternatif", "alternatif", "mirror"],
    "LEGAL_CLAIM": ["18+", "tos", "terms", "lisensi", "license", "syarat", "ketentuan", "bertanggung jawab"],
    "ADS_NETWORK": ["adsense", "googlesyndication", "doubleclick", "ad network"],
    "ADS_AUDIT": ["googletagmanager", "gtm-", "google-analytics", "facebook pixel", "fbq("],
    "ADS_REDIRECT": ["redirect", "affiliate", "?ref=", "go/"],
    "ADS_STORE": ["play.google.com", "apkpure", "unduh apk", ".apk"],
    "PAY_BANK": ["deposit bank", "rekening", "bca", "bni", "bri", "mandiri", "cimb", "permata", "danamon"],
    "PAY_EWALLET": ["dana", "ovo", "gopay", "shopeepay", "linkaja", "e-wallet", "ewallet"],
    "PAY_QRIS": ["qris", "nmid"],
    "PAY_VA": ["virtual account", "nomor va", "prefix va", " va "],
}

REF_REQUIRED_ITEMS = {"ACT_TICKET", "ACT_ADUAN", "ACT_ACK"}
DEFAULT_TOOLS = ["judolint", "tavily", "searxng", "crt.sh"]
DEFAULT_AI = ["deepseek/deepseek-v4.1-flash:uncensored via Netra (api.netraruntime.com)"]


def _text(value: str) -> str:
    return (value or "").encode("latin-1", "replace").decode("latin-1")


def _safe_name(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", value)


def _normalize_seed(host: str) -> str:
    seed = (host or "").lower().strip()
    if seed.startswith("www."):
        seed = seed[4:]
    return seed.split("/", 1)[0]


def _build_topics(candidate: Candidate, pages: list[ScrapedPage], evidence: list[Evidence]) -> list[dict]:
    topics: list[dict] = []
    for page in pages:
        if page.text_content:
            topics.append(
                {
                    "title": page.title or candidate.host,
                    "source_url": page.final_url or candidate.original_url,
                    "kind": "page",
                    "text": page.text_content,
                }
            )
    if not topics:
        for record in evidence:
            if record.excerpt:
                topics.append(
                    {
                        "title": candidate.host,
                        "source_url": record.source_url or candidate.original_url,
                        "kind": record.kind,
                        "text": record.excerpt,
                    }
                )
    return topics


def detect_claims(candidate: Candidate, pages: list[ScrapedPage], evidence: list[Evidence], topics: list[dict]) -> list[dict]:
    claims: list[dict] = []
    seen: set[str] = set()

    def add(code: str, page: int) -> None:
        if code in seen or len(claims) >= 40:
            return
        seen.add(code)
        claims.append({"item_code": code, "evidence_page": page})

    if topics:
        add("EVID_BASIC", 3)
        if any(page.http_status for page in pages):
            add("EVID_ACTIVE", 3)

    combined = " ".join(topic["text"].lower() for topic in topics)
    combined += " " + " ".join(
        " ".join(record.matched_keywords or []) for record in evidence
    ).lower()

    for code, keywords in ITEM_KEYWORDS.items():
        page_number = None
        for index, topic in enumerate(topics):
            haystack = topic["text"].lower()
            if any(keyword in haystack for keyword in keywords):
                page_number = index + 3
                break
        if page_number is None and any(keyword in combined for keyword in keywords):
            page_number = 3
        if page_number is not None:
            add(code, page_number)

    return claims


def generate_submission_package(
    session,
    settings: Settings,
    candidate: Candidate,
    contact: str | None = None,
    cluster: list[str] | None = None,
    tools_used: list[str] | None = None,
    ai_used: list[str] | None = None,
    category_claim: str = "judol",
    team: str | None = None,
    submission_id: str | None = None,
) -> dict:
    from sqlalchemy import select

    if category_claim not in VALID_CATEGORIES:
        category_claim = "judol"

    classification = session.execute(
        select(Classification)
        .where(Classification.candidate_id == candidate.id, Classification.is_current.is_(True))
        .limit(1)
    ).scalar_one_or_none()
    pages = list(
        session.execute(select(ScrapedPage).where(ScrapedPage.candidate_id == candidate.id)).scalars()
    )
    evidence = list(
        session.execute(select(Evidence).where(Evidence.candidate_id == candidate.id)).scalars()
    )
    sources = list(candidate.sources)

    topics = _build_topics(candidate, pages, evidence)
    claims = detect_claims(candidate, pages, evidence, topics)

    seed = _normalize_seed(candidate.host)
    package_dir = os.path.abspath(os.path.join(settings.output_dir, "packages", _safe_name(seed)))
    os.makedirs(package_dir, exist_ok=True)

    found_at = candidate.first_seen_at
    if found_at.tzinfo is None:
        found_at = found_at.replace(tzinfo=timezone.utc)

    claims_doc: dict = {
        "seed_domain": seed,
        "category_claim": category_claim,
        "found_at": found_at.isoformat(),
        "claims": claims,
        "cluster_claim": cluster or [],
        "tools_used": tools_used or DEFAULT_TOOLS,
        "ai_used": ai_used or DEFAULT_AI,
    }
    if submission_id:
        claims_doc["submission_id"] = submission_id
    if team:
        claims_doc["team"] = team
    if contact or settings.contact_email:
        claims_doc["contact"] = contact or settings.contact_email

    claims_json = json.dumps(claims_doc, ensure_ascii=False, indent=2)
    claims_path = os.path.join(package_dir, "claims.json")
    with open(claims_path, "w", encoding="utf-8") as handle:
        handle.write(claims_json)

    pdf_path = os.path.join(package_dir, "dossier.pdf")
    _write_pdf(
        pdf_path,
        candidate,
        seed,
        category_claim,
        classification,
        sources,
        claims_doc,
        topics,
    )

    return {
        "seed_domain": seed,
        "claims_path": claims_path,
        "pdf_path": pdf_path,
        "claim_count": len(claims),
        "page_count": len(topics) + 3,
        "classification": classification.classification if classification else None,
        "analysis_version": ANALYSIS_VERSION,
    }


def _write_pdf(path, candidate, seed, category, classification, sources, claims_doc, topics) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    def write(height: float, text: str, size: float = 10, style: str = "", font: str = "Helvetica") -> None:
        pdf.set_font(font, style, size)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, height, _text(text), new_x="LMARGIN", new_y="NEXT")

    pdf.add_page()
    write(9, f"Dossier Bukti: {seed}", size=16, style="B")
    write(6, f"Kategori: {category}", size=10)
    write(6, f"URL: {candidate.original_url}")
    write(6, f"Host: {seed}")
    write(6, f"Status review: {candidate.review_status}")
    if classification:
        write(6, f"Klasifikasi: {classification.classification} (skor {classification.confidence_score})")
    write(6, f"Waktu temuan: {candidate.first_seen_at}")
    pdf.ln(2)
    write(8, "Tabel klaim", size=12, style="B")
    for claim in claims_doc["claims"]:
        write(5, f"- {claim['item_code']} (halaman {claim['evidence_page']})")
    pdf.ln(2)
    write(6, "Pernyataan integritas: seluruh bukti diambil dari halaman publik, tanpa akses tidak sah. "
              "AI membantu verifikasi dan penyusunan dossier.", size=9)

    pdf.add_page()
    write(9, "claims.json", size=13, style="B")
    write(4.5, json.dumps(claims_doc, ensure_ascii=False, indent=2), size=8, font="Courier")

    for index, topic in enumerate(topics):
        pdf.add_page()
        write(8, f"Bukti {index + 1}: {topic['title']}", size=12, style="B")
        write(5, f"URL: {topic['source_url']}", size=9)
        write(5, f"Jenis: {topic['kind']}", size=9)
        pdf.ln(1)
        write(4.5, topic["text"][:4000], size=8, font="Courier")

    pdf.add_page()
    write(9, "Metode", size=13, style="B")
    write(6, "Discovery memakai Tavily dan SearXNG. Klasifikasi memakai aturan deterministik, "
             "lalu DeepSeek untuk kasus ambigu. Subdomain diambil dari Certificate Transparency (crt.sh).", size=10)
    write(6, f"AI: {', '.join(claims_doc['ai_used'])}", size=10)
    write(6, f"Tools: {', '.join(claims_doc['tools_used'])}", size=10)
    pdf.ln(2)
    write(8, "Sumber discovery", size=11, style="B")
    for source in sources[:20]:
        write(5, f"- {source.provider}: {source.query_text} | {source.title or ''}", size=9)

    pdf.output(path)
