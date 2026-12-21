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


@pytest.fixture(scope="module")
def two_audio_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s, 320x240 video with TWO audio tracks (mp3 + ac3, like BBB)."""
    path = tmp_path_factory.mktemp("media") / "two_audio.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
        "-map", "0:v", "-map", "1:a", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a:0", "libmp3lame", "-c:a:1", "ac3",
        "-shortest", str(path),
    ])
    return path


def _post(video: Path, width: object = None, height: object = None):
    """Send ``video`` to /resolution; ``None`` values are not sent at all."""
    data = {k: str(v) for k, v in {"width": width, "height": height}.items() if v is not None}
    with open(video, "rb") as fh:
        return client.post(
            "/resolution",
            files={"video": (video.name, fh, "video/mp4")},
            data=data,
        )


def _audio_packet_hashes(path: Path) -> list[str]:
    """Return one MD5 per audio stream, computed over its compressed packets.

    ``-c copy -f streamhash`` hashes the packet data without decoding, so equal
    hashes mean the audio was copied bit-exact (no re-encoding = no loss).
    """
    result = run_ffmpeg([
        "-i", str(path), "-map", "0:a", "-c", "copy",
        "-f", "streamhash", "-hash", "md5", "-",
    ])
    return [line.split("=", 1)[1] for line in result.stdout.splitlines() if "=" in line]


def _audio_codecs(path: Path) -> list[str]:
    """Return the codec names of all audio streams of a file, in order."""
    streams = probe_json(str(path))["streams"]
    return [s["codec_name"] for s in streams if s["codec_type"] == "audio"]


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
def test_resolution_rejects_invalid_sizes(
    sample_video: Path, width: object, height: object
) -> None:
    """Zero/negative/huge/non-numeric/odd sizes are rejected with 422."""
    response = _post(sample_video, width, height)
    assert response.status_code == 422


def test_resolution_keeps_all_audio_tracks(two_audio_video: Path, tmp_path: Path) -> None:
    """Both audio tracks (mp3 + ac3) of the input are in the output, copied."""
    assert _audio_codecs(two_audio_video) == ["mp3", "ac3"]  # sanity check of fixture
    response = _post(two_audio_video, 160, 120)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert _audio_codecs(out) == ["mp3", "ac3"]
    assert get_resolution(str(out)) == (160, 120)


def test_resolution_audio_is_bit_exact(two_audio_video: Path, tmp_path: Path) -> None:
    """Every audio track is copied unchanged: same packets, channels and sample rate."""
    response = _post(two_audio_video, width=160)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)

    assert _audio_packet_hashes(out) == _audio_packet_hashes(two_audio_video)

    def audio_props(path: Path) -> list[tuple]:
        streams = probe_json(str(path))["streams"]
        return [
            (s["codec_name"], s["channels"], s["sample_rate"])
            for s in streams if s["codec_type"] == "audio"
        ]

    assert audio_props(out) == audio_props(two_audio_video)


def test_resolution_video_without_audio(tmp_path: Path) -> None:
    """An input with no audio still works (the audio map is optional)."""
    silent = tmp_path / "silent.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(silent),
    ])
    response = _post(silent, width=160)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert _audio_codecs(out) == []
    assert get_resolution(str(out)) == (160, 120)


def test_resolution_only_width_keeps_aspect_ratio(sample_video: Path, tmp_path: Path) -> None:
    """Only width given: height computed from the 4:3 input (160 -> 120)."""
    response = _post(sample_video, width=160)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert get_resolution(str(out)) == (160, 120)
    assert "160x120" in response.headers["content-disposition"]


def test_resolution_only_height_keeps_aspect_ratio(sample_video: Path, tmp_path: Path) -> None:
    """Only height given: width computed from the 4:3 input (480 -> 640)."""
    response = _post(sample_video, height=480)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    assert get_resolution(str(out)) == (640, 480)


def test_resolution_computed_side_is_even(sample_video: Path, tmp_path: Path) -> None:
    """320x240 with height=100 gives width 133.33 -> must be rounded to an even number."""
    response = _post(sample_video, height=100)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    width, height = get_resolution(str(out))
    assert height == 100
    assert width % 2 == 0 and abs(width - 133) <= 1


def test_resolution_width_only_computed_height_is_even(sample_video: Path, tmp_path: Path) -> None:
    """320x240 with width=150 gives height 112.5 -> must be rounded to an even number."""
    response = _post(sample_video, width=150)
    assert response.status_code == 200
    out = tmp_path / "out.mp4"
    out.write_bytes(response.content)
    width, height = get_resolution(str(out))
    assert width == 150
    assert height % 2 == 0 and abs(height - 112.5) <= 1.5


def test_resolution_without_width_and_height_returns_422(sample_video: Path) -> None:
    """Neither width nor height -> 422."""
    response = _post(sample_video)
    assert response.status_code == 422


@pytest.mark.parametrize("field,value", [("width", 161), ("height", 121), ("width", 0)])
def test_resolution_single_invalid_value_returns_422(
    sample_video: Path, field: str, value: int
) -> None:
    """A single dimension is still validated (positive, even)."""
    response = _post(sample_video, **{field: value})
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
