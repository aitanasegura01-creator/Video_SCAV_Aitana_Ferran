"""Tests for the POST /resolution endpoint (change video resolution)."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

# Add seminar2/ to the path so tests work from the repo root or from seminar2/
SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
if str(SEMINAR2_ROOT) not in sys.path:
    sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.ffmpeg import probe_json, run_ffmpeg
from services.resolution import get_resolution

client = TestClient(app)


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a tiny 1 s, 320x240 test video with a sine audio track."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-shortest", str(path),
    ])
    return path


def _post(video: Path, width: object, height: object):
    """Send ``video`` to /resolution with the given form values."""
    with open(video, "rb") as fh:
        return client.post(
            "/resolution",
            files={"video": (video.name, fh, "video/mp4")},
            data={"width": str(width), "height": str(height)},
        )


def test_resolution_changes_video_size(sample_video: Path, tmp_path: Path) -> None:
    """Happy path: the returned MP4 has the requested size and keeps audio."""
    response = _post(sample_video, 160, 120)
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"

    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert get_resolution(str(out)) == (160, 120)
    codecs = {s["codec_type"] for s in probe_json(str(out))["streams"]}
    assert codecs == {"video", "audio"}


def test_resolution_can_upscale(sample_video: Path, tmp_path: Path) -> None:
    """Upscaling to a bigger size also works."""
    response = _post(sample_video, 640, 360)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert get_resolution(str(out)) == (640, 360)


@pytest.mark.parametrize(
    "width,height",
    [(0, 120), (160, -2), (99999, 120), ("abc", 120), (161, 120), (160, 121)],
)
def test_resolution_rejects_invalid_sizes(sample_video: Path, width: object, height: object) -> None:
    """Zero/negative/huge/non-numeric/odd sizes are rejected with 422."""
    response = _post(sample_video, width, height)
    assert response.status_code == 422


def test_resolution_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    response = client.post("/resolution", data={"width": "160", "height": "120"})
    assert response.status_code == 422


def test_resolution_invalid_video_returns_400(tmp_path: Path) -> None:
    """A file that is not a video makes FFmpeg fail -> 400 with its message."""
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"this is not a video")
    response = _post(fake, 160, 120)
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
