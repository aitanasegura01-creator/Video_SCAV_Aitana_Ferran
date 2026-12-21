"""Compare the target codecs at the same bitrate: speed, size, real bitrate and quality."""

from pathlib import Path
import tempfile
import time
from typing import Any

from services.codecs import CODEC_CONFIGS, TARGET_CODECS
from services.ffmpeg import probe_json
from services.transcode import transcode
from services.video_info import get_video_info
from services.vmaf import measure_vmaf

# With one pass, VP9 used about 65 % more bitrate than the target, also with maxrate and
# bufsize, which libvpx-vp9 ignores in that mode. Two passes keep it close to the target, and
# the limit controls the peaks. The other codecs are already close with one pass.
TWO_PASS_CODECS = {"vp9"}
MAXRATE_FACTOR = 1.5  # maxrate = 1.5 x target
BUFSIZE_FACTOR = 2  # buffer = 2 seconds at the target bitrate


def get_rate_options(codec: str, bitrate: int) -> dict[str, Any]:
    """Return the extra rate control arguments of ``transcode()`` for a codec."""
    if codec not in TWO_PASS_CODECS:
        return {}
    return {
        "maxrate": round(bitrate * MAXRATE_FACTOR),
        "bufsize": round(bitrate * BUFSIZE_FACTOR),
        "two_pass": True,
    }


def get_video_bitrate(path: str, duration: float) -> float:
    """Return the real bitrate of the video track in kbit/s, without audio or container.

    It adds up the size of the packets because WebM files do not store a bitrate per track.
    """
    packets = probe_json(
        path, ["-select_streams", "V:0", "-show_entries", "packet=size"]
    )["packets"]
    return sum(int(packet["size"]) for packet in packets) * 8 / duration / 1000


def benchmark_codec(input_path: str, codec: str, bitrate: int) -> dict[str, Any]:
    """Encode ``input_path`` with ``codec`` at ``bitrate`` kbit/s and measure the result.

    The encoded file is temporary and is deleted at the end. The encoding time is the whole
    ``transcode()`` call, so it includes decoding the input, encoding
    the audio and the two passes of VP9.
    """
    config = CODEC_CONFIGS[codec]
    rate_options = get_rate_options(codec, bitrate)
    # Every codec is divided by the same duration: the one of the original video.
    duration = get_video_info(input_path)["duration"]
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / f"{codec}{config.extension}"
        start = time.perf_counter()
        transcode(input_path, str(output), codec, bitrate=bitrate, **rate_options)
        encoding_time = time.perf_counter() - start

        size = output.stat().st_size
        return {
            "codec": codec,
            "encoder": config.encoder,
            "encoder_args": " ".join(config.encoder_args),
            "target_bitrate_kbps": bitrate,
            "passes": 2 if rate_options.get("two_pass") else 1,
            "maxrate_kbps": rate_options.get("maxrate"),
            "bufsize_kbit": rate_options.get("bufsize"),
            "encoding_time_s": round(encoding_time, 2),
            "size_bytes": size,
            "size_mb": round(size / 1_000_000, 3),
            "video_bitrate_kbps": round(get_video_bitrate(str(output), duration), 1),
            # Whole file: video + audio + container.
            "overall_bitrate_kbps": round(size * 8 / duration / 1000, 1),
            "vmaf": round(measure_vmaf(str(output), input_path), 2),
        }


def run_benchmark(input_path: str, bitrate: int) -> list[dict[str, Any]]:
    """Benchmark all the target codecs, one at a time so they do not share the CPU."""
    return [benchmark_codec(input_path, codec, bitrate) for codec in TARGET_CODECS]
