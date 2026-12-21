"""Tests for the POST /thumbnail endpoint."""

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a tiny 3-second synthetic MP4 test video with FFmpeg."""
    tmpdir = tmp_path_factory.mktemp("s2_thumb_media")
    video_path = tmpdir / "sample_3s.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-f", "lavfi", "-i",
         "testsrc=duration=3:size=160x120:rate=10", "-pix_fmt", "yuv420p", str(video_path)],
        check=True, capture_output=True, text=True,
    )
    return video_path


def test_thumbnail_default_timestamp(sample_video: Path) -> None:
    """Extracting with default timestamp (1.0s) returns a valid JPEG image."""
    with sample_video.open("rb") as fh:
        response = client.post("/thumbnail", files={"video": ("sample_3s.mp4", fh, "video/mp4")})
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content.startswith(b"\xff\xd8\xff")


def test_thumbnail_custom_timestamp(sample_video: Path) -> None:
    """Extracting at an explicit valid timestamp returns a valid JPEG image."""
    with sample_video.open("rb") as fh:
        response = client.post("/thumbnail", files={"video": ("sample_3s.mp4", fh, "video/mp4")},
                               data={"timestamp": "2.2"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content.startswith(b"\xff\xd8\xff")


def test_thumbnail_missing_video() -> None:
    """Omitting the video file returns HTTP 422."""
    response = client.post("/thumbnail", data={"timestamp": "1.0"})
    assert response.status_code == 422


def test_thumbnail_invalid_video() -> None:
    """Uploading corrupt/non-video bytes returns HTTP 400."""
    response = client.post("/thumbnail",
                           files={"video": ("broken.mp4", b"not-a-valid-mp4-stream", "video/mp4")})
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


def test_thumbnail_negative_timestamp(sample_video: Path) -> None:
    """A negative timestamp fails FastAPI Form validation with HTTP 422."""
    with sample_video.open("rb") as fh:
        response = client.post("/thumbnail", files={"video": ("sample_3s.mp4", fh, "video/mp4")},
                               data={"timestamp": "-0.5"})
    assert response.status_code == 422


def test_thumbnail_timestamp_exceeds_duration(sample_video: Path) -> None:
    """A timestamp greater than video duration returns HTTP 400."""
    with sample_video.open("rb") as fh:
        response = client.post("/thumbnail", files={"video": ("sample_3s.mp4", fh, "video/mp4")},
                               data={"timestamp": "15.0"})
    assert response.status_code == 400
    assert "exceeds video duration" in response.json()["detail"]
