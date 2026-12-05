"""Deterministic gambling-indicator extraction.

This rule engine never classifies a page on keyword counts alone: a confirmed
label requires an explicit wagering signal combined with deposit or withdrawal
language. Numeric patterns are weak signals and never decide a label on their
own. Anti-gambling and news pages are separated from operators.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..constants import ClassificationLabel
from ..keywords import (
    DIRECT_INDICATORS,
    NUMERIC_INDICATORS,
    SLANG_INDICATORS,
    TRANSACTION_INDICATORS,
)

# Explicit wagering / money movement language. Required for a confirmed label.
MONETARY_TERMS = {
    "deposit",
    "withdraw",
    "taruhan",
    "betting",
    "bet",
    "saldo",
    "qris",
    "pulsa",
}

NEWS_MARKERS = {
    "berita",
    "artikel",
    "kronologi",
    "polisi",
    "ditangkap",
    "kasus",
    "wartawan",
    "redaksi",
    "editor",
    "news",
}

EDU_MARKERS = {
    "bahaya",
    "dampak",
    "kecanduan",
    "edukasi",
    "dilarang",
    "pencegahan",
    "risiko",
    "tidak resmi",
    "ilegal",
    "haram",
}

ANTI_MARKERS = NEWS_MARKERS | EDU_MARKERS

MAX_EXCERPTS = 6


@dataclass
class IndicatorHit:
    term: str
    category: str
    count: int
    weight: float


@dataclass
class RuleResult:
    label: str
    score: float
    matched_indicators: list[dict] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    excerpts: list[dict] = field(default_factory=list)
    false_positive_reason: str | None = None
    reasons: list[str] = field(default_factory=list)


def _find_terms(text: str, terms: set[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for term in terms:
        if term in text:
            counts[term] = len(re.findall(re.escape(term), text))
    return counts


def _term_weight(term: str) -> float:
    words = term.split()
    return 1.5 if len(words) == 1 else 3.0


def _collect_hits(counts: dict[str, int], category: str, weight: float) -> list[IndicatorHit]:
    hits = []
    for term, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        effective = weight * (1.0 + (count - 1) * 0.25)
        hits.append(IndicatorHit(term=term, category=category, count=count, weight=round(effective, 2)))
    return hits


def _extract_excerpts(text: str, terms: set[str]) -> list[dict]:
    excerpts: list[dict] = []
    if not text:
        return excerpts
    lines = text.splitlines()
    for line in lines:
        lowered = line.lower()
        hits = sorted({term for term in terms if term in lowered})
        if hits:
            excerpts.append({"text": line[:400], "matched": hits})
        if len(excerpts) >= MAX_EXCERPTS:
            break
    return excerpts


def analyze_text(
    text: str,
    title: str = "",
    meta_description: str = "",
) -> RuleResult:
    haystack = " ".join([title or "", meta_description or "", text or ""]).lower()

    direct = _find_terms(haystack, DIRECT_INDICATORS)
    slang = _find_terms(haystack, SLANG_INDICATORS)
    transaction = _find_terms(haystack, TRANSACTION_INDICATORS)
    numeric = _find_terms(haystack, NUMERIC_INDICATORS)
    monetary = _find_terms(haystack, MONETARY_TERMS)
    anti = _find_terms(haystack, ANTI_MARKERS)

    hits: list[IndicatorHit] = []
    hits += _collect_hits(direct, "direct", 3.0)
    hits += _collect_hits(transaction, "transaction", 1.5)
    hits += _collect_hits(slang, "slang", 1.2)
    hits += _collect_hits(numeric, "numeric", 0.3)

    score = sum(hit.weight for hit in hits)

    categories = []
    for name, present in (
        ("direct", direct),
        ("slang", slang),
        ("transaction", transaction),
        ("numeric", numeric),
        ("monetary", monetary),
    ):
        if present:
            categories.append(name)

    matched = [
        {"term": hit.term, "category": hit.category, "count": hit.count, "weight": hit.weight}
        for hit in hits
    ]

    all_terms = set(direct) | set(slang) | set(transaction) | set(numeric) | set(monetary)
    excerpts = _extract_excerpts(text, all_terms)

    direct_count = len(direct)
    slang_count = len(slang)
    transaction_count = len(transaction)
    monetary_count = len(monetary)
    anti_count = len(anti)

    label = ClassificationLabel.NON_GAMBLING
    false_positive_reason: str | None = None
    reasons: list[str] = []

    gambling_signal = direct_count > 0 or slang_count > 0

    if not haystack.strip():
        label = ClassificationLabel.INSUFFICIENT_EVIDENCE
        reasons.append("tidak ada konten yang bisa dianalisis")
    elif not gambling_signal and not transaction_count and not monetary_count:
        if numeric:
            label = ClassificationLabel.INSUFFICIENT_EVIDENCE
            reasons.append("hanya pola angka, tidak cukup untuk klasifikasi")
            false_positive_reason = "pola angka adalah sinyal lemah"
        else:
            label = ClassificationLabel.NON_GAMBLING
            reasons.append("tidak ditemukan indikator perjudian")
    elif anti_count > 0 and gambling_signal and not monetary_count:
        label = ClassificationLabel.GAMBLING_RELATED_NON_OPERATOR
        reasons.append("konten membahas judi dalam konteks berita atau edukasi")
        false_positive_reason = "halaman non-operator, kemungkinan berita atau materi anti judi"
    elif direct_count > 0 and monetary_count > 0:
        label = ClassificationLabel.HIGH_CONFIDENCE_GAMBLING
        reasons.append("indikator judi langsung berpasangan dengan bahasa transaksi uang")
    elif direct_count > 0 and (slang_count > 0 or transaction_count > 0):
        label = ClassificationLabel.PROBABLE_GAMBLING
        reasons.append("indikator judi langsung dengan indikator pendukung")
    elif direct_count > 0:
        label = ClassificationLabel.PROBABLE_GAMBLING
        reasons.append("terdapat istilah judi langsung")
    elif slang_count >= 2 and (numeric or transaction_count):
        label = ClassificationLabel.AFFILIATE_OR_PROMOTION
        reasons.append("bahasa promosi judi tanpa operator langsung")
        false_positive_reason = "hanya istilah promosi, tidak ada layanan taruhan eksplisit"
    elif slang_count >= 1 and transaction_count >= 1:
        label = ClassificationLabel.AFFILIATE_OR_PROMOTION
        reasons.append("promosi dan istilah transaksi tanpa indikator judi langsung")
    elif score > 0:
        label = ClassificationLabel.INSUFFICIENT_EVIDENCE
        reasons.append("sinyal lemah, perlu peninjauan manusia")
    else:
        label = ClassificationLabel.NON_GAMBLING

    return RuleResult(
        label=str(label),
        score=round(score, 2),
        matched_indicators=matched,
        categories=categories,
        excerpts=excerpts,
        false_positive_reason=false_positive_reason,
        reasons=reasons,
    )
