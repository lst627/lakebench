"""Plot the published GPT-6 vs GPT-6.3 Astra process means.

Run from the repository root with ``python scripts/plot_astra_version_process.py``.
The values are read from the two preserved process reports.
"""

from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
GAMES = ["The Lake", "Arles", "The Mill", "Theatre", "Seasons"]
DIMENSIONS = [
    "Interface control",
    "State tracking",
    "Clue integration",
    "Exploration planning",
    "Error recovery",
    "Verification and stopping",
]
COLOR_ASTRA = "#355f91"
COLOR_ASTRA63 = "#4a896d"


def read_means(path: Path) -> np.ndarray:
    rows = {}
    for line in path.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] not in DIMENSIONS:
            continue
        if len(cells) != len(GAMES) + 1:
            raise ValueError(f"Unexpected process row in {path}: {line}")
        rows[cells[0]] = [float(re.fullmatch(r"(\d+\.\d+) \(\d+\)", cell).group(1)) for cell in cells[1:]]
    if set(rows) != set(DIMENSIONS):
        raise ValueError(f"Missing process dimensions in {path}")
    return np.array([rows[dimension] for dimension in DIMENSIONS]).T


def main() -> None:
    astra = read_means(ROOT / "reports/retrained-chunked-astra-process-2026-12-16.md")
    astra63 = read_means(ROOT / "reports/retrained-chunked-astra63-process-2026-12-19.md")
    fig, panels = plt.subplots(3, 2, figsize=(16, 13.5))
    axes = list(panels.flat[:5])
    fig.patch.set_facecolor("white")
    y = np.arange(len(DIMENSIONS))
    for game_index, (game, ax) in enumerate(zip(GAMES, axes)):
        ax.barh(y - 0.17, astra[game_index], height=0.30, color=COLOR_ASTRA, label="GPT-6 Astra")
        ax.barh(y + 0.17, astra63[game_index], height=0.30, color=COLOR_ASTRA63, label="GPT-6.3 Astra")
        for dimension_index in range(len(DIMENSIONS)):
            ax.text(astra[game_index, dimension_index] + 0.025, y[dimension_index] - 0.17,
                    f"{astra[game_index, dimension_index]:.2f}", va="center", fontsize=9, color="#32465d")
            ax.text(astra63[game_index, dimension_index] + 0.025, y[dimension_index] + 0.17,
                    f"{astra63[game_index, dimension_index]:.2f}", va="center", fontsize=9, color="#32465d")
        ax.set_yticks(y, DIMENSIONS, fontsize=10)
        ax.invert_yaxis()
        ax.set_xlim(0, 4.45)
        ax.set_xticks(range(5))
        ax.set_xlabel("Process score (0–4)", fontsize=10)
        ax.set_title(game, fontsize=14, weight="bold", pad=10)
        ax.xaxis.grid(True, color="#d8dee7", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
        for spine in ("top", "right", "left"):
            ax.spines[spine].set_visible(False)
        ax.spines["bottom"].set_color("#b9c3cf")
    panels.flat[-1].axis("off")
    fig.suptitle("Astra process scores: GPT-6 vs GPT-6.3", fontsize=20, weight="bold", y=0.985)
    fig.text(0.5, 0.955, "Event-weighted six-skill means, 0–4 · one run per game and model",
             ha="center", fontsize=12, color="#5a6573")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, fontsize=12,
               bbox_to_anchor=(0.5, 0.012))
    fig.subplots_adjust(left=0.19, right=0.96, top=0.915, bottom=0.075, wspace=0.52, hspace=0.42)
    bottom = axes[-1].get_position()
    axes[-1].set_position([0.5 - bottom.width / 2, bottom.y0, bottom.width, bottom.height])
    output = ROOT / "docs/figures/astra-6-vs-63-process-bars.png"
    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
    print(output)


if __name__ == "__main__":
    main()
