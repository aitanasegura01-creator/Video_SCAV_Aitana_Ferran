"""Tests for the Practice 1, Exercise 1 API."""

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_health_returns_ok_status() -> None:
    """The health route returns the exact response required by the exercise."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
