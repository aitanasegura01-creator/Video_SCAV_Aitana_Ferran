"""Tests for the POST /bbb-container endpoint (video + 3 audio tracks)."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

# Add seminar2/ to the path so tests work from the repo root or from seminar2/
SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
if str(SEMINAR2_ROOT) not in sys.path:
    sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.container import export_audio_files, trim_video
from services.ffmpeg import probe_json, run_ffmpeg

client = TestClient(app)


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 2 s, 320x240 video with one stereo audio track."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2",
        str(path),
    ])
    return path


def _post(video: Path, data: dict[str, str] | None = None):
    """Send ``video`` to /bbb-container with the given form fields."""
    with open(video, "rb") as fh:
        return client.post(
            "/bbb-container", files={"video": (video.name, fh, "video/mp4")}, data=data
        )


def _probe_response(response, out: Path) -> dict:
    """Save the returned MP4 and return its ffprobe description."""
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    out.write_bytes(response.content)
    return probe_json(str(out))


def test_container_has_video_and_three_audio_tracks(
    sample_video: Path, tmp_path: Path
) -> None:
    """The MP4 has exactly 4 streams, in order, all cut to 1 s."""
    response = _post(sample_video, {"duration": "1"})
    info = _probe_response(response, tmp_path / "out.mp4")
    assert "mp4" in info["format"]["format_name"]

    streams = info["streams"]
    assert [(s["codec_type"], s["codec_name"]) for s in streams] == [
        ("video", "h264"), ("audio", "aac"), ("audio", "mp3"), ("audio", "ac3"),
    ]
    _, aac, mp3, ac3 = streams
    assert (aac["channels"], mp3["channels"], ac3["channels"]) == (1, 2, 2)
    assert int(mp3["bit_rate"]) == pytest.approx(96_000, rel=0.05)
    for stream in streams:
        assert float(stream["duration"]) == pytest.approx(1.0, abs=0.1)


def _packets_md5(path: Path, stream: str) -> str:
    """Return the MD5 of one stream's packets, without decoding them."""
    return run_ffmpeg(
        ["-i", str(path), "-map", stream, "-c", "copy", "-f", "md5", "-"]
    ).stdout


def test_export_creates_three_audio_files(sample_video: Path, tmp_path: Path) -> None:
    """Steps 1 and 2 create standalone .aac, .mp3 and .ac3 files of about 1 s."""
    clip = tmp_path / "clip.mp4"
    trim_video(str(sample_video), str(clip), 1)
    paths = [Path(p) for p in export_audio_files(str(clip), str(tmp_path))]
    assert [p.name for p in paths] == [
        "audio_aac_mono.aac", "audio_mp3_stereo.mp3", "audio_ac3.ac3",
    ]
    for path, codec, channels in zip(paths, ["aac", "mp3", "ac3"], [1, 2, 2]):
        info = probe_json(str(path))
        assert info["format"]["format_name"] == codec  # raw file, not an MP4
        assert len(info["streams"]) == 1
        stream = info["streams"][0]
        assert (stream["codec_name"], stream["channels"]) == (codec, channels)
        # Raw .aac has no exact duration (ffprobe guesses it), so decode to measure.
        wav = path.with_suffix(".wav")
        run_ffmpeg(["-i", str(path), str(wav)])
        assert float(probe_json(str(wav))["format"]["duration"]) == pytest.approx(1, abs=0.1)
    mp3_info = probe_json(str(paths[1]))["streams"][0]
    assert int(mp3_info["bit_rate"]) == pytest.approx(96_000, rel=0.05)


def test_container_packages_the_exported_files(
    sample_video: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The endpoint writes the three files and the MP4 contains that same audio."""
    workdir = tmp_path / "work"
    workdir.mkdir()
    # Use a known work folder and skip its deletion, to inspect the files.
    monkeypatch.setattr("app.main.tempfile.mkdtemp", lambda **kwargs: str(workdir))
    monkeypatch.setattr("app.main.shutil.rmtree", lambda *args, **kwargs: None)
    out = tmp_path / "out.mp4"
    _probe_response(_post(sample_video, {"duration": "1"}), out)

    # AAC is not compared: its packets lose the ADTS header inside an MP4.
    assert (workdir / "audio_aac_mono.aac").stat().st_size > 0
    assert _packets_md5(out, "0:a:1") == _packets_md5(workdir / "audio_mp3_stereo.mp3", "0:a:0")
    assert _packets_md5(out, "0:a:2") == _packets_md5(workdir / "audio_ac3.ac3", "0:a:0")


def test_container_default_duration_keeps_short_video(
    sample_video: Path, tmp_path: Path
) -> None:
    """Without ``duration`` (20 s), a 2 s input is kept whole."""
    info = _probe_response(_post(sample_video), tmp_path / "out.mp4")
    assert len(info["streams"]) == 4
    assert float(info["format"]["duration"]) == pytest.approx(2.0, abs=0.1)


def test_container_default_duration_is_20_seconds() -> None:
    """The default is checked in the API schema, without encoding 20 s."""
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    body = next(v for k, v in schemas.items() if "bbb_container" in k)
    assert body["properties"]["duration"]["default"] == 20


@pytest.mark.parametrize("duration", ["0", "-1", "601", "nan", "abc"])
def test_container_invalid_duration_returns_422(sample_video: Path, duration: str) -> None:
    """Out-of-range or non-numeric durations -> 422."""
    assert _post(sample_video, {"duration": duration}).status_code == 422


def test_container_requires_video() -> None:
    """Missing upload -> 422 (FastAPI validation)."""
    assert client.post("/bbb-container", data={"duration": "1"}).status_code == 422


def _assert_ffmpeg_error(response) -> None:
    """Check that the response is a 400 with the FFmpeg message."""
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]


def test_container_not_a_video_returns_400(tmp_path: Path) -> None:
    """A text file -> 400."""
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"this is not a video")
    _assert_ffmpeg_error(_post(fake, {"duration": "1"}))


@pytest.mark.parametrize("source", ["testsrc=size=64x64:duration=1", "sine=duration=1"])
def test_container_missing_track_returns_400(tmp_path: Path, source: str) -> None:
    """A video without audio, or audio without video -> 400."""
    media = tmp_path / "one_track.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", source, str(media)])
    _assert_ffmpeg_error(_post(media, {"duration": "1"}))
