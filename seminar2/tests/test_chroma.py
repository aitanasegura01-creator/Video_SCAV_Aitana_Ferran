"""Tests for the POST /chroma and POST /chroma/compare endpoints."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

# Add seminar2/ to the path so tests work from the repo root or from seminar2/
SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
if str(SEMINAR2_ROOT) not in sys.path:
    sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.chroma import get_pixel_format
from services.ffmpeg import probe_json, run_ffmpeg

client = TestClient(app)

FORMATS = {"4:4:4": "yuv444p", "4:2:2": "yuv422p", "4:2:0": "yuv420p"}


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s, 320x240, 4:2:0 video with TWO audio tracks (mp3 + ac3)."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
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


def _post(url: str, video: Path, data: dict[str, str] | None = None):
    """Send ``video`` to ``url`` with the given form fields."""
    with open(video, "rb") as fh:
        return client.post(url, files={"video": (video.name, fh, "video/mp4")}, data=data)


def _convert(video: Path, subsampling: str, out: Path) -> Path:
    """Convert ``video`` through POST /chroma and save the response in ``out``."""
    response = _post("/chroma", video, {"subsampling": subsampling})
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    assert FORMATS[subsampling] in response.headers["content-disposition"]
    out.write_bytes(response.content)
    return out


@pytest.mark.parametrize("subsampling,pix_fmt", FORMATS.items())
def test_chroma_changes_pixel_format(
    sample_video: Path, tmp_path: Path, subsampling: str, pix_fmt: str
) -> None:
    """Each format gives the right pix_fmt, same resolution and all audio tracks."""
    out = _convert(sample_video, subsampling, tmp_path / "out.mp4")
    assert get_pixel_format(str(out)) == pix_fmt
    video, *audio = probe_json(str(out))["streams"]
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", 320, 240)
    assert [s["codec_name"] for s in audio] == ["mp3", "ac3"]


@pytest.mark.parametrize("subsampling", ["4:1:1", "yuv420p", "420", ""])
def test_chroma_rejects_invalid_subsampling(sample_video: Path, subsampling: str) -> None:
    """Any value other than the three supported formats -> 422."""
    assert _post("/chroma", sample_video, {"subsampling": subsampling}).status_code == 422


def test_chroma_requires_subsampling(sample_video: Path) -> None:
    """Missing subsampling field -> 422."""
    assert _post("/chroma", sample_video).status_code == 422


def test_compare_reports_sizes(sample_video: Path, tmp_path: Path) -> None:
    """The JSON has the real size of each version and the right percentages."""
    response = _post("/chroma/compare", sample_video)
    assert response.status_code == 200
    body = response.json()

    original_size = sample_video.stat().st_size
    assert body["original"] == {
        "pix_fmt": "yuv420p",
        "size_bytes": original_size,
        "size_mb": round(original_size / 1_000_000, 3),
    }

    assert set(body["versions"]) == set(FORMATS)
    for subsampling, version in body["versions"].items():
        # The same conversion done with POST /chroma must have the reported size.
        out = _convert(sample_video, subsampling, tmp_path / "out.mp4")
        size = out.stat().st_size
        assert version == {
            "pix_fmt": FORMATS[subsampling],
            "size_bytes": size,
            "size_mb": round(size / 1_000_000, 3),
            "difference_percent": pytest.approx(
                (size - original_size) / original_size * 100, abs=0.01
            ),
        }


@pytest.mark.parametrize("url", ["/chroma", "/chroma/compare"])
def test_missing_video_returns_422(url: str) -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post(url, data={"subsampling": "4:2:0"}).status_code == 422


@pytest.mark.parametrize("url", ["/chroma", "/chroma/compare"])
def test_not_a_video_returns_400(tmp_path: Path, url: str) -> None:
    """A file that is not a video makes FFmpeg fail -> 400 with its message."""
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"this is not a video")
    response = _post(url, fake, {"subsampling": "4:2:0"})
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


@pytest.mark.parametrize("url", ["/chroma", "/chroma/compare"])
def test_audio_only_file_returns_400(tmp_path: Path, url: str) -> None:
    """A valid media file without a video stream -> 400."""
    audio = tmp_path / "audio.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac", str(audio)])
    response = _post(url, audio, {"subsampling": "4:2:0"})
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
