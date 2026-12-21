"""Exercise 4: adaptive bitrate (ABR) encoding ladder in H.264."""

import os
from pathlib import Path
from typing import Any

from services.codecs import CODEC_CONFIGS
from services.ffmpeg import ProgressCallback, StepCallback, probe_json
from services.histogram import check_is_video
from services.resolution import get_resolution
from services.transcode import transcode

# The ladder, from best to worst quality (bitrate in kbit/s). Edit it here to add or change rungs.
ENCODING_LADDER: list[dict[str, Any]] = [
    {"name": "1080p", "height": 1080, "bitrate": 4500},
    {"name": "720p", "height": 720, "bitrate": 2500},
    {"name": "480p", "height": 480, "bitrate": 1000},
    {"name": "360p", "height": 360, "bitrate": 600},
]

LADDER_CODEC = "h264"  # the codec that every HLS player supports

# VBV limits: small peaks over the target, measured over a buffer of 2 seconds, so a player
# that chose a rung for its bandwidth does not run out of data.
MAXRATE_FACTOR = 1.07
BUFSIZE_FACTOR = 2

# Seconds between keyframes. A player can only change of rung at a keyframe, so all the
# renditions need them at the same times.
KEYFRAME_INTERVAL = 4


def get_display_height(path: str) -> int:
    """Return the height of the video as it is shown, which is the one FFmpeg scales.

    Phones store vertical videos as horizontal ones plus a rotation. FFmpeg applies the
    rotation before the filters, so with 90 or 270 degrees the height is the stored width.
    """
    # V (not v) ignores audio cover images, the same as transcode()
    stream = probe_json(path, ["-select_streams", "V:0"])["streams"][0]
    rotation = next(
        (data["rotation"] for data in stream.get("side_data_list", []) if "rotation" in data), 0
    )
    is_sideways = round(float(rotation)) % 180 == 90
    return int(stream["width"] if is_sideways else stream["height"])


def select_rungs(input_height: int) -> list[dict[str, Any]]:
    """Return the rungs of the ladder that do not upscale a video of ``input_height``.

    If the video is smaller than all of them, the result is a single rung with ``height``
    ``None`` (keep the source size) and the bitrate of the lowest rung.
    """
    rungs = [rung for rung in ENCODING_LADDER if rung["height"] <= input_height]
    if rungs:
        return rungs
    lowest = min(ENCODING_LADDER, key=lambda rung: rung["height"])
    # transcode() rounds odd sizes down, so the name has to do the same
    name = f"{input_height // 2 * 2}p"
    return [{"name": name, "height": None, "bitrate": lowest["bitrate"]}]


def _scale_progress(
    on_progress: StepCallback | None, step: str, start: float, share: float
) -> ProgressCallback | None:
    """Return the callback of one rendition, which is ``share`` of the ladder after ``start``."""
    if on_progress is None:
        return None
    return lambda fraction: on_progress(start + share * fraction, step)


def build_ladder(
    input_path: str, output_dir: str, on_progress: StepCallback | None = None
) -> list[dict[str, Any]]:
    """Encode the renditions of ``input_path`` in ``output_dir`` and describe each one.

    The files are called ``<name>.mp4``. The result has the name, real width and height,
    target bitrate and limit (kbit/s), size in bytes and path of each rendition, from best to
    worst quality. Raises ``FFmpegError`` if the input is not a video or an encoding fails.

    ``on_progress`` is called with the part of the whole ladder already done, from 0 to 1, and
    the current step, e.g. ``Encoding 720p (2/4)``.
    """
    check_is_video(input_path)
    renditions = []
    rungs = select_rungs(get_display_height(input_path))
    # The big renditions are slower, so they get a bigger part of the progress. The height was
    # closer to the times we measured than the number of pixels, because decoding the input takes
    # the same time in all of them.
    weights = [rung["height"] or 1 for rung in rungs]
    for index, rung in enumerate(rungs):
        start, share = sum(weights[:index]) / sum(weights), weights[index] / sum(weights)
        step = f"Encoding {rung['name']} ({index + 1}/{len(rungs)})"
        if on_progress:
            on_progress(start, step)
        output_path = str(
            Path(output_dir) / f"{rung['name']}{CODEC_CONFIGS[LADDER_CODEC].extension}"
        )
        bitrate = rung["bitrate"]
        maxrate = round(bitrate * MAXRATE_FACTOR)
        transcode(
            input_path, output_path, LADDER_CODEC, bitrate=bitrate, height=rung["height"],
            maxrate=maxrate, bufsize=bitrate * BUFSIZE_FACTOR,
            keyframe_interval=KEYFRAME_INTERVAL,
            on_progress=_scale_progress(on_progress, step, start, share),
        )
        width, height = get_resolution(output_path)
        renditions.append({
            "name": rung["name"],
            "width": width,
            "height": height,
            "target_bitrate_kbps": bitrate,
            "maxrate_kbps": maxrate,
            "size_bytes": os.path.getsize(output_path),
            "path": output_path,
        })
    return renditions
