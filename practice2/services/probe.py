"""Questions about a media file that several services need to ask, answered with ffprobe."""

from typing import Any

from services.ffmpeg import FFmpegError, probe_json


def is_image_format(format_name: str) -> bool:
    """Return whether an ffprobe format name is a still image (``png_pipe``, ``image2``...)."""
    return format_name == "image2" or format_name.endswith("_pipe")


def check_is_video(path: str) -> None:
    """Raise ``FFmpegError`` if the file is an image, a text or has no video track.

    FFmpeg can open images and .txt files as if they were videos.
    """
    info = probe_json(path)
    format_name = info["format"]["format_name"]
    if format_name == "tty" or is_image_format(format_name):  # tty: text files
        raise FFmpegError(f"the file is not a video (format {format_name!r})")
    has_video = any(
        stream.get("codec_type") == "video"
        and not stream.get("disposition", {}).get("attached_pic")  # cover image
        for stream in info["streams"]
    )
    if not has_video:
        raise FFmpegError("the file has no video track")


def get_video_stream(
    path: str, selector: str = "v:0", error: str = "the file has no video stream"
) -> dict[str, Any]:
    """Return ffprobe's description of one video stream, or raise ``FFmpegError(error)``.

    The selector ``V:0`` (uppercase) ignores audio cover images, and ``v:0`` does not.
    """
    streams = probe_json(path, ["-select_streams", selector])["streams"]
    if not streams:  # e.g. an audio-only file
        raise FFmpegError(error)
    return streams[0]


def get_duration(path: str) -> float | None:
    """Return the duration of a file in seconds, or ``None`` if the file does not have it."""
    duration = probe_json(path)["format"].get("duration")
    return float(duration) if duration else None
