"""Tests for the Practice 1 API (legacy test location)."""

from fastapi.testclient import TestClient

from practice1.app.main import app

client = TestClient(app)


def test_health_returns_ok_status() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
