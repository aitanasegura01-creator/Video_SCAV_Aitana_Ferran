"""Tests for the Seminar 2 API."""

from pathlib import Path
import json
import shutil
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

# Add seminar2/ to the path so tests work from the repo root or from seminar2/
SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
if str(SEMINAR2_ROOT) not in sys.path:
    sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.video import change_resolution

client = TestClient(app)

requires_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)


def probe_resolution(path: Path) -> tuple[int, int]:
    """Return (width, height) of the first video stream of ``path``."""
    output = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "json",
            str(path),
        ],
        capture_output=True, text=True, check=True,
    ).stdout
    stream = json.loads(output)["streams"][0]
    return stream["width"], stream["height"]


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1-second 320x240 test video with an audio track."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=1:size=320x240:rate=10",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


def test_health_returns_ok_status() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- Service -----------------------------------------------------------------

@requires_ffmpeg
def test_change_resolution_service_scales_video(sample_video: Path, tmp_path: Path) -> None:
    output = change_resolution(sample_video, tmp_path / "out.mp4", 160, 120)
    assert output.exists()
    assert probe_resolution(output) == (160, 120)


@pytest.mark.parametrize("width, height", [(0, 120), (160, -2), (161, 120)])
def test_change_resolution_service_rejects_invalid_dimensions(
    tmp_path: Path, width: int, height: int
) -> None:
    with pytest.raises(ValueError):
        change_resolution(tmp_path / "in.mp4", tmp_path / "out.mp4", width, height)


# --- Endpoint ----------------------------------------------------------------

@requires_ffmpeg
@pytest.mark.parametrize("width, height", [(160, 120), (640, 480)])
def test_resolution_endpoint_returns_resized_video(
    sample_video: Path, tmp_path: Path, width: int, height: int
) -> None:
    with sample_video.open("rb") as video:
        response = client.post(
            "/video/resolution",
            files={"file": ("sample.mp4", video, "video/mp4")},
            data={"width": str(width), "height": str(height)},
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    assert f"sample_{width}x{height}.mp4" in response.headers["content-disposition"]

    result = tmp_path / "result.mp4"
    result.write_bytes(response.content)
    assert probe_resolution(result) == (width, height)


@requires_ffmpeg
def test_resolution_endpoint_rejects_non_video_upload() -> None:
    response = client.post(
        "/video/resolution",
        files={"file": ("notes.mp4", b"this is not a video", "video/mp4")},
        data={"width": "160", "height": "120"},
    )
    assert response.status_code == 400
    assert "FFmpeg" in response.json()["detail"]


@pytest.mark.parametrize("width, height", [("0", "120"), ("160", "-4"), ("abc", "120")])
def test_resolution_endpoint_rejects_non_positive_or_non_integer_dimensions(
    width: str, height: str
) -> None:
    response = client.post(
        "/video/resolution",
        files={"file": ("sample.mp4", b"irrelevant", "video/mp4")},
        data={"width": width, "height": height},
    )
    assert response.status_code == 422


def test_resolution_endpoint_rejects_odd_dimensions() -> None:
    response = client.post(
        "/video/resolution",
        files={"file": ("sample.mp4", b"irrelevant", "video/mp4")},
        data={"width": "161", "height": "120"},
    )
    assert response.status_code == 422
    assert "even" in response.json()["detail"]


def test_resolution_endpoint_requires_file() -> None:
    response = client.post("/video/resolution", data={"width": "160", "height": "120"})
    assert response.status_code == 422
