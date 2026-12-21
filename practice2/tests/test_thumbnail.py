"""Tests for the POST /thumbnail endpoint (one frame as JPEG)."""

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

client = TestClient(app)

WIDTH, HEIGHT = 160, 120
COLORS = ("red", "lime", "blue")  # the test video shows each one for 1 second


@pytest.fixture(scope="module")
def color_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a 3 s video: 1 s red, 1 s green, 1 s blue. The audio lasts 4 s."""
    path = tmp_path_factory.mktemp("thumbnail") / "colors.mp4"
    inputs = []
    for color in COLORS:
        inputs += ["-f", "lavfi", "-i", f"color={color}:size={WIDTH}x{HEIGHT}:rate=25:duration=1"]
    run_ffmpeg([
        *inputs, "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
        "-filter_complex", "[0:v][1:v][2:v]concat=n=3,format=yuv420p[v]",
        "-map", "[v]", "-map", "3:a", "-c:v", "libx264", "-c:a", "aac", str(path),
    ])
    return path


def _post(path: Path, timestamp: str | None = None):
    """Send a file to /thumbnail, with the timestamp only if it is given."""
    data = {} if timestamp is None else {"timestamp": timestamp}
    with open(path, "rb") as fh:
        return client.post(
            "/thumbnail", files={"video": (path.name, fh, "video/mp4")}, data=data
        )


def _main_color(response, folder: Path) -> str:
    """Check that the response is a JPEG of the right size and return its color."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/jpeg"
    image, raw = folder / "result.jpg", folder / "result.raw"
    image.write_bytes(response.content)
    stream = probe_json(str(image))["streams"][0]
    assert (stream["codec_name"], stream["width"], stream["height"]) == ("mjpeg", WIDTH, HEIGHT)
    run_ffmpeg(["-i", str(image), "-vf", "format=rgb24", "-f", "rawvideo", str(raw)])
    pixel = raw.read_bytes()[:3]
    return COLORS[pixel.index(max(pixel))]


@pytest.mark.parametrize("timestamp, color", [
    (None, "lime"),  # default: 1.0 s, the first green frame
    ("0", "red"),
    ("0.5", "red"),
    ("2.5", "blue"),
    ("2.99", "blue"),  # after the start of the last frame (2.96 s)
    ("3", "blue"),  # exactly the duration: last frame
])
def test_thumbnail_returns_requested_frame(
    color_video: Path, tmp_path: Path, timestamp: str | None, color: str
) -> None:
    """The JPEG is the frame shown at that second."""
    response = _post(color_video, timestamp)
    assert _main_color(response, tmp_path) == color
    assert "colors_thumbnail.jpg" in response.headers["content-disposition"]


@pytest.mark.parametrize("timestamp", ["-1", "-0.01", "abc", "nan", "inf"])
def test_thumbnail_invalid_timestamp_returns_422(color_video: Path, timestamp: str) -> None:
    """Negative or non-numeric timestamps -> 422 (FastAPI validation)."""
    response = _post(color_video, timestamp)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "timestamp"]


@pytest.mark.parametrize("timestamp", ["3.5", "100"])  # at 3.5 s there is only audio
def test_thumbnail_after_the_end_returns_422(color_video: Path, timestamp: str) -> None:
    """A timestamp greater than the duration of the video track -> 422."""
    response = _post(color_video, timestamp)
    assert response.status_code == 422
    assert "exceeds the video duration (3 s)" in response.json()["detail"]


def test_thumbnail_default_on_short_video_returns_422(tmp_path: Path) -> None:
    """The default (1.0 s) is also checked against the duration."""
    source = tmp_path / "short.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=160x120:rate=25:duration=0.4", str(source)])
    assert _post(source).status_code == 422
    assert _post(source, "0.2").status_code == 200


def test_thumbnail_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/thumbnail", data={"timestamp": "1"}).status_code == 422


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"this is not a video\n" * 200),  # FFmpeg can open .txt files
])
def test_thumbnail_invalid_file_returns_400(tmp_path: Path, name: str, content: bytes) -> None:
    """An empty file or plain text -> 400."""
    fake = tmp_path / name
    fake.write_bytes(content)
    response = _post(fake)
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


@pytest.mark.parametrize("name, args", [
    ("image.png", ["-f", "lavfi", "-i", "testsrc=size=160x120", "-frames:v", "1"]),
    ("audio.mp4", ["-f", "lavfi", "-i", "sine=duration=2", "-c:a", "aac"]),
])
def test_thumbnail_without_video_track_returns_400(
    tmp_path: Path, name: str, args: list[str]
) -> None:
    """A still image or an audio-only file -> 400."""
    source = tmp_path / name
    run_ffmpeg([*args, str(source)])
    response = _post(source, "0")
    assert response.status_code == 400
    assert "video" in response.json()["detail"]
