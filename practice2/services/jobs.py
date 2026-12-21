"""Exercise 6: queue of encoding jobs that run in the background, with their progress."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import queue
import threading
from typing import Any, Literal

from services.codecs import CODEC_CONFIGS
from services.ffmpeg import FFmpegError, StepCallback
from services.hls import build_hls
from services.ladder import build_ladder
from services.resolution import get_resolution
from services.transcode import transcode

logger = logging.getLogger(__name__)

JobStatus = Literal["queued", "running", "completed", "failed"]

# The work of a job: it receives the function that reports the progress, and returns the result.
Work = Callable[[StepCallback], dict[str, Any]]


def _now() -> str:
    """Return the current time in ISO 8601, in UTC so it does not depend on the server."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class JobCancelled(Exception):
    """Raised inside a job when the server is stopping."""


@dataclass
class Job:
    """State of a job, with the fields that the API returns."""

    job_id: str
    action: str
    status: JobStatus = "queued"  # queued -> running -> completed or failed
    progress: float = 0.0  # 0 - 100
    current_step: str = "Waiting in the queue"
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: str = field(default_factory=_now)


class JobRunner:
    """In-memory job store with one worker thread.

    The jobs run one at a time, in order: FFmpeg already uses all the CPU cores, so two
    encodings at once would only make both slower. The jobs are lost when the server stops.
    """

    def __init__(self) -> None:
        """Create an empty queue. The thread starts with the first job."""
        self._jobs: dict[str, Job] = {}
        self._queue: queue.Queue[tuple[str, Work] | None] = queue.Queue()
        self._stopping = threading.Event()
        # The worker writes the jobs while the requests read them
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def submit(self, job_id: str, action: str, work: Work) -> dict[str, Any]:
        """Add a job to the queue and return its initial state."""
        with self._lock:
            job = self._jobs[job_id] = Job(job_id, action)
            state = asdict(job)
            if self._worker is None:
                # Daemon: a blocked job can never prevent the server from stopping
                self._worker = threading.Thread(target=self._run_forever, daemon=True)
                self._worker.start()
        self._queue.put((job_id, work))
        return state

    def get(self, job_id: str) -> dict[str, Any] | None:
        """Return a copy of the state of a job, or ``None`` if it does not exist."""
        with self._lock:
            job = self._jobs.get(job_id)
            return asdict(job) if job else None

    def list_jobs(self, status: JobStatus | None = None) -> list[dict[str, Any]]:
        """Return a copy of the state of the jobs, newest first, optionally of one ``status``."""
        with self._lock:
            # A dict keeps the insertion order. It is safer than sorting by created_at: two
            # jobs can have the same time, and the clock of the server can be changed.
            return [
                asdict(job) for job in reversed(self._jobs.values())
                if status is None or job.status == status
            ]

    def stop(self, timeout: float = 5) -> None:
        """Cancel all the jobs and wait for the worker, when the server stops.

        Without this, the FFmpeg process would go on alone after the server. The queued jobs
        are started and cancelled at their first progress report, so they delete their files.
        """
        self._stopping.set()
        self._queue.put(None)  # wakes the worker up if it has nothing to do
        if self._worker:
            self._worker.join(timeout)

    def _update(self, job_id: str, **fields: Any) -> None:
        """Change some fields of a job at once, so nobody reads a half-updated state."""
        with self._lock:
            for name, value in fields.items():
                setattr(self._jobs[job_id], name, value)

    def _fail(self, job_id: str, error: str) -> None:
        """Mark a job as failed, with the message for the client."""
        self._update(job_id, status="failed", current_step="Failed", error=error)

    def _run_forever(self) -> None:
        """Run the jobs of the queue, one after the other."""
        while (item := self._queue.get()) is not None:
            self._run(*item)

    def _run(self, job_id: str, work: Work) -> None:
        """Run one job. An error is saved in the job and never stops the worker."""
        def report(fraction: float, step: str) -> None:
            """Save the progress. 100 % is only for completed jobs, whose files are ready."""
            if self._stopping.is_set():
                raise JobCancelled
            self._update(job_id, progress=min(round(fraction * 100, 1), 99.0), current_step=step)

        self._update(job_id, status="running", current_step="Starting")
        try:
            result = work(report)
        except FFmpegError as exc:
            self._fail(job_id, f"FFmpeg error: {exc.stderr}")
        except JobCancelled:
            self._fail(job_id, "the server was stopped")
        except Exception:  # a bug or a full disk: the job must not stay "running" for ever
            logger.exception("job %s failed", job_id)
            self._fail(job_id, "internal error, see the log of the server")
        else:
            self._update(
                job_id, status="completed", progress=100.0, current_step="Completed",
                result=result,
            )


def _convert(
    input_path: str, output_dir: str, codec: str, on_progress: StepCallback
) -> dict[str, Any]:
    """Encode the video with ``codec`` in ``output_dir`` and describe the file."""
    output = Path(output_dir) / f"{codec}{CODEC_CONFIGS[codec].extension}"
    step = f"Encoding {codec.upper()}"
    on_progress(0, step)
    transcode(
        input_path, str(output), codec, on_progress=lambda fraction: on_progress(fraction, step)
    )
    width, height = get_resolution(str(output))
    return {
        "name": codec,
        "width": width,
        "height": height,
        "size_bytes": os.path.getsize(output),
        "file": output.name,
    }


def process_video(
    action: str,
    input_path: str,
    workdir: str,
    output_dir: str,
    codec: str | None,
    on_progress: StepCallback,
) -> list[dict[str, Any]]:
    """Run ``convert`` (needs ``codec``), ``ladder`` or ``hls`` and describe the renditions.

    The final files are written in ``output_dir`` and the temporary ones in ``workdir``. The
    renditions are the ones of ``build_ladder()`` or ``build_hls()``, but with the name of the
    ``file`` and not its path. A conversion gives a single rendition, named after the codec.
    """
    if action == "hls":
        return build_hls(input_path, workdir, output_dir, on_progress)
    if action == "ladder":
        renditions = build_ladder(input_path, output_dir, on_progress)
        return [
            {key: value for key, value in rendition.items() if key != "path"}
            | {"file": Path(rendition["path"]).name}
            for rendition in renditions
        ]
    if action != "convert" or codec is None:
        raise ValueError(f"unknown action {action!r}, or convert without a codec")
    return [_convert(input_path, output_dir, codec, on_progress)]
