"""Exercise: read the GOP structure (I/P/B frames and their sizes) with ffprobe."""

from typing import Any

from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg
from services.probe import check_is_video


def _read_frames(path: str) -> list[dict[str, Any]]:
    """Return the type and size (bytes) of every video frame, in display order."""
    info = probe_json(path, [
        "-select_streams", "V:0",  # V (not v) ignores audio cover images
        "-show_frames", "-show_entries", "frame=pict_type,pkt_size",
    ])
    return [
        {"type": frame["pict_type"], "size_bytes": int(frame["pkt_size"])}
        for frame in info.get("frames", [])
        if "pict_type" in frame and "pkt_size" in frame
    ]


def _get_average(values: list[int]) -> float | None:
    """Return the average rounded to one decimal, or ``None`` if the list is empty."""
    return round(sum(values) / len(values), 1) if values else None


def get_gop(path: str) -> dict[str, Any]:
    """Return the type and size (bytes) of every video frame, with statistics.

    Frames are in display order, not in the order they are stored in the file.
    ``total_size_bytes`` is the sum of the video frames: no audio, no container.
    """
    check_is_video(path)
    frames = _read_frames(path)
    if not frames:
        raise FFmpegError("no video frame could be read")

    # I, P and B are always present; other codecs may add rare types (e.g. S)
    sizes: dict[str, list[int]] = {"I": [], "P": [], "B": []}
    for frame in frames:
        sizes.setdefault(frame["type"], []).append(frame["size_bytes"])
    return {
        "frame_count": len(frames),
        "counts": {kind: len(values) for kind, values in sizes.items()},
        "average_size_bytes": {kind: _get_average(values) for kind, values in sizes.items()},
        "total_size_bytes": sum(frame["size_bytes"] for frame in frames),
        "sequence": "".join(frame["type"] for frame in frames),
        "frames": frames,
    }


def encode_gop(input_path: str, output_path: str, gop_size: int, b_frames: int) -> None:
    """Encode the video track in H.264 with the given ``-g`` and ``-bf``, without audio.

    Both are maximums: x264 also inserts I-frames at scene cuts and decides how
    many consecutive B-frames to use. The quality is constant (CRF 23).
    """
    run_ffmpeg([
        "-i", input_path, "-map", "0:V:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
        "-g", str(gop_size), "-bf", str(b_frames),
        output_path,
    ])
