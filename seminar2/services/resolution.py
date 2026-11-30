"""Exercise: change the resolution of a video with FFmpeg's scale filter."""

from services.ffmpeg import probe_json, run_ffmpeg


def change_resolution(input_path: str, output_path: str, width: int, height: int) -> None:
    """Rescale the video stream of ``input_path`` to ``width`` x ``height``.

    The video is re-encoded with H.264 (libx264, yuv420p) because scaling
    needs decoded frames; the audio is copied untouched (no quality loss).
    ``-movflags +faststart`` puts the MP4 index at the start of the file so
    it can be played while downloading.
    """
    run_ffmpeg([
        "-i", input_path,
        "-vf", f"scale={width}:{height}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",  # yuv420p needs even dimensions (validated in API)
        "-c:a", "copy",
        "-movflags", "+faststart",
        output_path,
    ])


def get_resolution(path: str) -> tuple[int, int]:
    """Return (width, height) of the first video stream of a file."""
    info = probe_json(path, ["-select_streams", "v:0"])
    stream = info["streams"][0]
    return int(stream["width"]), int(stream["height"])
