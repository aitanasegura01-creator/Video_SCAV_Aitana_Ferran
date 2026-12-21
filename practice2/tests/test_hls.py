"""Tests for POST /hls, the static files of the streams and the web player."""

from collections.abc import Iterator
from pathlib import Path
import re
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

from app import main
from services import hls, ladder
from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg

client = TestClient(main.app)


@pytest.fixture(scope="module")
def media(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a folder for the clips of this module."""
    return tmp_path_factory.mktemp("media")


@pytest.fixture(scope="module", autouse=True)
def folders(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Path]]:
    """Use empty folders for the streams and the temp files, not the ones of the project."""
    streams, temp = tmp_path_factory.mktemp("streams"), tmp_path_factory.mktemp("api_tmp")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(main, "HLS_DIR", streams)
        patch.setattr(main.hls_files, "all_directories", [streams])
        patch.setattr(tempfile, "tempdir", str(temp))
        yield {"streams": streams, "temp": temp}


def _make_clip(path: Path, size: str, audio: bool = False) -> Path:
    """Generate a 1 s clip at 10 fps, with an audio track if requested."""
    audio_input = ["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac"] if audio else []
    run_ffmpeg([
        "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration=1", *audio_input,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path),
    ])
    return path


def _post(video: Path) -> Response:
    """Send ``video`` to /hls."""
    with open(video, "rb") as fh:
        return client.post("/hls", files={"video": (video.name, fh, "video/mp4")})


def _get_variants(master: str) -> list[tuple[dict[str, str], str]]:
    """Return the attributes and the URL of each variant of a master playlist."""
    lines = master.splitlines()
    return [
        # A value can be a quoted string with commas inside (CODECS)
        (dict(re.findall(r'([A-Z-]+)=("[^"]*"|[^,]*)', line)), lines[index + 1])
        for index, line in enumerate(lines) if line.startswith("#EXT-X-STREAM-INF:")
    ]


@pytest.fixture(scope="module")
def stream(media: Path) -> dict[str, Any]:
    """Create the stream of a 1080p clip with audio, and return the response."""
    response = _post(_make_clip(media / "full.mp4", "1920x1080", audio=True))
    assert response.status_code == 200, response.text
    return response.json()


def test_response_describes_the_stream(
    stream: dict[str, Any], folders: dict[str, Path]
) -> None:
    """The JSON has the URLs and one rendition per rung, without paths of the server."""
    base_url = f"/hls/{stream['stream_id']}"
    assert stream["master_url"] == f"{base_url}/master.m3u8"
    assert stream["player_url"] == f"/player?src={base_url}/master.m3u8"
    assert [
        (r["name"], r["width"], r["height"], r["target_bitrate_kbps"], r["playlist_url"])
        for r in stream["renditions"]
    ] == [
        ("1080p", 1920, 1080, 4500, f"{base_url}/1080p.m3u8"),
        ("720p", 1280, 720, 2500, f"{base_url}/720p.m3u8"),
        ("480p", 854, 480, 1000, f"{base_url}/480p.m3u8"),
        ("360p", 640, 360, 600, f"{base_url}/360p.m3u8"),
    ]
    assert str(folders["streams"]) not in str(stream)


def test_only_the_stream_is_kept(stream: dict[str, Any], folders: dict[str, Path]) -> None:
    """The playlists and segments stay in the server, but not the upload nor the MP4 files."""
    kept = sorted(path.name for path in (folders["streams"] / stream["stream_id"]).iterdir())
    assert kept == sorted(
        ["master.m3u8"]
        + [f"{name}{end}" for name in ("1080p", "720p", "480p", "360p")
           for end in (".m3u8", "_000.ts")]
    )
    assert not list(folders["temp"].iterdir())


def test_master_playlist(stream: dict[str, Any], folders: dict[str, Path]) -> None:
    """The master has the real bandwidth, the resolution and the codecs of every rung."""
    response = client.get(stream["master_url"])
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.apple.mpegurl")
    assert response.text.startswith("#EXTM3U\n")
    variants = _get_variants(response.text)
    assert [(attributes["RESOLUTION"], url) for attributes, url in variants] == [
        ("1920x1080", "1080p.m3u8"), ("1280x720", "720p.m3u8"),
        ("854x480", "480p.m3u8"), ("640x360", "360p.m3u8"),
    ]
    for (attributes, _), rendition in zip(variants, stream["renditions"], strict=True):
        # With a single segment, the peak is the bitrate of that file
        segment = folders["streams"] / stream["stream_id"] / f"{rendition['name']}_000.ts"
        bitrate = segment.stat().st_size * 8  # the clip lasts 1 s
        assert int(attributes["BANDWIDTH"]) == rendition["bandwidth"]
        assert rendition["bandwidth"] == pytest.approx(bitrate, rel=0.15)
        assert re.fullmatch(r'"avc1\.6400[0-9A-F]{2},mp4a\.40\.2"', attributes["CODECS"])


def test_variant_playlists_and_segments(stream: dict[str, Any], tmp_path: Path) -> None:
    """Every variant is a complete VOD playlist, and its .ts segment has the right video."""
    for rendition in stream["renditions"]:
        response = client.get(rendition["playlist_url"])
        assert response.status_code == 200
        lines = response.text.splitlines()
        assert "#EXT-X-PLAYLIST-TYPE:VOD" in lines
        assert lines[-1] == "#EXT-X-ENDLIST"
        (name,) = [line for line in lines if not line.startswith("#")]
        assert name == f"{rendition['name']}_000.ts"
        assert rendition["segments"] == 1

        segment = client.get(f"/hls/{stream['stream_id']}/{name}")
        assert segment.status_code == 200
        assert segment.headers["content-type"] == "video/mp2t"
        path = tmp_path / name
        path.write_bytes(segment.content)
        info = probe_json(str(path))
        assert info["format"]["format_name"] == "mpegts"
        tracks = {track["codec_type"]: track for track in info["streams"]}
        assert tracks["audio"]["codec_name"] == "aac"
        assert tracks["video"]["codec_name"] == "h264"
        assert (tracks["video"]["width"], tracks["video"]["height"]) == (
            rendition["width"], rendition["height"]
        )


def test_segments_are_cut_at_the_same_times(
    media: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With several segments, all the renditions change of segment at the same times.

    The clip is 480p without audio, so it also covers a stream without the higher rungs.
    """
    # Several segments in a 1 s clip
    monkeypatch.setattr(ladder, "KEYFRAME_INTERVAL", 0.4)
    monkeypatch.setattr(hls, "KEYFRAME_INTERVAL", 0.4)
    data = _post(_make_clip(media / "small.mp4", "854x480")).json()
    assert [r["name"] for r in data["renditions"]] == ["480p", "360p"]
    for rendition in data["renditions"]:
        lines = client.get(rendition["playlist_url"]).text.splitlines()
        durations = [
            float(line.split(":")[1].rstrip(",")) for line in lines if "#EXTINF" in line
        ]
        assert durations == pytest.approx([0.4, 0.4, 0.2], abs=0.001)
        assert [line for line in lines if not line.startswith("#")] == [
            f"{rendition['name']}_{index:03d}.ts" for index in range(3)
        ]
    for attributes, _ in _get_variants(client.get(data["master_url"]).text):
        assert "mp4a" not in attributes["CODECS"]


def test_ladder_is_packaged_without_encoding(
    media: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The packaging command copies the streams into segments of 4 seconds."""
    commands: list[list[str]] = []

    def spy(args: list[str]) -> None:
        """Save the command and run it."""
        commands.append(args)
        run_ffmpeg(args)

    monkeypatch.setattr(hls, "run_ffmpeg", spy)
    clip = _make_clip(media / "tiny.mp4", "160x120")
    (tmp_path / "out").mkdir()
    hls.build_hls(str(clip), str(tmp_path), str(tmp_path / "out"))
    (command,) = commands
    options = ("-c", "-hls_time", "-hls_playlist_type")
    assert [command[command.index(option) + 1] for option in options] == ["copy", "4", "vod"]


@pytest.mark.parametrize("segments, expected", [
    ([(4, 1000), (4, 3000)], (6000, 4000)),
    # A last segment of 0.1 s is not a peak by itself, only together with the previous one
    ([(4, 1000), (0.1, 100)], (round(1100 * 8 / 4.1), round(1100 * 8 / 4.1))),
])
def test_bandwidth_is_the_peak(
    segments: list[tuple[float, int]], expected: tuple[int, int]
) -> None:
    """BANDWIDTH is the peak bitrate as the HLS standard defines it, not the average."""
    assert hls.get_bandwidth(segments) == expected


def test_segments_without_duration_are_an_error() -> None:
    """A playlist without any duration gives the error that the API turns into a 400."""
    with pytest.raises(FFmpegError):
        hls.get_bandwidth([(0, 1000)])


def test_unknown_stream_returns_404(stream: dict[str, Any]) -> None:
    """Streams that do not exist and files outside the folder are not served."""
    assert client.get("/hls/unknown/master.m3u8").status_code == 404
    assert client.get("/hls/%2e%2e/%2e%2e/app/main.py").status_code == 404


def test_player_page() -> None:
    """The player is an HTML page with hls.js, the quality selector and the live label."""
    response = client.get("/player", params={"src": "/hls/x/master.m3u8"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    for text in ("hls.min.js", 'id="quality"', ">Auto</option>", 'id="playing"'):
        assert text in response.text


def test_missing_file_returns_400() -> None:
    """A request without a file gives 400, the same as /convert and /ladder."""
    response = client.post("/hls")
    assert response.status_code == 400
    assert "no video file" in response.json()["detail"]


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"FFmpeg can open text files as videos\n" * 50),
])
def test_invalid_file_returns_400(
    name: str, content: bytes, tmp_path: Path, folders: dict[str, Path]
) -> None:
    """Files that are not a video give 400, and leave neither streams nor temp files."""
    streams = set(folders["streams"].iterdir())
    path = tmp_path / name
    path.write_bytes(content)
    response = _post(path)
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert set(folders["streams"].iterdir()) == streams
    assert not list(folders["temp"].iterdir())


def test_audio_file_returns_400(tmp_path: Path) -> None:
    """A media file without video gives 400."""
    path = tmp_path / "audio.mp3"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=duration=1", str(path)])
    assert _post(path).status_code == 400
