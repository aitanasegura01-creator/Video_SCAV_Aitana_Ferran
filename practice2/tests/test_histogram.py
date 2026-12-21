"""Tests for the POST /histogram endpoint (YUV histogram next to the video)."""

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

WIDTH, HEIGHT = 320, 240
PANEL_WIDTH = HEIGHT // 2
AUDIO_INPUT = ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]


def _video_input(source: str, size: str = f"{WIDTH}x{HEIGHT}", duration: float = 1) -> list[str]:
    """Return the FFmpeg input args of a synthetic 25 fps video."""
    separator = ":" if "=" in source else "="
    return ["-f", "lavfi", "-i", f"{source}{separator}size={size}:rate=25:duration={duration}"]


def _post(path: Path):
    """Send a file to /histogram."""
    with open(path, "rb") as fh:
        return client.post("/histogram", files={"video": (path.name, fh, "video/mp4")})


def _save_output(response, folder: Path) -> Path:
    """Check that the response is a non-empty MP4 and save it."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    path = folder / "result.mp4"
    path.write_bytes(response.content)
    assert path.stat().st_size > 0
    return path


def _video_stream(path: Path) -> dict:
    """Return the ffprobe description of the video track."""
    return probe_json(str(path), ["-select_streams", "v:0"])["streams"][0]


def _plot_peaks(video: Path, folder: Path, seek: float = 0) -> list[int]:
    """Return the level (0-255) of the highest bar of the Y, U and V plots."""
    raw = folder / "frame.raw"
    run_ffmpeg([
        "-ss", str(seek), "-i", str(video), "-frames:v", "1",
        "-vf", "format=gray", "-f", "rawvideo", str(raw),
    ])
    frame = raw.read_bytes()
    total_width = WIDTH + PANEL_WIDTH
    plot_height = HEIGHT // 3
    peaks = []
    for plot in range(3):
        # a row in the middle of the plot: under the label, above the color scale
        start = (plot * plot_height + plot_height // 2) * total_width + WIDTH
        row = frame[start:start + PANEL_WIDTH]
        assert max(row) > 40, "the plot is empty"
        peaks.append(row.index(max(row)) * 256 // PANEL_WIDTH)
    return peaks


def test_histogram_returns_valid_video(tmp_path: Path) -> None:
    """The output is H.264, wider than the input, with the same frames and audio."""
    source = tmp_path / "source.mp4"
    run_ffmpeg([
        *_video_input("testsrc2"), *AUDIO_INPUT,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source),
    ])
    response = _post(source)
    output = _save_output(response, tmp_path)
    assert "source_histogram.mp4" in response.headers["content-disposition"]
    video, audio = probe_json(str(output))["streams"]
    assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
    assert (video["width"], video["height"]) == (WIDTH + PANEL_WIDTH, HEIGHT)
    assert video["nb_frames"] == "25"
    assert audio["codec_name"] == "aac"
    run_ffmpeg(["-xerror", "-i", str(output), "-f", "null", "-"])  # it can be decoded


def test_histogram_shows_yuv_values_in_real_time(tmp_path: Path) -> None:
    """Red, then blue: each plot has its bar at the Y, U, V level of that color."""
    source = tmp_path / "colors.mp4"
    run_ffmpeg([
        *_video_input("color=red"), *_video_input("color=blue"),
        "-filter_complex", "[0:v][1:v]concat,format=yuv420p", "-c:v", "libx264", str(source),
    ])
    output = _save_output(_post(source), tmp_path)
    # BT.601 limited range values of pure red and pure blue
    assert _plot_peaks(output, tmp_path, 0.5) == pytest.approx([81, 90, 240], abs=5)
    assert _plot_peaks(output, tmp_path, 1.5) == pytest.approx([41, 240, 110], abs=5)


@pytest.mark.parametrize("pix_fmt", ["yuv444p", "yuv420p10le", "gray"])
def test_histogram_other_pixel_formats(tmp_path: Path, pix_fmt: str) -> None:
    """Every input format gives the same layout, also gray (no chroma) and 10 bits."""
    source = tmp_path / "source.mp4"
    run_ffmpeg([
        *_video_input("testsrc2", duration=0.2),
        "-c:v", "libx264", "-pix_fmt", pix_fmt, str(source),
    ])
    video = _video_stream(_save_output(_post(source), tmp_path))
    assert (video["width"], video["height"]) == (WIDTH + PANEL_WIDTH, HEIGHT)


def test_histogram_odd_dimensions(tmp_path: Path) -> None:
    """Odd sizes are padded to even ones: 161x121 -> 162x122 + 60 (panel)."""
    source = tmp_path / "odd.mp4"
    run_ffmpeg([
        *_video_input("testsrc", "161x121", 0.2),
        "-c:v", "libx264", "-pix_fmt", "yuv444p", str(source),
    ])
    video = _video_stream(_save_output(_post(source), tmp_path))
    assert (video["width"], video["height"]) == (162 + 60, 122)


def test_histogram_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/histogram").status_code == 422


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
def test_histogram_invalid_file_returns_400(tmp_path: Path, name: str, content: bytes) -> None:
    """An empty file or plain text -> 400."""
    fake = tmp_path / name
    fake.write_bytes(content)
    _assert_error(_post(fake))


@pytest.mark.parametrize("name", ["image.png", "image.jpg"])
def test_histogram_image_returns_400(tmp_path: Path, name: str) -> None:
    """A still image is not a video -> 400."""
    source = tmp_path / name
    run_ffmpeg([*_video_input("testsrc"), "-frames:v", "1", str(source)])
    _assert_error(_post(source), "not a video")


def test_histogram_audio_only_returns_400(tmp_path: Path) -> None:
    """A file without video track -> 400."""
    source = tmp_path / "audio.mp4"
    run_ffmpeg([*AUDIO_INPUT, "-c:a", "aac", str(source)])
    _assert_error(_post(source), "no video track")


def test_histogram_audio_with_cover_returns_400(tmp_path: Path) -> None:
    """The cover image of an MP3 does not count as video -> 400."""
    source = tmp_path / "song.mp3"
    run_ffmpeg([
        *AUDIO_INPUT, *_video_input("testsrc", duration=0.04), "-map", "0", "-map", "1",
        "-c:v", "png", "-disposition:v", "attached_pic", str(source),
    ])
    _assert_error(_post(source), "no video track")
