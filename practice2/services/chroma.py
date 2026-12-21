"""Exercise: change the chroma subsampling of a video and compare file sizes."""

from pathlib import Path
from typing import Any

from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg

# Chroma subsampling format -> FFmpeg pixel format (planar YUV, 8 bits).
PIXEL_FORMATS: dict[str, str] = {
    "4:4:4": "yuv444p",  # full chroma resolution
    "4:2:2": "yuv422p",  # half the horizontal chroma resolution
    "4:2:0": "yuv420p",  # half the horizontal and half the vertical one
}

BYTES_PER_MB = 1_000_000


def change_chroma(input_path: str, output_path: str, subsampling: str) -> None:
    """Re-encode the video with the given subsampling ("4:4:4", "4:2:2", "4:2:0").

    libx264 picks the H.264 profile that supports the pixel format. The encoder
    settings are the same for every format, so output sizes are comparable.
    ALL audio tracks are copied untouched.
    """
    if subsampling not in PIXEL_FORMATS:
        raise ValueError(f"unsupported chroma subsampling: {subsampling}")
    run_ffmpeg([
        "-i", input_path,
        "-map", "0:v:0",  # first video stream
        "-map", "0:a?",   # every audio stream ('?' = fine if there is none)
        "-c:v", "libx264",
        "-pix_fmt", PIXEL_FORMATS[subsampling],
        "-c:a", "copy",
        "-movflags", "+faststart",
        output_path,
    ])


def get_pixel_format(path: str) -> str:
    """Return the pixel format (e.g. ``yuv420p``) of the first video stream."""
    streams = probe_json(path, ["-select_streams", "v:0"])["streams"]
    if not streams:  # e.g. an audio-only file
        raise FFmpegError("the file has no video stream")
    return streams[0].get("pix_fmt", "unknown")


def _describe_file(path: str) -> dict[str, Any]:
    """Return the pixel format and the size (bytes and MB) of a video file."""
    size = Path(path).stat().st_size
    return {
        "pix_fmt": get_pixel_format(path),
        "size_bytes": size,
        "size_mb": round(size / BYTES_PER_MB, 3),
    }


def compare_chroma_sizes(input_path: str, workdir: str) -> dict[str, Any]:
    """Generate the three versions inside ``workdir`` and compare their sizes.

    ``difference_percent`` is relative to the original file: positive means
    bigger than the original, negative means smaller.
    """
    original = _describe_file(input_path)
    versions: dict[str, dict[str, Any]] = {}
    for subsampling, pix_fmt in PIXEL_FORMATS.items():
        output_path = str(Path(workdir) / f"output_{pix_fmt}.mp4")
        change_chroma(input_path, output_path, subsampling)
        version = _describe_file(output_path)
        change = (version["size_bytes"] / original["size_bytes"] - 1) * 100
        version["difference_percent"] = round(change, 2)
        versions[subsampling] = version
    return {"original": original, "versions": versions}
