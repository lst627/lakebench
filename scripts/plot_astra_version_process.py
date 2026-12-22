"""Plot the published GPT-6 vs GPT-6.3 Astra process means.

Run from the repository root with ``python scripts/plot_astra_version_process.py``.
The values are read from the two preserved process reports.
"""

from pathlib import Path
import re

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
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
LABELS = ["Interface", "State", "Clues", "Explore", "Recover", "Verify"]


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
    change = astra63 - astra
    fig, ax = plt.subplots(figsize=(12.4, 4.8), layout="constrained")
    fig.patch.set_facecolor("white")
    image = ax.imshow(change, cmap="RdBu", norm=TwoSlopeNorm(vmin=-0.7, vcenter=0, vmax=0.7), aspect="auto")
    ax.set_xticks(range(len(LABELS)), LABELS, fontsize=11)
    ax.set_yticks(range(len(GAMES)), GAMES, fontsize=11)
    ax.tick_params(top=True, labeltop=True, bottom=False, labelbottom=False, length=0, pad=9)
    ax.set_xticks(np.arange(-0.5, len(LABELS), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(GAMES), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for row in range(len(GAMES)):
        for col in range(len(LABELS)):
            ax.text(col, row, f"{astra[row, col]:.2f} → {astra63[row, col]:.2f}\n{change[row, col]:+.2f}",
                    ha="center", va="center", fontsize=9.8,
                    color="white" if abs(change[row, col]) > 0.45 else "#17202a", linespacing=1.5)
    colorbar = fig.colorbar(image, ax=ax, fraction=0.025, pad=0.025, ticks=[-0.6, -0.3, 0, 0.3, 0.6])
    colorbar.set_label("Change (GPT-6.3 minus GPT-6)", fontsize=10)
    colorbar.ax.tick_params(labelsize=9)
    ax.set_title("Process scores under the same chunked harness", loc="left", fontsize=15, weight="semibold", pad=20)
    output = ROOT / "docs/figures/astra-6-vs-63-process.png"
    fig.savefig(output, dpi=190, bbox_inches="tight", facecolor="white")
    print(output)


if __name__ == "__main__":
    main()
