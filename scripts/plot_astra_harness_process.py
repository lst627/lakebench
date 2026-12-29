"""Plot recorded five-game GPT-6 Astra process means for two current harness names.

Four-game values come from the preserved public judge reports. The Lake values
come from the authoritative private fullgame-v2/CLI judge summaries and are
recorded in reports/astra-harness-results-provenance.md.
"""

from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np

GAMES = ["The Lake", "Arles", "The Mill", "Theatre", "Seasons"]
DIMENSIONS = ["Interface control", "State tracking", "Clue integration",
              "Exploration planning", "Error recovery", "Verification and stopping"]


def read_means(path: Path, games: list[str]) -> np.ndarray:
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


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    stateless_four = read_means(ROOT / "reports/stateless-astra-process-2026-12-12.md", GAMES[1:])
    retained_four = read_means(ROOT / "reports/retain-all-history-astra-process-2026-12-21.md", GAMES[1:])
    # Ordered like DIMENSIONS. These are judge-produced scores, not outcome estimates.
    stateless_lake = np.array([3.12, 3.02, 3.12, 3.01, 2.69, 3.15])
    retained_lake = np.array([4.00, 4.00, 3.69, 3.92, 3.00, 3.75])
    stateless = np.vstack((stateless_lake, stateless_four))
    retained = np.vstack((retained_lake, retained_four))
    if any(data.shape != (len(GAMES), len(DIMENSIONS)) for data in (stateless, retained)):
        raise ValueError("Expected one six-dimension process profile per game and harness")

    fig, ax = plt.subplots(figsize=(11.5, 6.5))
    fig.patch.set_facecolor("white")
    y = np.arange(len(DIMENSIONS))
    series = [
        ("stateless", stateless.mean(axis=0), "#d8904c", -0.17),
        ("retain_all_history", retained.mean(axis=0), "#355f91", 0.17),
    ]
    for label, values, color, offset in series:
        ax.barh(y + offset, values, height=0.30, color=color, label=label)
        for index, value in enumerate(values):
            ax.text(value + 0.035, y[index] + offset, f"{value:.2f}",
                    va="center", fontsize=10, color="#32465d")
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
    fig.suptitle("GPT-6 Astra: process scores by harness", fontsize=19, weight="bold", y=0.985)
    fig.text(0.5, 0.91, "Equal-weight mean of five game scores · one run per game and harness",
             ha="center", fontsize=11, color="#5a6573")
    fig.legend(loc="lower center", ncol=2, frameon=False, fontsize=11,
               bbox_to_anchor=(0.5, 0.012))
    fig.subplots_adjust(left=0.29, right=0.96, top=0.84, bottom=0.17)
    output = ROOT / "docs/figures/process-stateless-vs-retain-all-history-five-game-mean.png"
    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
