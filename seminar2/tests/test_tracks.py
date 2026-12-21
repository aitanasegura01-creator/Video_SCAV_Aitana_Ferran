"""Tests for the POST /tracks endpoint (track counter)."""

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

VIDEO_INPUT = ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1"]
AUDIO_INPUT = ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]
H264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p"]


@pytest.fixture(scope="module")
def standard_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s MP4 with one H.264 track and one AAC track."""
    path = tmp_path_factory.mktemp("media") / "standard.mp4"
    run_ffmpeg([*VIDEO_INPUT, *AUDIO_INPUT, *H264, "-c:a", "aac", str(path)])
    return path


def _post(video: Path):
    """Send ``video`` to /tracks."""
    with open(video, "rb") as fh:
        return client.post("/tracks", files={"video": (video.name, fh, "video/mp4")})


def test_tracks_single_track_video(tmp_path: Path) -> None:
    """A video without audio has only one track."""
    path = tmp_path / "single.mp4"
    run_ffmpeg([*VIDEO_INPUT, *H264, str(path)])
    response = _post(path)
    assert response.status_code == 200
    assert response.json() == {
        "track_count": 1,
        "tracks": [{"index": 0, "codec_type": "video", "codec_name": "h264"}],
    }


def test_tracks_standard_video(standard_video: Path) -> None:
    """A usual video has one video track and one audio track."""
    response = _post(standard_video)
    assert response.status_code == 200
    assert response.json() == {
        "track_count": 2,
        "tracks": [
            {"index": 0, "codec_type": "video", "codec_name": "h264"},
            {"index": 1, "codec_type": "audio", "codec_name": "aac"},
        ],
    }


def test_tracks_multi_track_container(standard_video: Path, tmp_path: Path) -> None:
    """The MP4 returned by /bbb-container (Exercise 5) has 4 tracks."""
    with open(standard_video, "rb") as fh:
        container = client.post(
            "/bbb-container",
            files={"video": (standard_video.name, fh, "video/mp4")},
            data={"duration": "1"},
        )
    assert container.status_code == 200
    path = tmp_path / "container.mp4"
    path.write_bytes(container.content)

    response = _post(path)
    assert response.status_code == 200
    assert response.json() == {
        "track_count": 4,
        "tracks": [
            {"index": 0, "codec_type": "video", "codec_name": "h264"},
            {"index": 1, "codec_type": "audio", "codec_name": "aac"},
            {"index": 2, "codec_type": "audio", "codec_name": "mp3"},
            {"index": 3, "codec_type": "audio", "codec_name": "ac3"},
        ],
    }


def test_tracks_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/tracks").status_code == 422


def _assert_ffmpeg_error(response) -> None:
    """Check that the response is a 400 with the FFmpeg message."""
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


@pytest.mark.parametrize("name", ["fake.mp4", "fake.txt"])
@pytest.mark.parametrize("content", [b"", b"this is not a video"])
def test_tracks_not_a_video_returns_400(tmp_path: Path, name: str, content: bytes) -> None:
    """An empty file or plain text -> 400, whatever its extension is."""
    fake = tmp_path / name
    fake.write_bytes(content)
    _assert_ffmpeg_error(_post(fake))


def test_tracks_corrupted_video_returns_400(standard_video: Path, tmp_path: Path) -> None:
    """An MP4 cut in half loses its index (moov atom, at the end) -> 400."""
    data = standard_video.read_bytes()
    corrupted = tmp_path / "corrupted.mp4"
    corrupted.write_bytes(data[: len(data) // 2])
    _assert_ffmpeg_error(_post(corrupted))


def test_tracks_image_returns_400(tmp_path: Path) -> None:
    """ffprobe can open images, but they are not MP4 containers -> 400."""
    image = tmp_path / "image.png"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=64x64", "-frames:v", "1", str(image)])
    _assert_ffmpeg_error(_post(image))
