"""Plot equal-weight five-game process means for the GPT-6 Astra harnesses.

Four-game values come from the preserved public judge reports. The Lake values
come from the authoritative private fullgame-v2/CLI judge summaries and are
recorded in reports/astra-harness-results-provenance.md.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from plot_astra_version_process import DIMENSIONS, GAMES, read_means


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    stateless_four = read_means(ROOT / "reports/stateless-astra-process-2026-12-12.md", GAMES[1:])
    retained_four = read_means(ROOT / "reports/paradigm3-astra-process-2026-12-21.md", GAMES[1:])
    chunked = read_means(ROOT / "reports/retrained-chunked-astra-process-2026-12-16.md")
    # Ordered like DIMENSIONS. These are judge-produced scores, not outcome estimates.
    stateless_lake = np.array([3.12, 3.02, 3.12, 3.01, 2.69, 3.15])
    retained_lake = np.array([4.00, 4.00, 3.69, 3.92, 3.00, 3.75])
    stateless = np.vstack((stateless_lake, stateless_four))
    retained = np.vstack((retained_lake, retained_four))
    if any(data.shape != (len(GAMES), len(DIMENSIONS)) for data in (stateless, retained, chunked)):
        raise ValueError("Expected one six-dimension process profile per game and harness")

    fig, ax = plt.subplots(figsize=(11.5, 6.5))
    fig.patch.set_facecolor("white")
    y = np.arange(len(DIMENSIONS))
    series = [
        ("Stateless", stateless.mean(axis=0), "#d8904c", -0.26),
        ("Retained conversation", retained.mean(axis=0), "#355f91", 0.0),
        ("Chunked retained", chunked.mean(axis=0), "#4a896d", 0.26),
    ]
    for label, values, color, offset in series:
        ax.barh(y + offset, values, height=0.23, color=color, label=label)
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
    fig.legend(loc="lower center", ncol=3, frameon=False, fontsize=11,
               bbox_to_anchor=(0.5, 0.012))
    fig.subplots_adjust(left=0.29, right=0.96, top=0.84, bottom=0.17)
    output = ROOT / "docs/figures/process-three-astra-harnesses-five-game-mean.png"
    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
