"""Tests for the POST /motion-vectors endpoint (macroblocks and motion vectors)."""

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
from services.motion import GRID_FILTER

client = TestClient(app)

WIDTH, HEIGHT = 320, 240
MOVING_INPUT = ["-f", "lavfi", "-i", f"testsrc2=size={WIDTH}x{HEIGHT}:rate=25:duration=1"]
AUDIO_INPUT = ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]


@pytest.fixture(scope="module")
def moving_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s H.264 video with movement and one AAC track."""
    path = tmp_path_factory.mktemp("media") / "moving.mp4"
    run_ffmpeg([
        *MOVING_INPUT, *AUDIO_INPUT,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ])
    return path


def _post(video: Path):
    """Send ``video`` to /motion-vectors."""
    with open(video, "rb") as fh:
        return client.post("/motion-vectors", files={"video": (video.name, fh, "video/mp4")})


def _save_output(response, folder: Path) -> Path:
    """Check that the response is an MP4 and save it."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    path = folder / "result.mp4"
    path.write_bytes(response.content)
    return path


def _gray_frames(video: Path, folder: Path, filters: str = "null") -> list[bytes]:
    """Decode a video to a list of gray frames (one byte per pixel)."""
    raw = folder / "frames.raw"
    run_ffmpeg(["-i", str(video), "-vf", f"{filters},format=gray", "-f", "rawvideo", str(raw)])
    data = raw.read_bytes()
    size = WIDTH * HEIGHT
    return [data[i:i + size] for i in range(0, len(data), size)]


def _mean_difference(frame_a: bytes, frame_b: bytes) -> float:
    """Return the mean absolute difference between two gray frames."""
    return sum(abs(a - b) for a, b in zip(frame_a, frame_b)) / len(frame_a)


def test_motion_returns_valid_video(moving_video: Path, tmp_path: Path) -> None:
    """The output is H.264 with the same size, frames and audio as the input."""
    response = _post(moving_video)
    path = _save_output(response, tmp_path)
    assert "moving_motion_vectors.mp4" in response.headers["content-disposition"]
    video, audio = probe_json(str(path))["streams"]
    assert video["codec_name"] == "h264"
    assert (video["width"], video["height"]) == (WIDTH, HEIGHT)
    assert video["nb_frames"] == "25"
    assert audio["codec_name"] == "aac"


def test_motion_draws_vectors(moving_video: Path, tmp_path: Path) -> None:
    """Compared with only the grid, the I-frame is equal and later frames have arrows."""
    output = _save_output(_post(moving_video), tmp_path)
    result = _gray_frames(output, tmp_path)
    only_grid = _gray_frames(moving_video, tmp_path, GRID_FILTER)
    assert len(result) == len(only_grid) == 25
    differences = [_mean_difference(a, b) for a, b in zip(result, only_grid)]
    # The first frame (I) only has compression noise; arrows add much more.
    assert max(differences[1:]) > 3 * differences[0]


def test_motion_draws_macroblock_grid(tmp_path: Path) -> None:
    """On a black video without audio, there is a brighter line every 16 pixels."""
    source = tmp_path / "black.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", f"color=black:size={WIDTH}x{HEIGHT}:rate=25:duration=0.2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source),
    ])
    frame = _gray_frames(_save_output(_post(source), tmp_path), tmp_path)[0]
    row = frame[8 * WIDTH:9 * WIDTH]  # a row in the middle of the macroblocks
    bright = [x for x, value in enumerate(row) if value > 30]
    spacing = {b - a for a, b in zip(bright, bright[1:])}
    assert len(bright) == WIDTH // 16
    assert spacing == {16}


@pytest.mark.parametrize("encoder", ["mpeg4", "mpeg2video"])
def test_motion_other_supported_codecs(tmp_path: Path, encoder: str) -> None:
    """MPEG-4 Part 2 and MPEG-2 videos are accepted too."""
    source = tmp_path / "source.mp4"
    run_ffmpeg([*MOVING_INPUT, "-c:v", encoder, "-pix_fmt", "yuv420p", str(source)])
    _save_output(_post(source), tmp_path)


def test_motion_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/motion-vectors").status_code == 422


def _assert_error(response, message: str) -> None:
    """Check that the response is a 400 whose detail contains ``message``."""
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert message in response.json()["detail"]


@pytest.mark.parametrize("encoder, codec", [("libx265", "hevc"), ("libvpx-vp9", "vp9")])
def test_motion_unsupported_codec_returns_400(
    tmp_path: Path, encoder: str, codec: str
) -> None:
    """FFmpeg does not export the vectors of H.265 and VP9 -> 400 naming the codec."""
    source = tmp_path / "source.mp4"
    run_ffmpeg([*MOVING_INPUT, "-c:v", encoder, "-pix_fmt", "yuv420p", str(source)])
    _assert_error(_post(source), codec)


def test_motion_audio_only_returns_400(tmp_path: Path) -> None:
    """A file without video track -> 400."""
    source = tmp_path / "audio.mp4"
    run_ffmpeg([*AUDIO_INPUT, "-c:a", "aac", str(source)])
    _assert_error(_post(source), "no video track")


@pytest.mark.parametrize("content", [b"", b"this is not a video"])
def test_motion_invalid_file_returns_400(tmp_path: Path, content: bytes) -> None:
    """An empty file or plain text -> 400."""
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(content)
    _assert_error(_post(fake), "")
