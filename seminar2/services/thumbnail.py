"""Extract a single JPEG thumbnail frame from a video using FFmpeg."""

import json
from pathlib import Path

from services.ffmpeg import FFmpegError, run_ffmpeg, run_ffprobe


def get_duration(video_path: str) -> float:
    """Return the video duration in seconds using ffprobe JSON output.

    Raises FFmpegError if the file is unreadable or has no valid duration.
    """
    result = run_ffprobe(
        ["-v", "error", "-show_entries", "format=duration", "-of", "json", video_path]
    )
    data = json.loads(result.stdout)
    duration_str = data.get("format", {}).get("duration")
    if duration_str is None:
        raise FFmpegError("Could not read video duration from container.")

    try:
        duration = float(duration_str)
    except ValueError as exc:
        raise FFmpegError(f"Invalid video duration value: {duration_str}") from exc

    if duration <= 0:
        raise FFmpegError("Video has zero or negative duration.")
    return duration


def extract_thumbnail(input_path: str, output_path: str, timestamp: float = 1.0) -> None:
    """Extract a single JPEG frame at ``timestamp`` seconds into ``output_path``.

    Validates that ``timestamp`` does not exceed the video duration before
    invoking FFmpeg. Raises FFmpegError on invalid media or out-of-range time.
    """
    duration = get_duration(input_path)
    if timestamp > duration:
        raise FFmpegError(
            f"Timestamp ({timestamp}s) exceeds video duration ({duration:.2f}s)."
        )

    run_ffmpeg(
        ["-ss", str(timestamp), "-i", input_path, "-frames:v", "1", "-q:v", "2", output_path]
    )

    out_file = Path(output_path)
    if not out_file.exists() or out_file.stat().st_size == 0:
        raise FFmpegError("FFmpeg produced an empty thumbnail image.")
