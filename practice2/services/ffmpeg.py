"""Single entry point for running FFmpeg and ffprobe.

Every FFmpeg/ffprobe call in Seminar 2 goes through this module, so that
switching later to the FFmpeg Docker container from Practice 1 only means
changing the two wrappers below.
"""

import json
import subprocess
from typing import Any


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


def run_ffprobe(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run ffprobe with the given args, without banner."""
    return _run(["ffprobe", "-v", "error", "-hide_banner", *args])


def probe_json(path: str, extra_args: list[str] | None = None) -> dict[str, Any]:
    """Return ffprobe's JSON description (format + streams) of a media file."""
    args = [*(extra_args or []), "-show_format", "-show_streams", "-of", "json", path]
    return json.loads(run_ffprobe(args).stdout)
