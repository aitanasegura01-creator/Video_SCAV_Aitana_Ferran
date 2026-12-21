"""Codecs of Practice 2 and the FFmpeg configuration used for each one."""

from dataclasses import dataclass
from typing import Any

from services.ffmpeg import run_ffmpeg


@dataclass(frozen=True)
class CodecConfig:
    """FFmpeg options and output container of one target codec."""

    encoder: str
    # Always used: speed preset and options that the codec needs.
    encoder_args: tuple[str, ...]
    # Only used when no bitrate is requested: constant quality instead of a target size.
    # The CRF scale is different in each encoder, so the numbers cannot be compared.
    quality_args: tuple[str, ...]
    audio_encoder: str
    extension: str
    media_type: str
    # Whether FFmpeg's "-pass" option works with this encoder. libx265 needs its own options
    # and libsvtav1 does not support it in FFmpeg 6.1.
    two_pass: bool = False
    # Options that disable the keyframes chosen by the encoder, so that only the requested ones
    # are written. ``None`` if a fixed GOP is not configured for this codec.
    fixed_gop_args: tuple[str, ...] | None = None


# Codec name used by the API -> its configuration.
# The presets are fast ones because the Colab CPUs are slow.
CODEC_CONFIGS: dict[str, CodecConfig] = {
    "vp8": CodecConfig(
        encoder="libvpx",
        encoder_args=("-deadline", "good", "-cpu-used", "4"),
        # In VP8 the CRF needs a maximum bitrate: without -b:v FFmpeg limits it to 256 kbit/s.
        # See https://trac.ffmpeg.org/wiki/Encode/VP8
        quality_args=("-crf", "10", "-b:v", "8M"),
        audio_encoder="libopus",
        extension=".webm",
        media_type="video/webm",
        two_pass=True,
    ),
    "vp9": CodecConfig(
        encoder="libvpx-vp9",
        # row-mt: use more threads inside each frame.
        encoder_args=("-deadline", "good", "-cpu-used", "4", "-row-mt", "1"),
        # "-b:v 0" means constant quality, without a bitrate limit.
        # See https://trac.ffmpeg.org/wiki/Encode/VP9
        quality_args=("-crf", "31", "-b:v", "0"),
        audio_encoder="libopus",
        extension=".webm",
        media_type="video/webm",
        two_pass=True,
    ),
    "h265": CodecConfig(
        encoder="libx265",
        # FFmpeg writes the tag "hev1" by default, which Safari does not play.
        encoder_args=("-preset", "fast", "-tag:v", "hvc1"),
        quality_args=("-crf", "28"),
        audio_encoder="aac",
        extension=".mp4",
        media_type="video/mp4",
    ),
    "av1": CodecConfig(
        # SVT-AV1 is much faster than the reference encoder (libaom-av1).
        encoder="libsvtav1",
        encoder_args=("-preset", "10"),
        quality_args=("-crf", "35"),
        audio_encoder="aac",
        extension=".mp4",
        media_type="video/mp4",
    ),
    # Not a target codec of the converter: it is only used by the encoding ladder.
    "h264": CodecConfig(
        encoder="libx264",
        encoder_args=("-preset", "veryfast"),
        quality_args=("-crf", "23"),
        audio_encoder="aac",
        extension=".mp4",
        media_type="video/mp4",
        # No keyframes at scene cuts, and a maximum GOP (-g) too long to be ever reached: by
        # default x264 adds a keyframe every 250 frames, less than 4 s in a 100 fps video.
        fixed_gop_args=("-sc_threshold", "0", "-g", "1000000"),
    ),
}

# The codecs that the converter offers and that exercise 3 compares.
TARGET_CODECS = ("vp8", "vp9", "h265", "av1")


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
    encoders = {codec: CODEC_CONFIGS[codec].encoder for codec in TARGET_CODECS}
    return [
        {"codec": codec, "encoder": encoder, "available": encoder in available}
        for codec, encoder in encoders.items()
    ]
