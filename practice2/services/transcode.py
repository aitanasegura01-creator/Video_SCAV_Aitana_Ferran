"""Transcode a video to one of the target codecs (VP8, VP9, H.265 or AV1)."""

import os
from pathlib import Path
import tempfile

from services.codecs import CODEC_CONFIGS, CodecConfig
from services.ffmpeg import run_ffmpeg
from services.histogram import check_is_video
from services.resolution import build_scale_filter

AUDIO_BITRATE = "128k"

# Without a requested height the size is kept, but rounded down to even numbers:
# libx265 and libsvtav1 fail with odd sizes in yuv420p.
EVEN_SIZE_FILTER = "scale=trunc(iw/2)*2:trunc(ih/2)*2"


def _build_rate_args(
    config: CodecConfig, bitrate: int | None, maxrate: int | None, bufsize: int | None
) -> list[str]:
    """Return the FFmpeg rate control options, or raise ``ValueError`` if they do not fit."""
    if (maxrate is None) != (bufsize is None):
        raise ValueError("maxrate and bufsize must be used together")
    if bitrate is None:
        if maxrate is not None:
            raise ValueError("maxrate and bufsize need a target bitrate")
        return list(config.quality_args)
    args = ["-b:v", f"{bitrate}k"]
    if maxrate is not None:
        if maxrate < bitrate:
            raise ValueError("maxrate cannot be lower than the target bitrate")
        args += ["-maxrate", f"{maxrate}k", "-bufsize", f"{bufsize}k"]
    return args


def transcode(
    input_path: str,
    output_path: str,
    codec: str,
    bitrate: int | None = None,
    height: int | None = None,
    *,
    maxrate: int | None = None,
    bufsize: int | None = None,
    two_pass: bool = False,
) -> None:
    """Encode ``input_path`` with ``codec``, a key of ``CODEC_CONFIGS``.

    ``bitrate`` is the target (average) video bitrate in kbit/s. Without it, the default
    constant quality of the codec is used. ``height`` must be even, and the width is computed
    to keep the aspect ratio. Only the first audio track is kept, as stereo.

    ``maxrate`` (kbit/s) limits the bitrate peaks, measured over a buffer of ``bufsize``
    (kbit). They go together and need ``bitrate``. How strictly the limit is followed depends
    on the encoder: one-pass VP9 ignores it.

    ``two_pass`` analyses the whole video before encoding it, to get closer to ``bitrate``.
    Only for the codecs with ``CodecConfig.two_pass`` (VP8 and VP9).

    The extension of ``output_path`` chooses the container, so it should be the one in
    ``CODEC_CONFIGS``. Raises ``ValueError`` if the codec is unknown or the options are not
    compatible, and ``FFmpegError`` if the input is not a video or the encoding fails.
    """
    if codec not in CODEC_CONFIGS:
        raise ValueError(f"unknown codec {codec!r}, use one of {list(CODEC_CONFIGS)}")
    config = CODEC_CONFIGS[codec]
    rate_args = _build_rate_args(config, bitrate, maxrate, bufsize)
    if two_pass and (bitrate is None or not config.two_pass):
        raise ValueError("two_pass needs a target bitrate and VP8 or VP9")
    check_is_video(input_path)

    video_args = [
        "-i", input_path,
        "-map", "0:V:0",   # V (not v) ignores audio cover images
        "-vf", EVEN_SIZE_FILTER if height is None else build_scale_filter(None, height),
        "-c:v", config.encoder, *config.encoder_args, *rate_args,
        "-pix_fmt", "yuv420p",  # 8-bit 4:2:0, the format that every browser can play
    ]
    container_args = ["-movflags", "+faststart"] if config.extension == ".mp4" else []
    output_args = [
        "-map", "0:a:0?",  # first audio track ('?' = fine if there is none)
        "-map_chapters", "-1",  # in MP4 the chapters would add an extra data track
        "-c:a", config.audio_encoder, "-ac", "2", "-b:a", AUDIO_BITRATE,
        *container_args,
        output_path,
    ]
    if not two_pass:
        run_ffmpeg([*video_args, *output_args])
        return

    # The first pass only writes statistics, which the second one uses to share out the bits.
    # See https://trac.ffmpeg.org/wiki/Encode/VP9#twopass
    with tempfile.TemporaryDirectory() as folder:
        log_args = ["-passlogfile", str(Path(folder) / "stats")]
        run_ffmpeg([*video_args, "-pass", "1", *log_args, "-f", "null", os.devnull])
        run_ffmpeg([*video_args, "-pass", "2", *log_args, *output_args])
