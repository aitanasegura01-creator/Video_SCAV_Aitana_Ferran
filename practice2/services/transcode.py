"""Transcode a video to one of the configured codecs (VP8, VP9, H.265, AV1 or H.264)."""

import os
from pathlib import Path
import tempfile

from services.codecs import CODEC_CONFIGS, CodecConfig
from services.ffmpeg import ProgressCallback, run_ffmpeg, run_ffmpeg_with_progress
from services.probe import check_is_video, get_duration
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


def _build_gop_args(config: CodecConfig, keyframe_interval: float | None) -> list[str]:
    """Return the FFmpeg options for a fixed GOP, or raise ``ValueError`` if not possible."""
    if keyframe_interval is None:
        return []
    if config.fixed_gop_args is None:
        raise ValueError(f"keyframe_interval is not configured for {config.encoder}")
    if keyframe_interval <= 0:
        raise ValueError("keyframe_interval must be positive")
    # Placed by time and not by number of frames (-g), so it works with any frame rate.
    # Expression from https://ffmpeg.org/ffmpeg.html (option -force_key_frames)
    return [
        *config.fixed_gop_args,
        "-force_key_frames", f"expr:gte(t,n_forced*{keyframe_interval})",
    ]


def _build_output_args(config: CodecConfig, output_path: str) -> list[str]:
    """Return the FFmpeg options of the audio, the container and the output file."""
    container_args = ["-movflags", "+faststart"] if config.extension == ".mp4" else []
    return [
        "-map", "0:a:0?",  # first audio track ('?' = fine if there is none)
        "-map_chapters", "-1",  # in MP4 the chapters would add an extra data track
        "-c:a", config.audio_encoder, "-ac", "2", "-b:a", AUDIO_BITRATE,
        *container_args,
        output_path,
    ]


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
    keyframe_interval: float | None = None,
    on_progress: ProgressCallback | None = None,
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

    ``keyframe_interval`` (seconds) writes a keyframe at every multiple of that time and
    nowhere else, as segmented streaming needs. Without it the encoder decides. Only for the
    codecs with ``CodecConfig.fixed_gop_args`` (H.264).

    ``on_progress`` is called during the encoding with the part already done, from 0 to 1.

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
    gop_args = _build_gop_args(config, keyframe_interval)
    check_is_video(input_path)

    video_args = [
        "-i", input_path,
        "-map", "0:V:0",   # V (not v) ignores audio cover images
        "-vf", EVEN_SIZE_FILTER if height is None else build_scale_filter(None, height),
        "-c:v", config.encoder, *config.encoder_args, *rate_args, *gop_args,
        "-pix_fmt", "yuv420p",  # 8-bit 4:2:0, the format that every browser can play
    ]
    output_args = _build_output_args(config, output_path)
    # Only needed to compute the progress
    duration = get_duration(input_path) if on_progress else None

    def encode(args: list[str], start: float = 0.0, share: float = 1.0) -> None:
        """Run one FFmpeg command, which is ``share`` of the total work, after ``start``."""
        if on_progress is None:
            run_ffmpeg(args)
        else:
            run_ffmpeg_with_progress(
                args, duration, lambda fraction: on_progress(start + share * fraction)
            )

    if not two_pass:
        encode([*video_args, *output_args])
        return

    # The first pass only writes statistics, which the second one uses to share out the bits.
    # See https://trac.ffmpeg.org/wiki/Encode/VP9#twopass
    with tempfile.TemporaryDirectory() as folder:
        log_args = ["-passlogfile", str(Path(folder) / "stats")]
        encode([*video_args, "-pass", "1", *log_args, "-f", "null", os.devnull], 0, 0.5)
        encode([*video_args, "-pass", "2", *log_args, *output_args], 0.5, 0.5)
