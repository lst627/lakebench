"""Plot the recorded five-game stateless process comparison.

The checked aggregate in reports/baseline-model-process.json is derived from
stored judge verdicts; generating this figure makes no API calls.
"""

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "reports/baseline-model-process.json"
OUTPUT = ROOT / "docs/figures/process-baseline-four-models-five-game-mean.png"
DIMENSIONS = [
    ("interface_control", "Interface control"),
    ("state_tracking", "State tracking"),
    ("clue_integration", "Clue integration"),
    ("exploration_planning", "Exploration planning"),
    ("error_recovery", "Error recovery"),
    ("verification_stopping", "Verification and stopping"),
]
MODELS = [
    ("deepseek", "DeepSeek V4.1 Flash", "#d8904c"),
    ("qwen", "Qwen3.8-27B", "#4a896d"),
    ("astra", "GPT-6 Astra", "#355f91"),
    ("opus", "Claude Opus 5.5", "#8064a2"),
]
GAMES = ("the-lake", "arles", "the-mill", "theatre", "seasons")


def load_means() -> dict[str, np.ndarray]:
    data = json.loads(DATA.read_text())
    if data["games"] != list(GAMES) or data["scale"] != "0-4":
        raise ValueError("Unexpected baseline process data definition")
    if data["judge_spec_sha256"] != "143151a72cd79d8bca776c79efd07ad41feb46b9748836c01094384a9bf40db5":
        raise ValueError("Unexpected judge specification")
    means = {}
    for model, _, _ in MODELS:
        cases = data["models"][model]
        if set(cases) != set(GAMES):
            raise ValueError(f"Expected all reported games for {model}")
        game_values = []
        for game in GAMES:
            case = cases[game]
            if case["reviewed_decisions"] <= 0 or case["reviewed_decisions"] > case["returned_decisions"]:
                raise ValueError(f"Invalid coverage for {model}/{game}")
            if set(case["dimensions"]) != {key for key, _ in DIMENSIONS}:
                raise ValueError(f"Missing dimensions for {model}/{game}")
            scores = []
            for key, _ in DIMENSIONS:
                value = case["dimensions"][key]
                if value["scored_opportunities"] <= 0 or not 0 <= value["mean_0_4"] <= 4:
                    raise ValueError(f"Invalid score for {model}/{game}/{key}")
                scores.append(value["mean_0_4"])
            game_values.append(scores)
        means[model] = np.asarray(game_values).mean(axis=0)
    return means


def main() -> None:
    means = load_means()
    fig, ax = plt.subplots(figsize=(11.5, 8.0))
    fig.patch.set_facecolor("white")
    y = np.arange(len(DIMENSIONS))
    offsets = (-0.30, -0.10, 0.10, 0.30)
    for (model, label, color), offset in zip(MODELS, offsets):
        values = means[model]
        ax.barh(y + offset, values, height=0.18, color=color, label=label)
        for index, value in enumerate(values):
            rounded = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            ax.text(value + 0.035, y[index] + offset, str(rounded),
                    va="center", fontsize=9, color="#32465d")
    ax.set_yticks(y, [label for _, label in DIMENSIONS], fontsize=11)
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
    fig.suptitle("Baseline models: process scores", fontsize=19, weight="bold", y=0.985)
    fig.text(0.5, 0.92, "Equal-weight mean of five games · one stateless run per model and game",
             ha="center", fontsize=11, color="#5a6573")
    handles, labels = ax.get_legend_handles_labels()
    legend_order = (0, 2, 1, 3)  # Matplotlib fills two-column legends by column.
    fig.legend([handles[i] for i in legend_order], [labels[i] for i in legend_order],
               loc="lower center", ncol=2, frameon=False, fontsize=11,
               bbox_to_anchor=(0.5, 0.005))
    fig.subplots_adjust(left=0.29, right=0.96, top=0.86, bottom=0.16)
    fig.savefig(OUTPUT, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(OUTPUT)


if __name__ == "__main__":
    main()
