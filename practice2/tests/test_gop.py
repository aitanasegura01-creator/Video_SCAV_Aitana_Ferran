"""Tests for the POST /gop endpoint (frame types and sizes)."""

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
from services.gop import encode_gop

client = TestClient(app)

VIDEO_INPUT = ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2"]
AUDIO_INPUT = ["-f", "lavfi", "-i", "sine=frequency=440:duration=2"]


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a synthetic video of 50 frames with audio."""
    path = tmp_path_factory.mktemp("gop") / "source.mp4"
    run_ffmpeg([
        *VIDEO_INPUT, *AUDIO_INPUT,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ])
    return path


def _post(path: Path):
    """Send a file to /gop."""
    with open(path, "rb") as fh:
        return client.post("/gop", files={"video": (path.name, fh, "video/mp4")})


def test_gop_valid_video(source: Path) -> None:
    """Every frame has a type and a size, and the statistics match the frames."""
    response = _post(source)
    assert response.status_code == 200, response.text
    data = response.json()
    frames = data["frames"]
    assert data["frame_count"] == len(frames) == 50
    assert data["sequence"] == "".join(frame["type"] for frame in frames)
    assert data["sequence"].startswith("I")
    assert set(data["sequence"]) <= set("IPB")
    assert all(frame["size_bytes"] > 0 for frame in frames)

    for kind in "IPB":
        sizes = [frame["size_bytes"] for frame in frames if frame["type"] == kind]
        assert sizes, f"the video should have {kind} frames"
        assert data["counts"][kind] == len(sizes)
        assert data["average_size_bytes"][kind] == pytest.approx(sum(sizes) / len(sizes), abs=0.1)
    # the audio is not counted, so the total is smaller than the file
    assert data["total_size_bytes"] == sum(frame["size_bytes"] for frame in frames)
    assert data["total_size_bytes"] < source.stat().st_size


@pytest.mark.parametrize("gop_size, b_frames", [(10, 0), (10, 2), (250, 2)])
def test_gop_follows_encoder_options(
    source: Path, tmp_path: Path, gop_size: int, b_frames: int
) -> None:
    """-g sets the distance between I-frames and -bf the longest run of B-frames."""
    encoded = tmp_path / "encoded.mp4"
    encode_gop(str(source), str(encoded), gop_size, b_frames)
    assert len(probe_json(str(encoded))["streams"]) == 1  # no audio
    data = _post(encoded).json()
    positions = [i for i, kind in enumerate(data["sequence"]) if kind == "I"]
    assert positions == list(range(0, 50, gop_size))
    assert "B" * (b_frames + 1) not in data["sequence"]
    if b_frames == 0:
        assert data["counts"]["B"] == 0
        assert data["average_size_bytes"]["B"] is None
    else:
        assert data["counts"]["B"] > 0


def test_gop_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/gop").status_code == 422


def _assert_error(response, message: str = "") -> None:
    """Check that the response is a 400 whose detail contains ``message``."""
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert message in response.json()["detail"]


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"this is not a video\n" * 200),  # FFmpeg can open .txt files
])
def test_gop_invalid_file_returns_400(tmp_path: Path, name: str, content: bytes) -> None:
    """An empty file or plain text -> 400."""
    fake = tmp_path / name
    fake.write_bytes(content)
    _assert_error(_post(fake))


def test_gop_image_returns_400(tmp_path: Path) -> None:
    """A still image is not a video -> 400."""
    image = tmp_path / "image.png"
    run_ffmpeg([*VIDEO_INPUT, "-frames:v", "1", str(image)])
    _assert_error(_post(image), "not a video")


def test_gop_audio_only_returns_400(tmp_path: Path) -> None:
    """A file without video track -> 400."""
    audio = tmp_path / "audio.mp4"
    run_ffmpeg([*AUDIO_INPUT, "-c:a", "aac", str(audio)])
    _assert_error(_post(audio), "no video track")
