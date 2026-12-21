"""Transcode a video to one of the target codecs (VP8, VP9, H.265 or AV1)."""

from services.codecs import CODEC_CONFIGS
from services.ffmpeg import run_ffmpeg
from services.histogram import check_is_video
from services.resolution import build_scale_filter

AUDIO_BITRATE = "128k"

# Without a requested height the size is kept, but rounded down to even numbers:
# libx265 and libsvtav1 fail with odd sizes in yuv420p.
EVEN_SIZE_FILTER = "scale=trunc(iw/2)*2:trunc(ih/2)*2"


def transcode(
    input_path: str,
    output_path: str,
    codec: str,
    bitrate: int | None = None,
    height: int | None = None,
) -> None:
    """Encode ``input_path`` with ``codec``, a key of ``CODEC_CONFIGS``.

    ``bitrate`` is the target (average) video bitrate in kbit/s. Without it, the default
    constant quality of the codec is used. ``height`` must be even, and the width is computed
    to keep the aspect ratio. Only the first audio track is kept, as stereo.

    The extension of ``output_path`` chooses the container, so it should be the one in
    ``CODEC_CONFIGS``. Raises ``ValueError`` if the codec is unknown and ``FFmpegError`` if
    the input is not a video or the encoding fails.
    """
    if codec not in CODEC_CONFIGS:
        raise ValueError(f"unknown codec {codec!r}, use one of {list(CODEC_CONFIGS)}")
    config = CODEC_CONFIGS[codec]
    check_is_video(input_path)

    rate_args = config.quality_args if bitrate is None else ("-b:v", f"{bitrate}k")
    container_args = ["-movflags", "+faststart"] if config.extension == ".mp4" else []
    run_ffmpeg([
        "-i", input_path,
        "-map", "0:V:0",   # V (not v) ignores audio cover images
        "-map", "0:a:0?",  # first audio track ('?' = fine if there is none)
        "-map_chapters", "-1",  # in MP4 the chapters would add an extra data track
        "-vf", EVEN_SIZE_FILTER if height is None else build_scale_filter(None, height),
        "-c:v", config.encoder, *config.encoder_args, *rate_args,
        "-pix_fmt", "yuv420p",  # 8-bit 4:2:0, the format that every browser can play
        "-c:a", config.audio_encoder, "-ac", "2", "-b:a", AUDIO_BITRATE,
        *container_args,
        output_path,
    ])
