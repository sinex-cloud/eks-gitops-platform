import time

from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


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


def test_fault_error_rate_fails_root_but_not_health_or_metrics(monkeypatch):
    monkeypatch.setattr(main, "FAULT_ERROR_RATE", 1.0)
    assert client.get("/").status_code == 500
    assert client.get("/health").status_code == 200
    assert client.get("/metrics").status_code == 200


def test_fault_latency_delay_root(monkeypatch):
    monkeypatch.setattr(main, "FAULT_LATENCY_MS", 100)
    start = time.perf_counter()
    client.get("/")
    assert time.perf_counter() - start >= 0.1
