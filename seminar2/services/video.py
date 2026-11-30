"""FFmpeg-backed video helpers used by the Seminar 2 API."""

from __future__ import annotations

from pathlib import Path
import subprocess


class FFmpegError(RuntimeError):
    """Raised when an FFmpeg command fails (e.g. the input is not a valid video)."""


def change_resolution(input_path: Path, output_path: Path, width: int, height: int) -> Path:
    """Scale ``input_path`` to ``width``x``height`` and write it to ``output_path``.

    Video is re-encoded with H.264 (libx264); audio, if present, is copied
    unchanged. Width and height must be positive and even, because H.264 with
    4:2:0 chroma subsampling cannot encode odd dimensions.
    """
    for name, value in (("width", width), ("height", height)):
        if value <= 0 or value % 2 != 0:
            raise ValueError(f"{name} must be a positive even integer, got {value}")

    command = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(input_path),
        "-vf", f"scale={width}:{height}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(output_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise FFmpegError(result.stderr.strip() or "ffmpeg failed")
    return output_path
