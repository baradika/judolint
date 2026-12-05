import os

from judolint.export import SubmissionExporter
from judolint.models import Candidate, Classification


def add_candidate(session, url, normalized, review_status, label="HIGH_CONFIDENCE_GAMBLING"):
    candidate = Candidate(
        original_url=url,
        normalized_url=normalized,
        fetch_url=url,
        host=normalized.split("/")[0],
        path="/" + "/".join(normalized.split("/")[1:]),
        source_count=1,
        review_status=review_status,
    )
    session.add(candidate)
    session.flush()
    session.add(
        Classification(
            candidate_id=candidate.id,
            source="rules",
            classification=label,
            confidence_score=0.7,
            supporting_evidence=["bukti"],
            matched_indicators=["judi online"],
            is_current=True,
        )
    )
    session.flush()
    return candidate


def test_export_only_approved_valid(session, settings):
    add_candidate(session, "https://baik.test/", "baik.test", "APPROVED")
    add_candidate(session, "https://pending.test/", "pending.test", "NEEDS_REVIEW")
    add_candidate(session, "http://1.2.3.4/", "1.2.3.4", "APPROVED")
    session.commit()

    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()

    assert result.ready_count == 1
    txt = open(result.files["submission_ready_txt"], encoding="utf-8").read()
    assert txt.strip() == "https://baik.test/"
    assert "pending.test" not in txt
    assert "1.2.3.4" not in txt
    assert any("tidak valid" in note for note in result.notes)


def test_export_dedup_local(session, settings):
    add_candidate(session, "https://dup.test/x", "dup.test/x", "APPROVED")
    add_candidate(session, "https://www.dup.test/x/?ref=1", "dup.test/x-ref", "APPROVED")
    session.commit()

    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()
    assert result.ready_count == 1

    import csv

    with open(result.files["submission_ready_csv"], encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    statuses = sorted(row["duplicate_status"] for row in rows)
    assert statuses == ["duplicate_local", "unique"]


def test_export_files_created(session, settings):
    add_candidate(session, "https://a.test/", "a.test", "APPROVED")
    session.commit()
    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()

    assert os.path.isfile(result.files["submission_ready_txt"])
    assert os.path.isfile(result.files["submission_ready_csv"])
    assert os.path.isfile(result.files["classified_candidates_csv"])
    assert os.path.isfile(result.files["submission_notes_md"])
    assert os.path.isdir(result.files["evidence_dossiers_dir"])


def test_txt_contains_only_urls(session, settings):
    add_candidate(session, "https://a.test/", "a.test", "APPROVED")
    add_candidate(session, "https://b.test/", "b.test", "APPROVED")
    session.commit()
    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()
    lines = open(result.files["submission_ready_txt"], encoding="utf-8").read().splitlines()
    assert lines == ["https://a.test/", "https://b.test/"]
    assert all(line.startswith("https://") for line in lines)
