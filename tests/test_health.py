def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]


def test_system_status(client):
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert "providers" in body
    names = {provider["name"] for provider in body["providers"]}
    assert {"tavily", "searxng", "obscura"} <= names
    assert "counts" in body


def test_ai_status_without_key(client):
    response = client.get("/api/v1/ai/status")
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is False
    assert body["paused"] is True
    assert body["pause_reason"]


def test_openapi_schema(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/health" in paths
    assert "/api/v1/candidates/{candidate_id}/review" in paths
