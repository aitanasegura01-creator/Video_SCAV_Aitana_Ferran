"""Measure the visual quality of an encoded video with VMAF."""

import json
import os
from pathlib import Path
import tempfile

from services.ffmpeg import FFmpegError, run_ffmpeg
from services.resolution import build_scale_filter, get_resolution

# The system FFmpeg has no libvmaf, so this step uses another build.
DEFAULT_VMAF_BINARY = "/content/ffmpeg-vmaf/ffmpeg"


def get_vmaf_binary() -> str:
    """Return the FFmpeg binary used for VMAF (environment variable ``FFMPEG_VMAF``)."""
    return os.environ.get("FFMPEG_VMAF") or DEFAULT_VMAF_BINARY


def is_vmaf_available() -> bool:
    """Return whether the VMAF binary exists and includes the libvmaf filter."""
    try:
        listing = run_ffmpeg(["-filters"], binary=get_vmaf_binary()).stdout
    except (FFmpegError, OSError):  # OSError: e.g. the file is not executable
        return False
    # Each line is "<flags> <name> <inputs->outputs> <description>".
    rows = (line.split() for line in listing.splitlines())
    return any(len(row) > 1 and row[1] == "libvmaf" for row in rows)


def measure_vmaf(distorted_path: str, reference_path: str) -> float:
    """Return the mean VMAF score (0-100, higher is better) of a video.

    Every frame of ``distorted_path`` is compared with ``reference_path``. The distorted
    video is scaled to the size of the reference if they are different.
    """
    # libvmaf needs two streams with the same size and pixel format, both starting at 0.
    prepare = "setpts=PTS-STARTPTS,format=yuv420p"
    scale = build_scale_filter(*get_resolution(reference_path))
    with tempfile.TemporaryDirectory() as folder:
        log_path = Path(folder) / "vmaf.json"
        # ts_sync_mode=nearest: WebM rounds the timestamps to milliseconds (33 ms instead of
        # 33.33). By default FFmpeg takes the last reference frame that is not later, which
        # would often be the previous one, and VP8 and VP9 would get an unfairly low score.
        graph = (
            f"[0:V:0]{scale}:flags=bicubic,{prepare}[dist];"
            f"[1:V:0]{prepare}[ref];"
            f"[dist][ref]libvmaf=log_fmt=json:log_path={log_path}"
            f":n_threads={os.cpu_count() or 1}:ts_sync_mode=nearest"
        )
        run_ffmpeg(
            ["-i", distorted_path, "-i", reference_path, "-lavfi", graph, "-f", "null", "-"],
            binary=get_vmaf_binary(),
        )
        log = json.loads(log_path.read_text())
    return float(log["pooled_metrics"]["vmaf"]["mean"])
