from judolint.constants import ClassificationLabel, ClassificationSource
from judolint.models import Candidate, Classification, Evidence, ScrapedPage


def seed_candidate(session, url="https://situs-judi.test/", normalized="situs-judi.test", label=ClassificationLabel.HIGH_CONFIDENCE_GAMBLING):
    candidate = Candidate(
        original_url=url,
        normalized_url=normalized,
        fetch_url=url,
        host="situs-judi.test",
        path="/",
        source_count=2,
    )
    session.add(candidate)
    session.flush()
    classification = Classification(
        candidate_id=candidate.id,
        source=ClassificationSource.RULES,
        classification=label,
        confidence_score=0.8,
        supporting_evidence=["Deposit QRIS cepat"],
        matched_indicators=["judi online"],
        source_urls=[url],
        is_current=True,
    )
    session.add(classification)
    session.flush()
    candidate.latest_classification_id = classification.id
    session.add(
        ScrapedPage(
            candidate_id=candidate.id,
            url=url,
            final_url=url,
            http_status=200,
            content_type="text/html",
            title="Slot Gacor",
            text_content="Situs judi online dengan deposit QRIS",
            content_hash="abc123",
        )
    )
    session.add(
        Evidence(
            candidate_id=candidate.id,
            kind="keyword",
            excerpt="Situs judi online dengan deposit QRIS",
            source_url=url,
            matched_keywords=["judi online"],
            indicator_categories=["direct", "monetary"],
        )
    )
    session.commit()
    return candidate, classification


def test_discovery_preview(client):
    response = client.post(
        "/api/v1/discovery/preview",
        json={"categories": ["direct", "numeric"], "max_queries": 20},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["count"] > 0
    assert all({"text", "category", "priority"} <= set(q) for q in body["queries"])


def test_discovery_start_and_list(client):
    response = client.post(
        "/api/v1/discovery/start",
        json={"providers": ["tavily"], "categories": ["direct"], "query_limit": 2, "scrape": False},
    )
    assert response.status_code == 201
    job = response.json()
    assert job["state"] == "QUEUED"

    listing = client.get("/api/v1/jobs")
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    detail = client.get(f"/api/v1/jobs/{job['id']}")
    assert detail.status_code == 200


def test_discovery_start_unknown_provider(client):
    response = client.post(
        "/api/v1/discovery/start",
        json={"providers": ["bogus"], "categories": ["direct"], "query_limit": 1},
    )
    assert response.status_code == 422


def test_pause_resume_cancel_flow(client):
    job = client.post(
        "/api/v1/discovery/start",
        json={"providers": ["tavily"], "categories": ["direct"], "query_limit": 1, "scrape": False},
    ).json()
    paused = client.post("/api/v1/discovery/pause", json={"job_id": job["id"]})
    assert paused.status_code == 200
    assert paused.json()["job"]["state"] == "PAUSED"

    resumed = client.post("/api/v1/discovery/resume", json={"job_id": job["id"]})
    assert resumed.status_code == 200
    assert resumed.json()["job"]["state"] == "QUEUED"

    cancelled = client.post("/api/v1/discovery/cancel", json={"job_id": job["id"]})
    assert cancelled.status_code == 200
    assert cancelled.json()["job"]["state"] == "CANCELLED"


def test_candidate_listing_and_detail(client, session):
    candidate, _ = seed_candidate(session)
    listing = client.get("/api/v1/candidates")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["latest_classification"] == "HIGH_CONFIDENCE_GAMBLING"

    detail = client.get(f"/api/v1/candidates/{candidate.id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["evidence"]
    assert body["pages"]
    assert body["classifications"]


def test_candidate_filter_by_classification(client, session):
    seed_candidate(session)
    body = client.get(
        "/api/v1/candidates", params={"classification": "HIGH_CONFIDENCE_GAMBLING"}
    ).json()
    assert body["total"] == 1
    empty = client.get("/api/v1/candidates", params={"classification": "NON_GAMBLING"}).json()
    assert empty["total"] == 0


def test_review_approve_and_export(client, session):
    candidate, _ = seed_candidate(session)
    review = client.post(
        f"/api/v1/candidates/{candidate.id}/review",
        json={"decision": "APPROVED", "reviewer": "tester", "notes": "bukti kuat"},
    )
    assert review.status_code == 200
    assert review.json()["decision"] == "APPROVED"

    export = client.post("/api/v1/exports/generate")
    assert export.status_code == 200
    assert export.json()["ready_count"] == 1

    download = client.get("/api/v1/exports/submission-ready", params={"fmt": "txt"})
    assert download.status_code == 200
    assert "https://situs-judi.test/" in download.text

    csv_download = client.get("/api/v1/exports/submission-ready", params={"fmt": "csv"})
    assert csv_download.status_code == 200
    assert "submission_url" in csv_download.text


def test_review_requires_candidate(client):
    response = client.post(
        "/api/v1/candidates/999/review", json={"decision": "APPROVED"}
    )
    assert response.status_code == 404


def test_analyze_requires_candidate(client):
    response = client.post("/api/v1/candidates/999/analyze", json={"force": False})
    assert response.status_code == 404


def test_urls_endpoint_returns_all(client, session):
    seed_candidate(session, url="https://judol.test/", normalized="judol.test")
    seed_candidate(
        session,
        url="https://netral.test/",
        normalized="netral.test",
        label=ClassificationLabel.NON_GAMBLING,
    )
    response = client.get("/api/v1/urls")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert {item["url"] for item in body["urls"]} == {"https://judol.test/", "https://netral.test/"}


def test_urls_endpoint_positive_only_txt(client, session):
    seed_candidate(session, url="https://judol.test/", normalized="judol.test")
    seed_candidate(
        session,
        url="https://netral.test/",
        normalized="netral.test",
        label=ClassificationLabel.NON_GAMBLING,
    )
    response = client.get("/api/v1/urls", params={"positive_only": "true", "fmt": "txt"})
    assert response.status_code == 200
    assert response.text.splitlines() == ["https://judol.test/"]


def test_evidence_endpoint(client, session):
    candidate, _ = seed_candidate(session)
    detail = client.get(f"/api/v1/candidates/{candidate.id}").json()
    evidence_id = detail["evidence"][0]["id"]
    response = client.get(f"/api/v1/evidence/{evidence_id}")
    assert response.status_code == 200
    assert response.json()["matched_keywords"]


def test_mutating_endpoint_auth(client):
    token = "secret-token"
    client.app.state.settings.api_auth_token = token
    try:
        denied = client.post(
            "/api/v1/discovery/start",
            json={"providers": ["tavily"], "categories": ["direct"], "query_limit": 1},
        )
        assert denied.status_code == 401
        allowed = client.post(
            "/api/v1/discovery/start",
            json={"providers": ["tavily"], "categories": ["direct"], "query_limit": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert allowed.status_code == 201
    finally:
        client.app.state.settings.api_auth_token = ""
