"""Tests for the list of background jobs (GET /jobs)."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import threading
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from app import main
from services.ffmpeg import FFmpegError, run_ffmpeg
from services.jobs import JobRunner

client = TestClient(main.app)

TIMEOUT = 60  # seconds that a job of these tests can take


@pytest.fixture(autouse=True)
def runner(monkeypatch: pytest.MonkeyPatch) -> Iterator[JobRunner]:
    """Give each test an empty job store, without the jobs of the other tests."""
    new_runner = JobRunner()
    monkeypatch.setattr(main, "jobs", new_runner)
    yield new_runner
    new_runner.stop()


def _list(**params: str) -> list[dict[str, Any]]:
    """Return the JSON of GET /jobs."""
    response = client.get("/jobs", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _wait_until_finished() -> None:
    """Wait until no job is queued or running."""
    deadline = time.monotonic() + TIMEOUT
    while any(job["status"] in ("queued", "running") for job in _list()):
        assert time.monotonic() < deadline, "the jobs did not finish"
        time.sleep(0.02)


def _succeed(_on_progress: Any) -> dict[str, Any]:
    """Do the work of a job that ends well."""
    return {"renditions": []}


def _fail(_on_progress: Any) -> dict[str, Any]:
    """Do the work of a job whose FFmpeg command fails."""
    raise FFmpegError("broken video")


def test_no_jobs_gives_an_empty_list() -> None:
    """Without jobs the answer is [], also with a filter."""
    assert _list() == []
    assert _list(status="completed") == []


def test_jobs_are_sorted_newest_first(runner: JobRunner) -> None:
    """The last job created is the first one of the list, even if they are created at once."""
    actions = {"a": "convert", "b": "ladder", "c": "hls"}
    for job_id, action in actions.items():
        runner.submit(job_id, action, _succeed)
    jobs = _list()
    assert [(job["job_id"], job["action"]) for job in jobs] == [
        ("c", "hls"), ("b", "ladder"), ("a", "convert")
    ]
    times = [datetime.fromisoformat(job["created_at"]) for job in jobs]
    assert times == sorted(times, reverse=True)
    for created_at in times:
        assert created_at.utcoffset() == timedelta(0)
        assert abs(datetime.now(timezone.utc) - created_at) < timedelta(seconds=TIMEOUT)


def test_status_and_progress_are_updated(runner: JobRunner) -> None:
    """The list shows each job while it waits, runs and ends, and its creation time is fixed."""
    started, release = threading.Event(), threading.Event()

    def work(on_progress: Any) -> dict[str, Any]:
        """Report 40 % and wait for the test."""
        on_progress(0.4, "Encoding")
        started.set()
        release.wait(TIMEOUT)
        return {"renditions": []}

    created = [runner.submit("first", "convert", work), runner.submit("second", "hls", _fail)]
    try:
        assert started.wait(TIMEOUT)
        second, first = _list()
        assert (first["status"], first["progress"]) == ("running", 40)
        assert (second["status"], second["progress"]) == ("queued", 0)
        assert first["result"] is None and first["error"] is None
        assert [job["job_id"] for job in _list(status="running")] == ["first"]
        assert [job["job_id"] for job in _list(status="queued")] == ["second"]
    finally:
        release.set()  # the worker must not wait if an assert fails

    _wait_until_finished()
    second, first = _list()
    assert (first["status"], first["progress"]) == ("completed", 100)
    assert first["result"] == {"renditions": []} and first["error"] is None
    assert second["status"] == "failed" and second["result"] is None
    assert second["error"] == "FFmpeg error: broken video"
    assert [first["created_at"], second["created_at"]] == [job["created_at"] for job in created]


def test_status_filter(runner: JobRunner) -> None:
    """?status= returns only the jobs with that status, also newest first."""
    for job_id, work in {"a": _succeed, "b": _fail, "c": _succeed}.items():
        runner.submit(job_id, "convert", work)
    _wait_until_finished()
    assert [job["job_id"] for job in _list(status="completed")] == ["c", "a"]
    assert [job["job_id"] for job in _list(status="failed")] == ["b"]
    assert _list(status="running") == []


@pytest.mark.parametrize("status", ["done", "COMPLETED", ""])
def test_invalid_status_returns_422(status: str) -> None:
    """A status that does not exist gives 422, not an empty list."""
    assert client.get("/jobs", params={"status": status}).status_code == 422


def test_real_job_is_in_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A job sent with POST /jobs is listed with the same data as GET /jobs/{job_id}."""
    monkeypatch.setattr(main, "JOBS_DIR", tmp_path)
    clip = tmp_path / "clip.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=1",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(clip),
    ])
    with open(clip, "rb") as fh:
        response = client.post(
            "/jobs", files={"video": fh}, data={"action": "convert", "codec": "vp8"}
        )
    assert response.status_code == 202, response.text
    _wait_until_finished()
    (job,) = _list()
    assert job == client.get(f"/jobs/{response.json()['job_id']}").json()
    assert (job["status"], job["progress"], job["action"]) == ("completed", 100, "convert")
    assert job["result"]["renditions"][0]["file"] == "vp8.webm"
