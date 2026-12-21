"""Tests for the POST /video-info endpoint (technical metadata)."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

# Add seminar2/ to the path so tests work from the repo root or from seminar2/
SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
if str(SEMINAR2_ROOT) not in sys.path:
    sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.ffmpeg import run_ffmpeg

client = TestClient(app)


def _make_video(path: Path, rate: str = "25") -> Path:
    """Generate a 1 s, 320x240 H.264 Main@3.0 video with a sine audio track."""
    run_ffmpeg([
        "-f", "lavfi", "-i", f"testsrc=size=320x240:rate={rate}:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-profile:v", "main", "-level:v", "3.0", "-c:a", "aac",
        "-shortest", str(path),
    ])
    return path


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a small MP4 with known metadata."""
    return _make_video(tmp_path_factory.mktemp("media") / "sample.mp4")


def _post(video: Path):
    """Send ``video`` to /video-info."""
    with open(video, "rb") as fh:
        return client.post("/video-info", files={"video": (video.name, fh, "video/mp4")})


def test_video_info_returns_all_fields(sample_video: Path) -> None:
    """Every field is present and matches how the video was generated."""
    response = _post(sample_video)
    assert response.status_code == 200
    info = response.json()

    bitrate, overall = info.pop("bitrate"), info.pop("overall_bitrate")
    assert isinstance(bitrate, int) and isinstance(overall, int)
    assert 0 < bitrate < overall  # the whole file also has audio
    assert info == {
        "codec": "h264",
        "profile": "Main",
        "level": "3.0",
        "fps": 25.0,
        "pix_fmt": "yuv420p",
        "resolution": {"width": 320, "height": 240},
        "duration": pytest.approx(1.0, abs=0.05),
    }


def test_video_info_fractional_fps(tmp_path: Path) -> None:
    """NTSC 30000/1001 is returned as 29.97."""
    response = _post(_make_video(tmp_path / "ntsc.mp4", rate="30000/1001"))
    assert response.status_code == 200
    assert response.json()["fps"] == 29.97


def test_video_info_mkv_without_stream_bitrate(sample_video: Path, tmp_path: Path) -> None:
    """MKV has no bitrate per stream -> null; the duration comes from the container."""
    mkv = tmp_path / "sample.mkv"
    run_ffmpeg(["-i", str(sample_video), "-c", "copy", str(mkv)])
    response = _post(mkv)
    assert response.status_code == 200
    info = response.json()
    assert info["bitrate"] is None
    assert info["overall_bitrate"] > 0
    assert info["duration"] == pytest.approx(1.0, abs=0.05)


def test_video_info_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/video-info").status_code == 422


def _assert_ffmpeg_error(response) -> None:
    """Check that the response is a 400 with the FFmpeg message."""
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


@pytest.mark.parametrize("content", [b"", b"this is not a video"])
def test_video_info_not_a_video_returns_400(tmp_path: Path, content: bytes) -> None:
    """An empty file or plain text -> 400."""
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(content)
    _assert_ffmpeg_error(_post(fake))


def test_video_info_corrupted_video_returns_400(sample_video: Path, tmp_path: Path) -> None:
    """An MP4 cut in half loses its index (moov atom, at the end) -> 400."""
    data = sample_video.read_bytes()
    corrupted = tmp_path / "corrupted.mp4"
    corrupted.write_bytes(data[: len(data) // 2])
    _assert_ffmpeg_error(_post(corrupted))


def test_video_info_audio_only_returns_400(tmp_path: Path) -> None:
    """A valid media file without a video stream -> 400."""
    audio = tmp_path / "audio.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac", str(audio)])
    _assert_ffmpeg_error(_post(audio))


def test_video_info_image_returns_400(tmp_path: Path) -> None:
    """ffprobe can open images, but they are not videos -> 400."""
    image = tmp_path / "image.png"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=64x64", "-frames:v", "1", str(image)])
    _assert_ffmpeg_error(_post(image))
