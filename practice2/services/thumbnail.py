"""Exercise: extract a single frame of a video as a JPEG image with FFmpeg."""

from pathlib import Path

from services.ffmpeg import FFmpegError, run_ffmpeg
from services.histogram import check_is_video
from services.video_info import get_video_info


class TimestampError(ValueError):
    """Raised when the requested timestamp is outside the video."""


def extract_thumbnail(input_path: str, output_path: str, timestamp: float) -> None:
    """Write the frame at ``timestamp`` (seconds) as a JPEG with the video's size.

    If no frame starts exactly there, the next one is used, or the last one at
    the end of the video. Raises ``TimestampError`` if it is out of range.
    """
    if timestamp < 0:
        raise TimestampError("timestamp must not be negative")
    check_is_video(input_path)
    info = get_video_info(input_path)
    duration, fps = info["duration"], info["fps"]
    seek = timestamp
    if duration is not None:  # some raw formats do not give it
        if timestamp > duration:
            raise TimestampError(
                f"timestamp ({timestamp:g} s) exceeds the video duration ({duration:g} s)"
            )
        if fps:
            # No frame starts after the last one, so FFmpeg would write nothing.
            # 1.5 frames before the end is just before the start of the last frame.
            seek = max(0.0, min(timestamp, duration - 1.5 / fps))

    run_ffmpeg([
        "-ss", f"{seek:.6f}", "-i", input_path,  # -ss before -i: fast seek
        "-map", "0:V:0",  # V (not v) ignores audio cover images
        "-frames:v", "1", "-c:v", "mjpeg", "-q:v", "2",  # 2 = high JPEG quality
        "-f", "image2", "-update", "1",  # one image, not a numbered sequence
        output_path,
    ])
    # FFmpeg returns 0 even if it did not find any frame
    if not Path(output_path).is_file():
        raise FFmpegError(f"no video frame could be read at {timestamp:g} s")
