"""Exercise: visualize macroblocks and motion vectors with FFmpeg."""

from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg

# Codecs with 16x16 macroblocks whose FFmpeg decoder exports motion vectors.
# With others (H.265, VP9...) codecview draws nothing and gives no error.
SUPPORTED_CODECS = ("h264", "mpeg4", "mpeg2video")

# Macroblock grid. It is a fixed 16x16 grid, not the real partitions: the filter
# that reads the blocks (codecview=block=true) crashes in our FFmpeg 6.1.1.
GRID_FILTER = "drawgrid=width=16:height=16:thickness=1:color=white@0.25"

# Arrows: forward vectors of P-frames (pf) and B-frames (bf), and backward
# vectors of B-frames (bb).
VECTORS_FILTER = "codecview=mv=pf+bf+bb"


def check_codec(path: str) -> None:
    """Raise ``FFmpegError`` if the first video track has no usable vectors."""
    streams = probe_json(path, ["-select_streams", "v:0"])["streams"]
    if not streams:
        raise FFmpegError("the file has no video track")
    codec = streams[0].get("codec_name")
    if codec not in SUPPORTED_CODECS:
        raise FFmpegError(
            f"cannot read motion vectors from codec {codec!r} "
            f"(supported: {', '.join(SUPPORTED_CODECS)})"
        )


def draw_motion_vectors(input_path: str, output_path: str) -> None:
    """Write an H.264 MP4 with the macroblock grid and motion vectors drawn.

    The vectors are the ones stored in the input video. I-frames have none, so
    they only show the grid. Audio tracks are copied.
    """
    check_codec(input_path)
    run_ffmpeg([
        "-flags2", "+export_mvs",  # decoder option: must go before -i
        "-i", input_path,
        "-map", "0:v:0", "-map", "0:a?",
        "-vf", f"{GRID_FILTER},{VECTORS_FILTER}",
        # crf 18: high quality, so the thin lines survive the compression
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart",
        output_path,
    ])
