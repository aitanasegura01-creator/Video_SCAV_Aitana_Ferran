"""Exercise 3: compare VP8, VP9, H.265 and AV1 at the same target bitrate.

Run it from ``practice2/`` (it needs an FFmpeg build with libvmaf, see ``FFMPEG_VMAF``):

    python scripts/ex3_codec_wars.py

It writes ``ex3_codec_wars.json``, ``.md`` and ``.png`` in ``evidence/``.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

import matplotlib

matplotlib.use("Agg")  # no screen needed: only save the image
import matplotlib.pyplot as plt  # noqa: E402

# Add practice2/ to the path so the script works from any folder
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from services.benchmark import run_benchmark  # noqa: E402
from services.ffmpeg import run_ffmpeg  # noqa: E402
from services.video_info import get_video_info  # noqa: E402
from services.vmaf import get_vmaf_binary, is_vmaf_available  # noqa: E402

DEFAULT_VIDEO = "/content/drive/MyDrive/S2_videos/bbb_20s.mp4"
BITRATE = 1000  # kbit/s, the same target for every codec
OUTPUT_NAME = "ex3_codec_wars"

LABELS = {"vp8": "VP8", "vp9": "VP9", "h265": "H.265", "av1": "AV1"}

# One panel per metric: result key, title and format of the value on each bar.
PANELS = [
    ("vmaf", "Quality (VMAF, higher is better)", "{:.1f}"),
    ("size_mb", "File size (MB, lower is better)", "{:.2f}"),
    ("encoding_time_s", "Encoding time (s, lower is better)", "{:.1f}"),
]
BAR_COLOR = "#257de0"
TEXT_COLOR = "#191919"
MUTED_COLOR = "#666666"


def get_ffmpeg_version(binary: str = "ffmpeg") -> str:
    """Return the version of an FFmpeg build (third word of ``ffmpeg -version``)."""
    return run_ffmpeg(["-version"], binary=binary).stdout.split()[2]


def build_report(video: Path, results: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the results together with the conditions of the experiment."""
    info = get_video_info(str(video))
    return {
        "video": video.name,
        "resolution": info["resolution"],
        "fps": info["fps"],
        "duration_s": info["duration"],
        "source_codec": info["codec"],
        "target_bitrate_kbps": BITRATE,
        "cpu_count": os.cpu_count(),
        "ffmpeg_version": get_ffmpeg_version(),
        "ffmpeg_vmaf_version": get_ffmpeg_version(get_vmaf_binary()),
        "results": results,
    }


def describe_rate_control(row: dict[str, Any]) -> str:
    """Return the number of passes and the bitrate limit used for one codec."""
    text = "1 pass" if row["passes"] == 1 else f"{row['passes']} passes"
    if row["maxrate_kbps"] is not None:
        text += f", maxrate {row['maxrate_kbps']}k, bufsize {row['bufsize_kbit']}k"
    return text


def to_markdown(report: dict[str, Any]) -> str:
    """Return the report as a Markdown document with the comparison table."""
    size = report["resolution"]
    lines = [
        "# Exercise 3 - Codec wars",
        "",
        f"`{report['video']}` ({size['width']}x{size['height']}, {report['fps']:g} fps, "
        f"{report['duration_s']:g} s, {report['source_codec']}) encoded with a target of "
        f"{report['target_bitrate_kbps']} kbit/s.",
        "",
        "| Codec | Encoder | Options | Rate control | Time (s) | Size (bytes) | Size (MB) "
        "| Video bitrate (kbit/s) | Whole file (kbit/s) | VMAF |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["results"]:
        lines.append(
            f"| {LABELS[row['codec']]} | `{row['encoder']}` | `{row['encoder_args']}` "
            f"| {describe_rate_control(row)} "
            f"| {row['encoding_time_s']:.2f} | {row['size_bytes']} | {row['size_mb']:.2f} "
            f"| {row['video_bitrate_kbps']:.0f} | {row['overall_bitrate_kbps']:.0f} "
            f"| {row['vmaf']:.2f} |"
        )
    lines += [
        "",
        "How it was measured:",
        "",
        f"- One run per codec, one at a time, on {report['cpu_count']} CPU cores. "
        f"FFmpeg {report['ffmpeg_version']}.",
        "- The time is the whole conversion: decoding, video encoding (all the passes) and "
        "audio encoding.",
        "- VP9 uses two passes because with one pass it does not respect the target bitrate.",
        "- The size includes the audio (128 kbit/s target). 1 MB = 1,000,000 bytes.",
        "- VMAF is the mean of all the frames against the source video, with the default model "
        f"of FFmpeg {report['ffmpeg_vmaf_version']}.",
        "- The speed presets are not equivalent between encoders, so time and quality depend "
        "on the options of the table, not only on the codec.",
        "",
        f"![Comparison chart]({OUTPUT_NAME}.png)",
    ]
    return "\n".join(lines) + "\n"


def plot_results(report: dict[str, Any], output_path: Path) -> None:
    """Save a chart with one panel per metric: quality, file size and encoding time."""
    results = report["results"]
    names = [LABELS[row["codec"]] for row in results]
    # Separate panels because each metric has its own unit and scale.
    figure, axes = plt.subplots(1, len(PANELS), figsize=(13, 4.6), facecolor="white")
    for axis, (key, title, value_format) in zip(axes, PANELS):
        values = [row[key] for row in results]
        bars = axis.bar(names, values, width=0.55, color=BAR_COLOR)
        axis.bar_label(
            bars, [value_format.format(value) for value in values],
            padding=3, color=TEXT_COLOR, fontsize=11,
        )
        axis.set_title(title, loc="left", fontsize=11, color=TEXT_COLOR, pad=12)
        # All the axes start at 0, so the length of the bars can be compared.
        axis.set_ylim(0, 100 if key == "vmaf" else max(values) * 1.15)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color("#cccccc")
        axis.tick_params(length=0, colors=MUTED_COLOR)
        axis.tick_params(axis="x", labelsize=11, labelcolor=TEXT_COLOR)
        axis.grid(axis="y", color="#e6e6e6", linewidth=0.8)
        axis.set_axisbelow(True)
    figure.suptitle(
        f"VP8, VP9, H.265 and AV1 at {report['target_bitrate_kbps']} kbit/s "
        f"({report['video']}, {report['resolution']['height']}p)",
        x=0.01, ha="left", fontsize=14, color=TEXT_COLOR,
    )
    figure.tight_layout(w_pad=3)
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def main(argv: list[str] | None = None) -> None:
    """Run the benchmark and save the JSON, Markdown and PNG files."""
    parser = argparse.ArgumentParser(description="Compare the codecs at the same bitrate")
    parser.add_argument("--video", type=Path, default=Path(DEFAULT_VIDEO))
    parser.add_argument("--output-dir", type=Path, default=PRACTICE2_ROOT / "evidence")
    args = parser.parse_args(argv)

    # Checked before encoding, because the encodings take several minutes.
    if not args.video.is_file():
        parser.error(f"video not found: {args.video}")
    if not is_vmaf_available():
        parser.error(f"{get_vmaf_binary()} has no libvmaf, set FFMPEG_VMAF to a build with it")

    with tempfile.TemporaryDirectory() as folder:
        # Local copy: reading from Google Drive would slow down the first codec.
        video = Path(shutil.copy(args.video, folder))
        report = build_report(video, run_benchmark(str(video), BITRATE))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / OUTPUT_NAME
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    output.with_suffix(".md").write_text(to_markdown(report))
    plot_results(report, output.with_suffix(".png"))
    print(to_markdown(report))


if __name__ == "__main__":
    main()
