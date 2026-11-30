"""Tests for the Practice 1 API."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient

# Add practice1/ so these tests work both from the repository root and from
# inside practice1/ (as the exercise instructions require).
PRACTICE1_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE1_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE1_ROOT))

from app.main import app

client = TestClient(app)


def test_health_returns_ok_status() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
