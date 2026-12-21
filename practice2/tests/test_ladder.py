"""Tests for the POST /ladder endpoint and the encoding ladder service."""

import io
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import pytest
from fastapi.testclient import TestClient
from httpx import Response

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from app.main import app
from services import ladder
from services import transcode as transcode_module
from services.ffmpeg import probe_json, run_ffmpeg, run_ffprobe

client = TestClient(app)


def _make_clip(path: Path, size: str, audio: bool = False) -> Path:
    """Generate a 1 s clip at 10 fps, with an audio track if requested."""
    audio_input = ["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac"] if audio else []
    run_ffmpeg([
        "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration=1", *audio_input,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path),
    ])
    return path


@pytest.fixture(scope="module")
def video_1080p(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1080p clip with audio: it needs the whole ladder."""
    return _make_clip(tmp_path_factory.mktemp("media") / "full.mp4", "1920x1080", audio=True)


@pytest.fixture(scope="module")
def video_480p(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 480p clip without audio."""
    return _make_clip(tmp_path_factory.mktemp("media") / "small.mp4", "854x480")


@pytest.fixture(autouse=True)
def temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make the API create its temp folders in an empty folder that the test can check."""
    root = tmp_path / "api_tmp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


def _post(video: Path, **options: object) -> Response:
    """Send ``video`` to /ladder with the given form fields."""
    with open(video, "rb") as fh:
        return client.post(
            "/ladder",
            files={"video": (video.name, fh, "video/mp4")},
            data={key: str(value) for key, value in options.items()},
        )


def _get_keyframe_times(path: str) -> list[float]:
    """Return the timestamps (s) of the keyframes of a video."""
    result = run_ffprobe([
        "-select_streams", "V:0", "-skip_frame", "nokey",
        "-show_entries", "frame=pts_time", "-of", "json", path,
    ])
    return [float(frame["pts_time"]) for frame in json.loads(result.stdout)["frames"]]


def test_full_ladder_with_1080p_input(video_1080p: Path, temp_root: Path) -> None:
    """A 1080p video gives the 4 renditions, and the JSON describes the real files."""
    response = _post(video_1080p)
    assert response.status_code == 200, response.text
    renditions = response.json()["renditions"]
    assert [
        (r["name"], r["width"], r["height"], r["target_bitrate_kbps"], r["maxrate_kbps"])
        for r in renditions
    ] == [
        ("1080p", 1920, 1080, 4500, 4815),
        ("720p", 1280, 720, 2500, 2675),
        ("480p", 854, 480, 1000, 1070),
        ("360p", 640, 360, 600, 642),
    ]
    for rendition in renditions:
        path = Path(rendition["path"])
        assert path.stat().st_size == rendition["size_bytes"] > 0
        info = probe_json(str(path))
        assert float(info["format"]["duration"]) == pytest.approx(1, abs=0.15)
        video, audio = info["streams"]
        assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
        assert (video["width"], video["height"]) == (rendition["width"], rendition["height"])
        assert (audio["codec_name"], audio["channels"]) == ("aac", 2)
    # The renditions are kept for the client, but the uploaded video is not.
    kept = [path.name for path in temp_root.rglob("*") if path.is_file()]
    assert sorted(kept) == ["1080p.mp4", "360p.mp4", "480p.mp4", "720p.mp4"]


def test_480p_input_is_not_upscaled(video_480p: Path) -> None:
    """The rungs taller than the input are skipped, and the one with its height is kept."""
    renditions = _post(video_480p).json()["renditions"]
    assert [(r["name"], r["width"], r["height"]) for r in renditions] == [
        ("480p", 854, 480), ("360p", 640, 360),
    ]


@pytest.mark.parametrize("size, expected", [
    ("320x240", ("240p", 320, 240)),
    ("161x121", ("120p", 160, 120)),  # odd sizes are rounded down
])
def test_input_smaller_than_the_ladder(
    size: str, expected: tuple[str, int, int], tmp_path: Path
) -> None:
    """A tiny video gives one rendition with its own size and the lowest bitrate."""
    source = tmp_path / "tiny.mkv"
    run_ffmpeg([
        "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration=1", "-c:v", "ffv1",
        str(source),
    ])
    (rendition,) = _post(source).json()["renditions"]
    assert (rendition["name"], rendition["width"], rendition["height"]) == expected
    assert rendition["target_bitrate_kbps"] == 600


def test_rotated_input_is_not_upscaled(video_480p: Path, tmp_path: Path) -> None:
    """The height that counts is the displayed one: 480x854 stored and shown as 854x480."""
    stored, rotated = tmp_path / "stored.mp4", tmp_path / "rotated.mp4"
    run_ffmpeg(["-i", str(video_480p), "-vf", "transpose=1", str(stored)])
    run_ffmpeg(["-display_rotation", "90", "-i", str(stored), "-c", "copy", str(rotated)])
    renditions = _post(rotated).json()["renditions"]
    assert [(r["width"], r["height"]) for r in renditions] == [(854, 480), (640, 360)]


def test_ladder_is_configured_in_one_constant(
    video_480p: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Changing ``ENCODING_LADDER`` is enough to get other renditions."""
    monkeypatch.setattr(
        ladder, "ENCODING_LADDER", [{"name": "low", "height": 144, "bitrate": 200}]
    )
    (rendition,) = _post(video_480p).json()["renditions"]
    assert (rendition["name"], rendition["height"]) == ("low", 144)
    assert rendition["target_bitrate_kbps"] == 200


def test_rate_limit_and_gop_in_the_commands(
    video_1080p: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every rendition is encoded with its VBV limit and keyframes only every 4 seconds."""
    commands: list[list[str]] = []

    def spy(args: list[str]) -> None:
        """Save the command and write an empty output instead of encoding."""
        commands.append(args)
        Path(args[-1]).touch()

    monkeypatch.setattr(transcode_module, "run_ffmpeg", spy)
    monkeypatch.setattr(ladder, "get_resolution", lambda _: (0, 0))
    ladder.build_ladder(str(video_1080p), str(tmp_path))

    options = ("-b:v", "-maxrate", "-bufsize")
    assert [
        tuple(command[command.index(option) + 1] for option in options) for command in commands
    ] == [
        ("4500k", "4815k", "9000k"),
        ("2500k", "2675k", "5000k"),
        ("1000k", "1070k", "2000k"),
        ("600k", "642k", "1200k"),
    ]
    for command in commands:
        assert command[command.index("-sc_threshold") + 1] == "0"
        assert command[command.index("-force_key_frames") + 1] == "expr:gte(t,n_forced*4)"


def test_keyframes_are_aligned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """All the renditions have the same keyframes, and none at the scene cut."""
    monkeypatch.setattr(ladder, "KEYFRAME_INTERVAL", 0.4)  # several GOPs in a 1 s clip
    source = tmp_path / "cut.mp4"
    # From color bars to a fractal after 0.5 s: a scene cut in the middle of a GOP. At 60 fps
    # because x264 does not add keyframes closer than 25 frames to the previous one.
    run_ffmpeg([
        "-f", "lavfi", "-i", "smptebars=size=854x480:rate=60:duration=0.5",
        "-f", "lavfi", "-i", "mandelbrot=size=854x480:rate=60",
        "-filter_complex", "[1:v]trim=duration=0.5[b];[0:v][b]concat=n=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(source),
    ])
    # The cut is a real one: with its default options x264 does add a keyframe there.
    default = tmp_path / "default.mp4"
    transcode_module.transcode(str(source), str(default), "h264", 1000)
    assert _get_keyframe_times(str(default)) == pytest.approx([0, 0.5], abs=0.001)

    renditions = _post(source).json()["renditions"]
    assert len(renditions) == 2
    for rendition in renditions:
        times = _get_keyframe_times(rendition["path"])
        assert times == pytest.approx([0, 0.4, 0.8], abs=0.001)


def test_zip_has_the_renditions(video_480p: Path, temp_root: Path, tmp_path: Path) -> None:
    """With ``as_zip`` the files are returned in a ZIP and nothing is left in the server."""
    response = _post(video_480p, as_zip=True)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert "small_ladder.zip" in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.namelist() == ["480p.mp4", "360p.mp4"]
        archive.extractall(tmp_path)
    for height in (480, 360):
        stream = probe_json(str(tmp_path / f"{height}p.mp4"))["streams"][0]
        assert (stream["codec_name"], stream["height"]) == ("h264", height)
    assert not list(temp_root.iterdir())


def test_missing_file_returns_400() -> None:
    """A request without a file gives 400 (required by the exercise, not FastAPI's 422)."""
    response = client.post("/ladder", data={"as_zip": "true"})
    assert response.status_code == 400
    assert "no video file" in response.json()["detail"]


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"FFmpeg can open text files as videos\n" * 50),
])
def test_invalid_file_returns_400(
    name: str, content: bytes, tmp_path: Path, temp_root: Path
) -> None:
    """Empty files and files that are not a video give 400, and leave no temp files."""
    path = tmp_path / name
    path.write_bytes(content)
    response = _post(path)
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert not list(temp_root.iterdir())


@pytest.mark.parametrize("name, source", [
    ("image.png", ["-i", "testsrc=size=160x120:duration=1", "-frames:v", "1"]),
    ("audio.mp3", ["-i", "sine=duration=1"]),
])
def test_image_or_audio_returns_400(name: str, source: list[str], tmp_path: Path) -> None:
    """Media files that are not a video (image, only audio) give 400."""
    path = tmp_path / name
    run_ffmpeg(["-f", "lavfi", *source, str(path)])
    assert _post(path).status_code == 400


def test_invalid_option_returns_422(video_480p: Path) -> None:
    """A value that is not a boolean gives 422."""
    assert _post(video_480p, as_zip="maybe").status_code == 422
