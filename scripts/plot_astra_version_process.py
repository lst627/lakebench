"""Reproduce the archived GPT-6 vs GPT-6.3 Astra chunked-harness figure.

Run from the repository root with ``python scripts/plot_astra_version_process.py``.
Both source reports used the retired retrained_chunked harness. This plot is not
a comparison of either model on the current paradigm3 harness.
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


def read_means(path: Path, games: list[str] = GAMES) -> np.ndarray:
    rows = {}
    for line in path.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] not in DIMENSIONS:
            continue
        if len(cells) != len(games) + 1:
            raise ValueError(f"Unexpected process row in {path}: {line}")
        values = []
        for cell in cells[1:]:
            match = re.fullmatch(r"(\d+\.\d+) \(\d+\)", cell)
            if not match:
                raise ValueError(f"Unexpected process cell in {path}: {cell}")
            values.append(float(match.group(1)))
        rows[cells[0]] = values
    if set(rows) != set(DIMENSIONS):
        raise ValueError(f"Missing process dimensions in {path}")
    return np.array([rows[dimension] for dimension in DIMENSIONS]).T


def main() -> None:
    astra = read_means(ROOT / "reports/retrained-chunked-astra-process-2026-12-16.md")
    astra63 = read_means(ROOT / "reports/retrained-chunked-astra63-process-2026-12-19.md")
    astra_mean = astra.mean(axis=0)
    astra63_mean = astra63.mean(axis=0)
    fig, ax = plt.subplots(figsize=(11.5, 6.2))
    fig.patch.set_facecolor("white")
    y = np.arange(len(DIMENSIONS))
    ax.barh(y - 0.17, astra_mean, height=0.30, color=COLOR_ASTRA, label="GPT-6 Astra")
    ax.barh(y + 0.17, astra63_mean, height=0.30, color=COLOR_ASTRA63, label="GPT-6.3 Astra")
    for dimension_index in range(len(DIMENSIONS)):
        ax.text(astra_mean[dimension_index] + 0.035, y[dimension_index] - 0.17,
                f"{astra_mean[dimension_index]:.2f}", va="center", fontsize=10, color="#32465d")
        ax.text(astra63_mean[dimension_index] + 0.035, y[dimension_index] + 0.17,
                f"{astra63_mean[dimension_index]:.2f}", va="center", fontsize=10, color="#32465d")
    ax.set_yticks(y, DIMENSIONS, fontsize=11)
    ax.invert_yaxis()
    ax.set_xlim(0, 4.45)
    ax.set_xticks(range(5))
    ax.set_xlabel("Mean process score (0–4)", fontsize=11)
    ax.xaxis.grid(True, color="#d8dee7", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#b9c3cf")
    fig.suptitle("Astra process scores: GPT-6 vs GPT-6.3", fontsize=19, weight="bold", y=0.985)
    fig.text(0.5, 0.91, "Equal-weight mean of five game scores · one run per game and model",
             ha="center", fontsize=11, color="#5a6573")
    fig.legend(loc="lower center", ncol=2, frameon=False, fontsize=11,
               bbox_to_anchor=(0.5, 0.012))
    fig.subplots_adjust(left=0.29, right=0.96, top=0.84, bottom=0.16)
    output = ROOT / "docs/figures/astra-6-vs-63-process-five-game-mean.png"
    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
    print(output)


if __name__ == "__main__":
    main()
