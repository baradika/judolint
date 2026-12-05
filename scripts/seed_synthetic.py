"""Insert synthetic candidates into the configured database for manual API testing.

Usage: ``python -m scripts.seed_synthetic``. Idempotent: re-running does not
duplicate rows. All domains use the reserved ``.test`` TLD and are not real sites.
"""

from __future__ import annotations

from judolint import ANALYSIS_VERSION
from judolint.config import get_settings
from judolint.constants import ClassificationLabel, ClassificationSource, ReviewStatus
from judolint.db import configure_database, get_session_factory, init_db
from judolint.models import Candidate, Classification, Evidence, ScrapedPage

SAMPLES = [
    {
        "url": "https://contoh-positif.test/",
        "label": ClassificationLabel.HIGH_CONFIDENCE_GAMBLING,
        "title": "Contoh Positif",
        "excerpt": "Situs judi online dengan deposit QRIS dan withdraw cepat.",
        "indicators": ["judi online", "deposit qris", "withdraw"],
        "categories": ["direct", "transaction", "monetary"],
    },
    {
        "url": "https://contoh-netral.test/",
        "label": ClassificationLabel.NON_GAMBLING,
        "title": "Contoh Netral",
        "excerpt": "Toko buku dan alat tulis untuk pelajar.",
        "indicators": [],
        "categories": [],
    },
]


def main() -> None:
    settings = get_settings()
    configure_database(settings.database_url)
    init_db()
    session = get_session_factory()()

    created = 0
    for sample in SAMPLES:
        normalized = sample["url"].split("://", 1)[1].rstrip("/")
        existing = (
            session.query(Candidate)
            .filter(Candidate.normalized_url == normalized)
            .one_or_none()
        )
        if existing is not None:
            continue
        candidate = Candidate(
            original_url=sample["url"],
            normalized_url=normalized,
            fetch_url=sample["url"],
            host=normalized,
            path="/",
            source_count=1,
            review_status=ReviewStatus.NEEDS_REVIEW,
        )
        session.add(candidate)
        session.flush()
        classification = Classification(
            candidate_id=candidate.id,
            source=ClassificationSource.RULES,
            classification=sample["label"],
            confidence_score=0.75,
            supporting_evidence=[sample["excerpt"]],
            matched_indicators=sample["indicators"],
            source_urls=[sample["url"]],
            requires_human_review=True,
            analysis_version=ANALYSIS_VERSION,
            is_current=True,
        )
        session.add(classification)
        session.flush()
        candidate.latest_classification_id = classification.id
        session.add(
            ScrapedPage(
                candidate_id=candidate.id,
                url=sample["url"],
                final_url=sample["url"],
                http_status=200,
                content_type="text/html",
                title=sample["title"],
                text_content=sample["excerpt"],
                content_hash="synthetic",
            )
        )
        session.add(
            Evidence(
                candidate_id=candidate.id,
                kind="keyword",
                excerpt=sample["excerpt"],
                source_url=sample["url"],
                matched_keywords=sample["indicators"],
                indicator_categories=sample["categories"],
                analysis_version=ANALYSIS_VERSION,
            )
        )
        created += 1

    session.commit()
    session.close()
    print(f"{created} kandidat sintetis ditambahkan")


if __name__ == "__main__":
    main()
