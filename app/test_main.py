from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_reports_version_and_host():
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "dev"
    assert "served_by" in body


def test_metrics_expose_request_count_and_latency():
    client.get("/")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds_bucket" in response.text
