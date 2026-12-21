"""Exercise: extract the relevant technical metadata of a video with ffprobe."""

from typing import Any

from services.ffmpeg import FFmpegError, probe_json

# ffprobe gives the level as an integer: H.264 stores level x 10 (40 = 4.0)
# and HEVC stores level x 30 (120 = 4.0).
LEVEL_SCALE: dict[str, int] = {"h264": 10, "hevc": 30}


def _to_number(value: Any, cast: type = float) -> Any:
    """Convert an ffprobe string to a number, or ``None`` if it is missing."""
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def _parse_fps(rate: str | None) -> float | None:
    """Convert an ffprobe fraction (``30000/1001``) to fps (``29.97``)."""
    num, _, den = (rate or "").partition("/")
    numerator, denominator = _to_number(num), _to_number(den or 1)
    if not numerator or not denominator:  # ffprobe uses "0/0" for unknown
        return None
    return round(numerator / denominator, 3)


def _parse_level(codec: str | None, level: int | None) -> str | None:
    """Return the codec level in its usual notation (e.g. ``4.0``)."""
    if level is None or level < 0:  # ffprobe uses negative values for unknown
        return None
    scale = LEVEL_SCALE.get(codec or "")
    return f"{level / scale:.1f}" if scale else str(level)


def get_video_info(path: str) -> dict[str, Any]:
    """Return the main metadata of the first video stream of a file.

    A field is ``None`` when the file does not provide it (e.g. MKV files often
    have no bitrate per stream). ``bitrate`` is only the video stream, while
    ``overall_bitrate`` is the whole file (video + audio + container).
    Bitrates are in bits per second and the duration in seconds.
    """
    # "V" (uppercase) = video streams that are not cover art or thumbnails.
    info = probe_json(path, ["-select_streams", "V:0"])
    container, streams = info["format"], info["streams"]
    if not streams:  # e.g. an audio-only file
        raise FFmpegError("the file has no video stream")
    # ffprobe also opens still images, with the demuxers "png_pipe", "image2"...
    container_name = container["format_name"]
    if container_name == "image2" or container_name.endswith("_pipe"):
        raise FFmpegError("the file is an image, not a video")

    stream = streams[0]
    codec = stream.get("codec_name")
    # Some containers only give the duration of the whole file.
    duration = _to_number(stream.get("duration", container.get("duration")))
    return {
        "codec": codec,
        "profile": stream.get("profile"),
        "level": _parse_level(codec, stream.get("level")),
        "bitrate": _to_number(stream.get("bit_rate"), int),
        "overall_bitrate": _to_number(container.get("bit_rate"), int),
        "fps": _parse_fps(stream.get("avg_frame_rate")),
        "pix_fmt": stream.get("pix_fmt"),
        "resolution": {"width": stream.get("width"), "height": stream.get("height")},
        "duration": duration,
    }
