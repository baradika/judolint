"""Generate synthetic example exports: ``python -m scripts.seed_demo``.

Writes example submission files under ``examples/`` using clearly synthetic
``.test`` domains. It never touches the production database.
"""

from __future__ import annotations

import os
import tempfile

from judolint import ANALYSIS_VERSION
from judolint.config import Settings
from judolint.constants import ClassificationLabel, ClassificationSource, ReviewStatus
from judolint.db import configure_database, init_db
from judolint.export import SubmissionExporter
from judolint.models import Candidate, Classification, Evidence, HumanReview, ScrapedPage

EXAMPLES_DIR = os.path.abspath("examples")

CANDIDATES = [
    {
        "url": "https://situs-uang.test/",
        "normalized": "situs-uang.test",
        "label": ClassificationLabel.HIGH_CONFIDENCE_GAMBLING,
        "review": ReviewStatus.APPROVED,
        "title": "Slot Deposit QRIS",
        "excerpt": "Situs judi online dengan deposit QRIS dan withdraw harian.",
        "indicators": ["judi online", "deposit qris", "withdraw"],
        "categories": ["direct", "transaction", "monetary"],
    },
    {
        "url": "https://www.situs-uang.test/",
        "normalized": "situs-uang.test-varian",
        "label": ClassificationLabel.HIGH_CONFIDENCE_GAMBLING,
        "review": ReviewStatus.APPROVED,
        "title": "Slot Deposit QRIS varian",
        "excerpt": "Halaman varian untuk contoh duplikat lokal.",
        "indicators": ["judi online"],
        "categories": ["direct"],
    },
    {
        "url": "https://promo-maxwin.test/",
        "normalized": "promo-maxwin.test",
        "label": ClassificationLabel.PROBABLE_GAMBLING,
        "review": ReviewStatus.APPROVED,
        "title": "Promo Maxwin",
        "excerpt": "Link alternatif slot gacor dan bonus new member.",
        "indicators": ["slot gacor", "bonus new member"],
        "categories": ["slang", "transaction"],
    },
    {
        "url": "https://kabar-judi.test/",
        "normalized": "kabar-judi.test",
        "label": ClassificationLabel.GAMBLING_RELATED_NON_OPERATOR,
        "review": ReviewStatus.NEEDS_REVIEW,
        "title": "Berita penangkapan judi online",
        "excerpt": "Polisi menangkap pelaku judi online di Jakarta.",
        "indicators": ["judi online"],
        "categories": ["direct", "news"],
    },
    {
        "url": "https://toko-roti.test/",
        "normalized": "toko-roti.test",
        "label": ClassificationLabel.NON_GAMBLING,
        "review": ReviewStatus.NEEDS_REVIEW,
        "title": "Toko Roti",
        "excerpt": "Menjual roti dan pastry segar setiap hari.",
        "indicators": [],
        "categories": [],
    },
]


def main() -> None:
    db_path = os.path.join(tempfile.mkdtemp(prefix="judolint-demo-"), "demo.db")
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        output_dir=EXAMPLES_DIR,
        evidence_dir=os.path.join(EXAMPLES_DIR, "evidence"),
    )
    configure_database(settings.database_url)
    init_db()
    from judolint.db import get_session_factory

    session = get_session_factory()()
    os.makedirs(EXAMPLES_DIR, exist_ok=True)

    for item in CANDIDATES:
        candidate = Candidate(
            original_url=item["url"],
            normalized_url=item["normalized"],
            fetch_url=item["url"],
            host=item["normalized"],
            path="/",
            source_count=1,
            review_status=item["review"],
        )
        session.add(candidate)
        session.flush()

        classification = Classification(
            candidate_id=candidate.id,
            source=ClassificationSource.RULES,
            classification=item["label"],
            confidence_score=0.8,
            supporting_evidence=[item["excerpt"]],
            matched_indicators=item["indicators"],
            source_urls=[item["url"]],
            missing_evidence=[],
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
                url=item["url"],
                final_url=item["url"],
                http_status=200,
                content_type="text/html",
                title=item["title"],
                text_content=item["excerpt"],
                content_hash="demo",
            )
        )
        session.add(
            Evidence(
                candidate_id=candidate.id,
                kind="keyword",
                excerpt=item["excerpt"],
                source_url=item["url"],
                matched_keywords=item["indicators"],
                indicator_categories=item["categories"],
                analysis_version=ANALYSIS_VERSION,
            )
        )
        if item["review"] == ReviewStatus.APPROVED:
            session.add(
                HumanReview(
                    candidate_id=candidate.id,
                    decision=ReviewStatus.APPROVED,
                    reviewer="demo",
                    notes="contoh data sintetis",
                )
            )
    session.commit()

    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()
    session.commit()
    print(f"contoh export dibuat di {EXAMPLES_DIR}")
    print(f"URL siap submit: {result.ready_count}")
    for key, path in result.files.items():
        print(f"- {key}: {path}")
    session.close()


if __name__ == "__main__":
    main()
