"""Single entry point for running FFmpeg and ffprobe.

Every FFmpeg/ffprobe call in Seminar 2 goes through this module, so that
switching later to the FFmpeg Docker container from Practice 1 only means
changing the two wrappers below.
"""

from collections.abc import Callable
import json
import subprocess
import tempfile
from typing import Any

# Progress of one task (0 to 1), and the same with the name of the current step.
ProgressCallback = Callable[[float], None]
StepCallback = Callable[[float, str], None]


class FFmpegError(RuntimeError):
    """Raised when ffmpeg/ffprobe exits with a non-zero return code."""

    def __init__(self, stderr: str) -> None:
        """Store FFmpeg's stderr so the API can return it to the client."""
        self.stderr = stderr.strip()
        super().__init__(self.stderr)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command (list of args, never shell=True) and check its result."""
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError as exc:  # binary not installed
        raise FFmpegError(f"{command[0]} not found: {exc}") from exc
    if result.returncode != 0:
        raise FFmpegError(result.stderr)
    return result


def run_ffmpeg(
    args: list[str], binary: str = "ffmpeg"
) -> subprocess.CompletedProcess[str]:
    """Run ffmpeg with the given args, overwriting outputs and without banner.

    ``binary`` allows using another FFmpeg build, e.g. one that includes libvmaf.
    """
    return _run([binary, "-y", "-hide_banner", *args])


def run_ffmpeg_with_progress(
    args: list[str], duration: float | None, on_progress: ProgressCallback
) -> None:
    """Run ffmpeg like ``run_ffmpeg``, calling ``on_progress`` about twice per second.

    The progress is the time already written divided by ``duration`` (seconds), and never goes
    down. If the duration is not known, it is 0 until the end. An exception in ``on_progress``
    stops FFmpeg, so it can be used to cancel the encoding.
    """
    # -progress writes blocks of "key=value" lines, made to be read by other programs.
    # See https://ffmpeg.org/ffmpeg.html (option -progress)
    command = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-progress", "pipe:1", *args]
    done = 0.0
    # stderr goes to a file: with a second pipe that nobody reads, FFmpeg could fill it and
    # wait for ever.
    with tempfile.TemporaryFile("w+", errors="replace") as log:
        try:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, text=True
            )
        except FileNotFoundError as exc:  # binary not installed
            raise FFmpegError(f"ffmpeg not found: {exc}") from exc
        with process:
            try:
                for line in process.stdout or ():
                    key, _, value = line.strip().partition("=")
                    if key != "out_time_us":
                        continue
                    # The value is "N/A" until the first packet is written
                    if duration and value.isdigit():
                        done = max(done, min(int(value) / 1_000_000 / duration, 1.0))
                    on_progress(done)
            except BaseException:  # do not leave FFmpeg running if the callback fails
                process.kill()
                raise
        if process.returncode != 0:
            log.seek(0)
            raise FFmpegError(log.read())
    on_progress(1.0)


def run_ffprobe(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run ffprobe with the given args, without banner."""
    return _run(["ffprobe", "-v", "error", "-hide_banner", *args])


def probe_json(path: str, extra_args: list[str] | None = None) -> dict[str, Any]:
    """Return ffprobe's JSON description (format + streams) of a media file."""
    args = [*(extra_args or []), "-show_format", "-show_streams", "-of", "json", path]
    return json.loads(run_ffprobe(args).stdout)


def get_duration(path: str) -> float | None:
    """Return the duration of a file in seconds, or ``None`` if the file does not have it."""
    duration = probe_json(path)["format"].get("duration")
    return float(duration) if duration else None
