"""Single entry point for running FFmpeg and ffprobe.

Every FFmpeg/ffprobe call goes through this module, so the way of running them can be changed
in one place. The questions about a file that several services share are in ``probe.py``.
"""

from collections.abc import Callable, Iterable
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


def parse_component_names(listing: str) -> set[str]:
    """Return the names in the output of ``ffmpeg -encoders`` or ``ffmpeg -filters``.

    FFmpeg has no JSON output for these lists. Each line is "<flags> <name> <description>", so
    the name is the second column. Compare whole names: "libvpx" is also part of "libvpx-vp9".
    """
    rows = (line.split() for line in listing.splitlines())
    return {row[1] for row in rows if len(row) > 1}


def _report_progress(
    lines: Iterable[str], duration: float | None, on_progress: ProgressCallback
) -> None:
    """Read the output of ``-progress`` until it ends, calling ``on_progress`` in each block."""
    done = 0.0
    for line in lines:
        key, _, value = line.strip().partition("=")
        if key != "out_time_us":
            continue
        # The value is "N/A" until the first packet is written
        if duration and value.isdigit():
            done = max(done, min(int(value) / 1_000_000 / duration, 1.0))
        on_progress(done)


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
                _report_progress(process.stdout or (), duration, on_progress)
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
