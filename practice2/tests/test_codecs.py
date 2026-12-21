"""Tests for the GET /codecs endpoint (target codecs and their encoders)."""

from pathlib import Path
from subprocess import CompletedProcess
import sys

import pytest
from fastapi.testclient import TestClient

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from app.main import app
from services import codecs
from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg

client = TestClient(app)

# Encoder of each codec, and the codec name that ffprobe gives to its output.
EXPECTED = {
    "vp8": ("libvpx", "vp8"),
    "vp9": ("libvpx-vp9", "vp9"),
    "h265": ("libx265", "hevc"),
    "av1": ("libsvtav1", "av1"),
}

# Shortened "ffmpeg -encoders" output of a build with VP9 but without VP8.
ENCODERS_WITHOUT_VP8 = """Encoders:
 V..... = Video
 ------
 V....D libvpx-vp9           libvpx VP9 (codec vp9)
 V....D libx265              libx265 H.265 / HEVC (codec hevc)
"""


def test_codecs_lists_the_four_targets() -> None:
    """The four codecs are returned in order, each one with its encoder."""
    response = client.get("/codecs")
    assert response.status_code == 200
    items = response.json()["codecs"]
    assert [(item["codec"], item["encoder"]) for item in items] == [
        (codec, encoder) for codec, (encoder, _) in EXPECTED.items()
    ]
    assert all(isinstance(item["available"], bool) for item in items)


@pytest.mark.parametrize("codec", EXPECTED)
def test_available_encoder_produces_its_codec(codec: str, tmp_path: Path) -> None:
    """An encoder reported as available really encodes a clip in that codec."""
    item = next(i for i in client.get("/codecs").json()["codecs"] if i["codec"] == codec)
    if not item["available"]:
        pytest.skip(f"{item['encoder']} is not in this FFmpeg build")

    output = tmp_path / "output.mkv"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=1",
        "-pix_fmt", "yuv420p", "-c:v", item["encoder"], str(output),
    ])
    assert probe_json(str(output))["streams"][0]["codec_name"] == EXPECTED[codec][1]


def test_codecs_reports_missing_encoders(monkeypatch: pytest.MonkeyPatch) -> None:
    """Encoders missing in the build are unavailable (libvpx is not libvpx-vp9)."""
    monkeypatch.setattr(
        codecs, "run_ffmpeg", lambda args: CompletedProcess(args, 0, ENCODERS_WITHOUT_VP8, "")
    )
    items = client.get("/codecs").json()["codecs"]
    assert {item["codec"]: item["available"] for item in items} == {
        "vp8": False, "vp9": True, "h265": True, "av1": False,
    }


def test_codecs_ffmpeg_failure_returns_400(monkeypatch: pytest.MonkeyPatch) -> None:
    """An FFmpeg failure gives a 400 with its message, not a 500."""
    def fail(args: list[str]) -> None:
        raise FFmpegError("ffmpeg not found")

    monkeypatch.setattr(codecs, "run_ffmpeg", fail)
    response = client.get("/codecs")
    assert response.status_code == 400
    assert "ffmpeg not found" in response.json()["detail"]
