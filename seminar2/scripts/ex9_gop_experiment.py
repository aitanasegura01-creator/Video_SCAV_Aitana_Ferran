"""Exercise 9 experiment: compare GOP configurations through the /gop endpoint.

Encodes the clip with each combination of -g and -bf, sends every version to
POST /gop and writes the comparison (JSON + chart) to screenshots/.

Usage (from the repo root): python seminar2/scripts/ex9_gop_experiment.py clip.mp4
"""

import json
from pathlib import Path
import sys
import tempfile
from typing import Any

from fastapi.testclient import TestClient
import matplotlib

matplotlib.use("Agg")  # draw to a file, no window
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

SEMINAR2_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SEMINAR2_ROOT))

from app.main import app
from services.gop import encode_gop

GOP_SIZES = (12, 60, 250)
B_FRAMES = (0, 2)
OUTPUT_DIR = SEMINAR2_ROOT / "screenshots"
COLORS = {"I": "#257de0", "P": "#f47230", "B": "#00b894"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def analyse(clip: str) -> list[dict[str, Any]]:
    """Encode the clip with every configuration and return the /gop responses."""
    client = TestClient(app)
    results = []
    with tempfile.TemporaryDirectory(prefix="s2_ex9_") as workdir:
        for gop_size in GOP_SIZES:
            for b_frames in B_FRAMES:
                encoded = Path(workdir) / f"g{gop_size}_bf{b_frames}.mp4"
                encode_gop(clip, str(encoded), gop_size, b_frames)
                with open(encoded, "rb") as fh:
                    response = client.post("/gop", files={"video": (encoded.name, fh, "video/mp4")})
                response.raise_for_status()
                results.append({"g": gop_size, "bf": b_frames, **response.json()})
    return results


def draw_chart(results: list[dict[str, Any]], path: Path) -> None:
    """Draw the size of every frame, with one plot per configuration."""
    fig, axes = plt.subplots(
        len(GOP_SIZES), len(B_FRAMES), figsize=(13, 9), sharex=True, sharey=True
    )
    for ax, result in zip(axes.flat, results):
        frames = result["frames"]
        ax.bar(
            range(len(frames)), [frame["size_bytes"] / 1000 for frame in frames],
            width=0.75, color=[COLORS[frame["type"]] for frame in frames],
        )
        counts = result["counts"]
        ax.set_title(
            f"-g {result['g']}  -bf {result['bf']}", loc="left", color=TEXT, fontweight="bold"
        )
        ax.set_title(
            f"I {counts['I']} · P {counts['P']} · B {counts['B']} · "
            f"total {result['total_size_bytes'] / 1000:,.0f} kB",
            loc="right", color=MUTED, fontsize=10,
        )
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, linewidth=1)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(colors=MUTED, length=0)
        ax.margins(x=0.01)
    for ax in axes[-1]:
        ax.set_xlabel("Frame (display order)", color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("Frame size (kB)", color=MUTED)
    fig.suptitle(
        "Size of every frame for each GOP configuration",
        x=0.01, ha="left", color=TEXT, fontsize=15,
    )
    fig.legend(
        handles=[Patch(color=color, label=f"{kind}-frame") for kind, color in COLORS.items()],
        loc="upper right", ncols=3, frameon=False, labelcolor=TEXT,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path, dpi=130)


def main() -> None:
    """Run the experiment with the clip given as argument."""
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    results = analyse(sys.argv[1])
    summary = {
        "encoder": "libx264 -preset medium -crf 23 -pix_fmt yuv420p, video only",
        "configurations": [
            # everything except the long list of frames (the chart shows it)
            {key: value for key, value in result.items() if key != "frames"}
            for result in results
        ],
    }
    json_path = OUTPUT_DIR / "ex9_gop_comparison.json"
    json_path.write_text(json.dumps(summary, indent=2) + "\n")
    draw_chart(results, OUTPUT_DIR / "ex9_gop_chart.png")


if __name__ == "__main__":
    main()
