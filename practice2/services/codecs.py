"""Target codecs of Practice 2 and the FFmpeg encoder used for each one."""

from typing import Any

from services.ffmpeg import run_ffmpeg

# Codec name used by the API -> FFmpeg encoder.
# AV1 uses SVT-AV1 because it is much faster than the reference encoder (libaom-av1).
CODEC_ENCODERS: dict[str, str] = {
    "vp8": "libvpx",
    "vp9": "libvpx-vp9",
    "h265": "libx265",
    "av1": "libsvtav1",
}


def get_available_encoders() -> set[str]:
    """Return the names of all the encoders compiled in this FFmpeg build."""
    # FFmpeg has no JSON output for this list. Each line is "<flags> <name> <description>",
    # so the name is the second column. The names are compared whole: searching the text for
    # "libvpx" would also match "libvpx-vp9".
    rows = (line.split() for line in run_ffmpeg(["-encoders"]).stdout.splitlines())
    return {row[1] for row in rows if len(row) > 1}


def get_codecs() -> list[dict[str, Any]]:
    """Return each target codec with its encoder and whether FFmpeg includes it.

    ``available`` means that the encoder is compiled in the FFmpeg build.
    """
    available = get_available_encoders()
    return [
        {"codec": codec, "encoder": encoder, "available": encoder in available}
        for codec, encoder in CODEC_ENCODERS.items()
    ]
