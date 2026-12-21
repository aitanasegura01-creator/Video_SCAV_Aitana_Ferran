"""Tests for the POST /convert endpoint and the transcode() service."""

from pathlib import Path
import sys
import tempfile
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from app.main import app
from services.codecs import TARGET_CODECS
from services.ffmpeg import probe_json, run_ffmpeg
from services import transcode as transcode_module
from services.transcode import transcode

client = TestClient(app)

# codec -> ffprobe video codec, audio codec, extension, media type and container
EXPECTED = {
    "vp8": ("vp8", "opus", ".webm", "video/webm", "matroska,webm"),
    "vp9": ("vp9", "opus", ".webm", "video/webm", "matroska,webm"),
    "h265": ("hevc", "aac", ".mp4", "video/mp4", "mov,mp4,m4a,3gp,3g2,mj2"),
    "av1": ("av1", "aac", ".mp4", "video/mp4", "mov,mp4,m4a,3gp,3g2,mj2"),
}


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s, 320x240 video with two audio tracks: 5.1 AC3 and mono MP3."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
        "-map", "0:v", "-map", "1:a", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a:0", "ac3", "-ac:a:0", "6", "-c:a:1", "libmp3lame", "-ac:a:1", "1",
        str(path),
    ])
    return path


@pytest.fixture(scope="module")
def noise_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s, 320x240 video with noise: hard to compress, so bitrate matters."""
    path = tmp_path_factory.mktemp("media") / "noise.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1,noise=alls=40:allf=t",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path),
    ])
    return path


@pytest.fixture
def temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make the API create its temp folders in an empty folder that the test can check."""
    root = tmp_path / "api_tmp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


def _post(video: Path, **options: object) -> Response:
    """Send ``video`` to /convert with the given form fields."""
    with open(video, "rb") as fh:
        return client.post(
            "/convert",
            files={"video": (video.name, fh, "video/mp4")},
            data={key: str(value) for key, value in options.items()},
        )


def _probe_response(response: Response, tmp_path: Path, extension: str) -> dict[str, Any]:
    """Save the returned file and return its ffprobe description."""
    assert response.status_code == 200, response.text
    path = tmp_path / f"result{extension}"
    path.write_bytes(response.content)
    return probe_json(str(path))


@pytest.mark.parametrize("codec", EXPECTED)
def test_convert_codec_container_and_audio(
    codec: str, sample_video: Path, tmp_path: Path, temp_root: Path
) -> None:
    """Each codec gives the right container, video and a single stereo audio track."""
    video_codec, audio_codec, extension, media_type, container = EXPECTED[codec]
    response = _post(sample_video, codec=codec)
    info = _probe_response(response, tmp_path, extension)

    assert response.headers["content-type"] == media_type
    assert f"sample_{codec}{extension}" in response.headers["content-disposition"]
    assert info["format"]["format_name"] == container
    assert float(info["format"]["duration"]) == pytest.approx(1, abs=0.15)

    assert [s["codec_type"] for s in info["streams"]] == ["video", "audio"]
    video, audio = info["streams"]
    assert (video["codec_name"], video["pix_fmt"]) == (video_codec, "yuv420p")
    assert (video["width"], video["height"]) == (320, 240)  # size kept by default
    assert (audio["codec_name"], audio["channels"]) == (audio_codec, 2)
    if codec == "h265":
        assert video["codec_tag_string"] == "hvc1"
    assert not list(temp_root.iterdir())  # temp folder deleted after the response


@pytest.mark.parametrize("codec", EXPECTED)
def test_convert_bitrate_and_height(codec: str, noise_video: Path, tmp_path: Path) -> None:
    """The height scales the video, and a higher bitrate gives a much bigger file."""
    extension = EXPECTED[codec][2]
    sizes = []
    for bitrate in (100, 1000):
        response = _post(noise_video, codec=codec, bitrate=bitrate, height=120)
        info = _probe_response(response, tmp_path, extension)
        # The input has no audio, so the output only has the video track.
        assert [(s["width"], s["height"]) for s in info["streams"]] == [(160, 120)]
        sizes.append(len(response.content))
    assert sizes[1] > 2 * sizes[0]


@pytest.mark.parametrize("codec", EXPECTED)
def test_convert_odd_size_is_rounded(codec: str, tmp_path: Path) -> None:
    """Odd sizes are rounded down to even, because some encoders reject them."""
    source = tmp_path / "odd.mkv"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=161x121:rate=10:duration=1",
        "-c:v", "ffv1", str(source),
    ])
    info = _probe_response(_post(source, codec=codec), tmp_path, EXPECTED[codec][2])
    assert (info["streams"][0]["width"], info["streams"][0]["height"]) == (160, 120)


@pytest.mark.parametrize("options", [
    {"codec": "h264"},
    {"codec": "VP9"},
    {"codec": ""},
    {},
    {"codec": "vp8", "bitrate": 0},
    {"codec": "vp8", "bitrate": -5},
    {"codec": "vp8", "bitrate": "fast"},
    {"codec": "vp8", "bitrate": 100_001},
    {"codec": "vp8", "height": 0},
    {"codec": "vp8", "height": 121},
    {"codec": "vp8", "height": 7682},
])
def test_convert_invalid_options_return_422(
    options: dict[str, object], sample_video: Path
) -> None:
    """An unknown or missing codec, or a bad bitrate or height, gives 422."""
    assert _post(sample_video, **options).status_code == 422


def test_convert_missing_file_returns_400() -> None:
    """A request without a file gives 400 (required by the exercise, not FastAPI's 422)."""
    response = client.post("/convert", data={"codec": "vp9"})
    assert response.status_code == 400
    assert "no video file" in response.json()["detail"]


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"FFmpeg can open text files as videos\n" * 50),
])
def test_convert_invalid_file_returns_400(
    name: str, content: bytes, tmp_path: Path, temp_root: Path
) -> None:
    """Empty files and files that are not a video give 400, and leave no temp files."""
    path = tmp_path / name
    path.write_bytes(content)
    response = _post(path, codec="vp9")
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert not list(temp_root.iterdir())


@pytest.mark.parametrize("name, source", [
    ("image.png", ["-i", "testsrc=size=160x120:duration=1", "-frames:v", "1"]),
    ("audio.mp3", ["-i", "sine=duration=1"]),
])
def test_convert_image_or_audio_returns_400(
    name: str, source: list[str], tmp_path: Path
) -> None:
    """Media files that are not a video (image, only audio) give 400."""
    path = tmp_path / name
    run_ffmpeg(["-f", "lavfi", *source, str(path)])
    assert _post(path, codec="vp9").status_code == 400


def test_transcode_unknown_codec_raises(sample_video: Path, tmp_path: Path) -> None:
    """The service rejects unknown codecs by itself (exercises 3 and 4 call it directly)."""
    with pytest.raises(ValueError, match="mpeg2"):
        transcode(str(sample_video), str(tmp_path / "out.mp4"), "mpeg2")


def test_configs_match_the_api_codecs() -> None:
    """The codecs accepted by /convert are the target ones (H.264 is only for the ladder)."""
    assert set(TARGET_CODECS) == set(EXPECTED)


@pytest.mark.parametrize("codec", EXPECTED)
def test_transcode_accepts_maxrate(codec: str, noise_video: Path, tmp_path: Path) -> None:
    """Every encoder works with a bitrate limit (needed for the encoding ladder)."""
    output = tmp_path / f"out{EXPECTED[codec][2]}"
    transcode(str(noise_video), str(output), codec, 300, 120, maxrate=450, bufsize=600)
    assert probe_json(str(output))["streams"][0]["codec_name"] == EXPECTED[codec][0]


@pytest.mark.parametrize("codec", ["vp8", "vp9"])
def test_transcode_two_pass(codec: str, sample_video: Path, tmp_path: Path) -> None:
    """Two passes give a normal file, with audio, and leave no statistics files behind."""
    output = tmp_path / "out.webm"
    transcode(str(sample_video), str(output), codec, 300, two_pass=True)
    streams = probe_json(str(output))["streams"]
    assert [s["codec_name"] for s in streams] == [codec, "opus"]
    assert list(tmp_path.iterdir()) == [output]


def test_transcode_rate_options_in_the_command(
    sample_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit and the passes are only added to the FFmpeg command when requested."""
    commands: list[list[str]] = []
    monkeypatch.setattr(transcode_module, "run_ffmpeg", commands.append)
    transcode(str(sample_video), "out.webm", "vp9", 1000)
    assert len(commands) == 1
    assert not {"-maxrate", "-bufsize", "-pass"} & set(commands[0])

    commands.clear()
    transcode(
        str(sample_video), "out.webm", "vp9", 1000, maxrate=1500, bufsize=2000, two_pass=True
    )
    assert [command[command.index("-pass") + 1] for command in commands] == ["1", "2"]
    for command in commands:
        assert command[command.index("-maxrate") + 1] == "1500k"
        assert command[command.index("-bufsize") + 1] == "2000k"


@pytest.mark.parametrize("codec, options", [
    ("vp9", {"bitrate": 1000, "maxrate": 1500}),
    ("vp9", {"bitrate": 1000, "bufsize": 2000}),
    ("vp9", {"maxrate": 1500, "bufsize": 2000}),
    ("vp9", {"bitrate": 1000, "maxrate": 900, "bufsize": 2000}),
    ("vp9", {"two_pass": True}),
    ("h265", {"bitrate": 1000, "two_pass": True}),
    ("av1", {"bitrate": 1000, "two_pass": True}),
    ("vp9", {"keyframe_interval": 4}),
    ("h264", {"keyframe_interval": 0}),
])
def test_transcode_incompatible_options_raise(
    codec: str, options: dict[str, Any], sample_video: Path, tmp_path: Path
) -> None:
    """Options that do not work together are rejected before running FFmpeg."""
    output = tmp_path / "out.webm"
    with pytest.raises(ValueError):
        transcode(str(sample_video), str(output), codec, **options)
    assert not output.exists()
