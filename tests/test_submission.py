import json
import os

from judolint.models import Candidate, Classification, Evidence, ScrapedPage
from judolint.submission import detect_claims, generate_submission_package


def make_candidate(session, url="https://judol.test/", host="judol.test", with_page=True):
    candidate = Candidate(
        original_url=url,
        normalized_url=host,
        fetch_url=url,
        host=host,
        path="/",
        source_count=1,
    )
    session.add(candidate)
    session.flush()
    session.add(
        Classification(
            candidate_id=candidate.id,
            source="rules",
            classification="HIGH_CONFIDENCE_GAMBLING",
            confidence_score=0.9,
            is_current=True,
        )
    )
    if with_page:
        session.add(
            ScrapedPage(
                candidate_id=candidate.id,
                url=url,
                final_url=url,
                http_status=200,
                content_type="text/html",
                title="Slot Judol",
                text_content=(
                    "Situs judi online. Deposit bank BCA 1234567890, e-wallet DANA, QRIS NMID 936009. "
                    "Link alternatif dan bonus new member."
                ),
                content_hash="h1",
            )
        )
    session.add(
        Evidence(
            candidate_id=candidate.id,
            kind="keyword",
            excerpt="Deposit bank BCA dan QRIS NMID",
            source_url=url,
            matched_keywords=["judi online", "deposit bank"],
            indicator_categories=["direct", "transaction"],
        )
    )
    session.commit()
    return candidate


def test_detect_claims_from_page(session):
    candidate = make_candidate(session)
    pages = list(session.query(ScrapedPage).all())
    evidence = list(session.query(Evidence).all())
    topics = [{"title": "t", "source_url": "u", "kind": "page", "text": pages[0].text_content}]
    claims = detect_claims(candidate, pages, evidence, topics)
    codes = {claim["item_code"] for claim in claims}
    assert "EVID_BASIC" in codes
    assert "EVID_ACTIVE" in codes
    assert "PAY_BANK" in codes
    assert "PAY_QRIS" in codes
    assert "LINK_ALT" in codes
    assert all(claim["evidence_page"] <= len(topics) + 3 for claim in claims)


def test_generate_submission_package(session, settings):
    candidate = make_candidate(session)
    result = generate_submission_package(
        session,
        settings,
        candidate,
        contact="ketua@example.com",
        category_claim="judol",
        team="Tim Uji",
    )

    assert os.path.isfile(result["claims_path"])
    assert os.path.isfile(result["pdf_path"])

    doc = json.load(open(result["claims_path"], encoding="utf-8"))
    assert doc["seed_domain"] == "judol.test"
    assert doc["category_claim"] == "judol"
    assert doc["contact"] == "ketua@example.com"
    assert doc["team"] == "Tim Uji"
    assert doc["ai_used"][0].startswith("deepseek")
    assert 1 <= len(doc["claims"]) <= 40
    codes = [claim["item_code"] for claim in doc["claims"]]
    assert len(codes) == len(set(codes))

    with open(result["pdf_path"], "rb") as handle:
        assert handle.read(5).startswith(b"%PDF")


def test_seed_domain_normalized(session, settings):
    candidate = make_candidate(session, url="https://www.Situs.test/", host="www.situs.test", with_page=False)
    result = generate_submission_package(session, settings, candidate)
    assert result["seed_domain"] == "situs.test"
