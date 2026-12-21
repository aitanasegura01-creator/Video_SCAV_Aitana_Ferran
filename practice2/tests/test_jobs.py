"""Tests for the web GUI (GET /), the job queue (POST /jobs, GET /jobs/{job_id}) and progress."""

from collections.abc import Iterator
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from app import main
from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg, run_ffmpeg_with_progress
from services.hls import build_hls
from services.jobs import JobRunner
from services.ladder import build_ladder
from services.transcode import transcode

client = TestClient(main.app)

TIMEOUT = 60  # seconds that a job of these tests can take


@pytest.fixture(scope="module", autouse=True)
def folders(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Path]]:
    """Use empty folders for the outputs and the temp files, not the ones of the project."""
    paths = {name: tmp_path_factory.mktemp(name) for name in ("streams", "outputs", "temp")}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(main, "HLS_DIR", paths["streams"])
        patch.setattr(main.hls_files, "all_directories", [paths["streams"]])
        patch.setattr(main, "JOBS_DIR", paths["outputs"])
        patch.setattr(main.job_files, "all_directories", [paths["outputs"]])
        patch.setattr(tempfile, "tempdir", str(paths["temp"]))
        yield paths


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s 480p clip with audio: its ladder has two renditions."""
    path = tmp_path_factory.mktemp("media") / "clip.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=854x480:rate=10:duration=1",
        "-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path),
    ])
    return path


def _post(video: Path, **options: str) -> Response:
    """Send ``video`` to /jobs with the given form fields."""
    with open(video, "rb") as fh:
        return client.post(
            "/jobs", files={"video": (video.name, fh, "video/mp4")}, data=options
        )


def _wait(runner: JobRunner, job_id: str) -> dict[str, Any]:
    """Return the final state of a job of ``runner``."""
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        job = runner.get(job_id)
        assert job is not None
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(0.02)
    pytest.fail(f"the job did not finish: {job}")


def _run_job(video: Path, **options: str) -> dict[str, Any]:
    """Send a job, wait for it and return the answer of GET /jobs/{job_id}."""
    response = _post(video, **options)
    assert response.status_code == 202, response.text
    created = response.json()
    assert (created["status"], created["progress"]) == ("queued", 0)
    _wait(main.jobs, created["job_id"])
    response = client.get(f"/jobs/{created['job_id']}")
    assert response.status_code == 200
    return response.json()


def _probe_url(url: str, folder: Path) -> dict[str, dict[str, Any]]:
    """Download a file of the API and return its tracks, by type."""
    response = client.get(url)
    assert response.status_code == 200
    path = folder / Path(url).name
    path.write_bytes(response.content)
    return {track["codec_type"]: track for track in probe_json(str(path))["streams"]}


# ---- Web page ----

def test_gui_page_and_its_files() -> None:
    """GET / is the page, all its local URLs are relative, and the files behind them exist."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    for value in ("convert", "ladder", "hls", "vp8", "vp9", "h265", "av1"):
        assert f'value="{value}"' in response.text
    urls = re.findall(r'(?:src|href)="(?!https:|data:)([^"]+)"', response.text)
    assert sorted(urls) == ["static/app.js", "static/hls_player.js", "static/styles.css"]
    for url in urls:
        assert client.get(f"/{url}").status_code == 200


def test_player_page_uses_the_shared_player() -> None:
    """The page of exercise 5 loads the same player code as the GUI."""
    assert 'src="static/hls_player.js"' in client.get("/player").text


def test_codec_wars_table_has_the_real_results() -> None:
    """The table of the page has the values measured in exercise 3."""
    evidence = json.loads((PRACTICE2_ROOT / "evidence" / "ex3_codec_wars.json").read_text())
    table = client.get("/").text.split('id="codec-wars">')[1].split("</tbody>")[0]
    rows = [re.findall(r"<t[hd][^>]*>([^<]+)<", row) for row in table.split("</tr>")[:-1]]
    assert rows == [
        [name, f"{result['vmaf']:.2f}", f"{result['size_bytes'] / 1e6:.2f}",
         f"{result['encoding_time_s']:.2f}"]
        for name, result in zip(
            ("VP8", "VP9", "H.265", "AV1"), evidence["results"], strict=True
        )
    ]


# ---- Jobs ----

@pytest.mark.parametrize("codec, name, file", [
    ("vp8", "vp8", "vp8.webm"), ("vp9", "vp9", "vp9.webm"),
    ("h265", "hevc", "h265.mp4"), ("av1", "av1", "av1.mp4"),
])
def test_convert_job(codec: str, name: str, file: str, clip: Path, tmp_path: Path) -> None:
    """A convert job ends at 100 % with one playable file of the chosen codec."""
    job = _run_job(clip, action="convert", codec=codec)
    assert (job["status"], job["progress"], job["error"]) == ("completed", 100, None)
    assert (job["action"], job["current_step"]) == ("convert", "Completed")
    (rendition,) = job["result"]["renditions"]
    assert rendition["url"] == f"/outputs/{job['job_id']}/{file}"
    assert (rendition["width"], rendition["height"]) == (854, 480)
    tracks = _probe_url(rendition["url"], tmp_path)
    assert tracks["video"]["codec_name"] == name
    assert "audio" in tracks


def test_ladder_job(clip: Path, tmp_path: Path, folders: dict[str, Path]) -> None:
    """A ladder job gives a file per rendition, without the paths of the server."""
    job = _run_job(clip, action="ladder")
    assert (job["status"], job["progress"]) == ("completed", 100)
    renditions = job["result"]["renditions"]
    assert [(r["name"], r["target_bitrate_kbps"]) for r in renditions] == [
        ("480p", 1000), ("360p", 600)
    ]
    for rendition in renditions:
        track = _probe_url(rendition["url"], tmp_path)["video"]
        assert track["codec_name"] == "h264"
        assert (track["width"], track["height"]) == (rendition["width"], rendition["height"])
        # Range requests are what the browser uses to seek
        part = client.get(rendition["url"], headers={"Range": "bytes=0-9"})
        assert (part.status_code, len(part.content)) == (206, 10)
    assert str(folders["outputs"]) not in str(job)
    assert not list(folders["temp"].iterdir())  # the upload was deleted


def test_hls_job(clip: Path, tmp_path: Path) -> None:
    """An HLS job gives the same JSON as POST /hls, and the stream can be downloaded."""
    job = _run_job(clip, action="hls")
    assert (job["status"], job["progress"]) == ("completed", 100)
    result = job["result"]
    assert result["master_url"] == f"/hls/{job['job_id']}/master.m3u8"
    assert result["player_url"] == f"/player?src={result['master_url']}"
    assert client.get(result["master_url"]).text.count("#EXT-X-STREAM-INF") == 2
    for rendition in result["renditions"]:
        assert client.get(rendition["playlist_url"]).status_code == 200
        url = f"/hls/{job['job_id']}/{rendition['name']}_000.ts"
        assert _probe_url(url, tmp_path)["video"]["height"] == rendition["height"]


def test_ffmpeg_error_fails_the_job(
    clip: Path, folders: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """If FFmpeg fails during the job, it has the message, and no files are left."""
    def fail(*_args: Any) -> None:
        """Fail like FFmpeg does."""
        raise FFmpegError("broken video")

    monkeypatch.setattr(main, "process_video", fail)
    outputs = set(folders["outputs"].iterdir())
    job = _run_job(clip, action="ladder")
    assert (job["status"], job["error"]) == ("failed", "FFmpeg error: broken video")
    assert job["result"] is None and job["progress"] < 100
    assert set(folders["outputs"].iterdir()) == outputs
    assert not list(folders["temp"].iterdir())


def test_unknown_job_returns_404() -> None:
    """Jobs and output files that do not exist give 404."""
    assert client.get("/jobs/unknown").status_code == 404
    assert client.get("/outputs/unknown/vp8.webm").status_code == 404


def test_missing_file_returns_400() -> None:
    """A request without a file gives 400, the same as the other endpoints."""
    response = client.post("/jobs", data={"action": "ladder"})
    assert response.status_code == 400
    assert "no video file" in response.json()["detail"]


@pytest.mark.parametrize("options", [
    {}, {"action": "delete"}, {"action": "convert"}, {"action": "convert", "codec": "h264"},
])
def test_invalid_options_return_422(options: dict[str, str], clip: Path) -> None:
    """A missing or unknown action or codec gives 422."""
    assert _post(clip, **options).status_code == 422


@pytest.mark.parametrize("name, content", [
    ("empty.mp4", b""),
    ("fake.mp4", b"this is not a video"),
    ("notes.txt", b"FFmpeg can open text files as videos\n" * 50),
])
def test_invalid_file_returns_400(
    name: str, content: bytes, tmp_path: Path, folders: dict[str, Path]
) -> None:
    """A file that is not a video is rejected at once, without creating a job."""
    path = tmp_path / name
    path.write_bytes(content)
    response = _post(path, action="ladder")
    assert response.status_code == 400
    assert "FFmpeg error" in response.json()["detail"]
    assert not list(folders["temp"].iterdir())


# ---- Queue ----

def test_jobs_run_one_at_a_time_and_survive_errors() -> None:
    """The second job waits for the first one, and also runs if the first one crashes."""
    runner = JobRunner()
    started, release = threading.Event(), threading.Event()

    def crash(on_progress: Any) -> dict[str, Any]:
        """Report half of the work, wait for the test and fail with an unexpected error."""
        on_progress(0.5, "Half")
        started.set()
        release.wait(TIMEOUT)
        raise KeyError("bug")

    runner.submit("first", "convert", crash)
    runner.submit("second", "convert", lambda on_progress: {"ok": True})
    assert started.wait(TIMEOUT)
    first, second = runner.get("first"), runner.get("second")
    assert first and second
    assert (first["status"], first["progress"], first["current_step"]) == ("running", 50, "Half")
    assert second["status"] == "queued"
    release.set()
    assert _wait(runner, "second")["result"] == {"ok": True}
    first = _wait(runner, "first")
    assert first["status"] == "failed"
    assert "bug" not in first["error"]  # the details are only in the log of the server


def test_stop_cancels_the_running_and_queued_jobs(clip: Path) -> None:
    """Stopping the server ends FFmpeg at once, and lets every job delete its files."""
    runner = JobRunner()
    started = threading.Event()
    cleaned: list[str] = []

    def encode(on_progress: Any) -> dict[str, Any]:
        """Run an FFmpeg command that would last for ten minutes."""
        def report(fraction: float) -> None:
            """Tell the test that FFmpeg is running."""
            started.set()
            on_progress(fraction, "Encoding")

        try:
            run_ffmpeg_with_progress(
                ["-re", "-stream_loop", "600", "-i", str(clip), "-f", "null", "-"], 600, report
            )
        finally:
            cleaned.append("job")
        return {}

    runner.submit("running", "convert", encode)
    runner.submit("queued", "convert", encode)
    assert started.wait(TIMEOUT)
    start = time.monotonic()
    runner.stop(timeout=30)
    assert time.monotonic() - start < 10
    for job_id in ("running", "queued"):
        job = runner.get(job_id)
        assert job and (job["status"], job["error"]) == ("failed", "the server was stopped")
    assert len(cleaned) == 2


# ---- Progress ----

def _assert_is_progress(values: list[float]) -> None:
    """Check that the values go from 0 to 1 without going down."""
    assert values == sorted(values)
    assert values[0] >= 0 and values[-1] == pytest.approx(1)


def test_progress_is_the_encoded_time(clip: Path, tmp_path: Path) -> None:
    """The values come from the time written by FFmpeg, not only from its end."""
    values: list[float] = []
    # -re reads the 1 s clip in real time, so FFmpeg has time to report in the middle
    run_ffmpeg_with_progress(
        ["-re", "-i", str(clip), "-c", "copy", str(tmp_path / "out.mp4")], 1.0, values.append
    )
    _assert_is_progress(values)
    assert any(0 < value < 1 for value in values)


def test_progress_without_duration(clip: Path, tmp_path: Path) -> None:
    """If the duration is not known, the progress is 0 until the end."""
    values: list[float] = []
    run_ffmpeg_with_progress(
        ["-i", str(clip), "-c", "copy", str(tmp_path / "out.mp4")], None, values.append
    )
    assert values[-1] == 1 and set(values[:-1]) <= {0}


def test_progress_run_raises_the_ffmpeg_message() -> None:
    """An FFmpeg failure gives FFmpegError with its stderr, the same as run_ffmpeg."""
    with pytest.raises(FFmpegError, match="No such file"):
        run_ffmpeg_with_progress(["-i", "missing.mp4", "-f", "null", "-"], 1.0, lambda _: None)


def test_two_pass_progress_covers_both_passes(clip: Path, tmp_path: Path) -> None:
    """The first pass ends at 50 % and the second one at 100 %."""
    values: list[float] = []
    transcode(
        str(clip), str(tmp_path / "out.webm"), "vp8", 200, 120,
        two_pass=True, on_progress=values.append,
    )
    _assert_is_progress(values)
    assert 0.5 in values


def test_ladder_and_hls_progress(clip: Path, tmp_path: Path) -> None:
    """The progress goes through all the renditions, and the big ones have a bigger part."""
    calls: list[tuple[float, str]] = []

    def save(fraction: float, step: str) -> None:
        """Save each call of the callback."""
        calls.append((fraction, step))

    build_ladder(str(clip), str(tmp_path), save)
    _assert_is_progress([fraction for fraction, _ in calls])
    steps = list(dict.fromkeys(step for _, step in calls))
    assert steps == ["Encoding 480p (1/2)", "Encoding 360p (2/2)"]
    end_of_480p = max(fraction for fraction, step in calls if "480p" in step)
    assert end_of_480p == pytest.approx(480 / (480 + 360))

    calls.clear()
    (tmp_path / "stream").mkdir()
    build_hls(str(clip), str(tmp_path), str(tmp_path / "stream"), save)
    values = [fraction for fraction, _ in calls]
    assert values == sorted(values)
    assert list(dict.fromkeys(step for _, step in calls)) == [
        *steps, "Packaging 480p (1/2)", "Packaging 360p (2/2)"
    ]
