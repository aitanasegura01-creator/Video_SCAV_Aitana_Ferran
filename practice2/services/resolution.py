"""Exercise: change the resolution of a video with FFmpeg's scale filter."""

from services.ffmpeg import probe_json, run_ffmpeg


def build_scale_filter(width: int | None, height: int | None) -> str:
    """Return the ``scale`` filter for the requested size.

    If one dimension is missing, FFmpeg computes it from the input aspect
    ratio: ``-2`` means "keep the aspect ratio and round to an even number"
    (needed by yuv420p). See https://trac.ffmpeg.org/wiki/Scaling
    """
    if width is None and height is None:
        raise ValueError("at least one of width or height is required")
    w = width if width is not None else -2
    h = height if height is not None else -2
    return f"scale={w}:{h}"


def change_resolution(
    input_path: str, output_path: str, width: int | None, height: int | None
) -> None:
    """Rescale the video stream of ``input_path`` to ``width`` x ``height``.

    One of the two dimensions may be ``None`` to keep the aspect ratio.
    The video is re-encoded with H.264 (libx264, yuv420p) because scaling
    needs decoded frames. ALL audio tracks are copied untouched: by default
    FFmpeg only keeps one audio stream, so we map them explicitly.
    ``-movflags +faststart`` puts the MP4 index at the start of the file.
    """
    run_ffmpeg([
        "-i", input_path,
        "-map", "0:v:0",  # first video stream
        "-map", "0:a?",   # every audio stream ('?' = fine if there is none)
        "-vf", build_scale_filter(width, height),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",  # yuv420p needs even dimensions
        "-c:a", "copy",
        "-movflags", "+faststart",
        output_path,
    ])


def get_resolution(path: str) -> tuple[int, int]:
    """Return (width, height) of the first video stream of a file."""
    info = probe_json(path, ["-select_streams", "v:0"])
    stream = info["streams"][0]
    return int(stream["width"]), int(stream["height"])
