# Diagnostic-32 Lake interaction verification — 2026-10-28

**Purpose.** Independently check the earlier manual observation — "models keep dragging collected items instead of interacting correctly" — using raw recorded actions, not judge prose. Lake-only, 14 collected episodes; Office excluded.

## Raw executed input mix

| Condition | Model | Episodes | Executed inputs | Clicks | Drags | Clicks % | Drags % |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | DeepSeek | 2 | 141 | 99 | 26 | 70% | 18% |
| baseline | Qwen | 2 | 131 | 84 | 24 | 64% | 18% |
| execution | DeepSeek | 2 | 109 | 81 | 19 | 74% | 17% |
| execution | Qwen | 2 | 200 | 161 | 28 | 80% | 14% |
| reminder | DeepSeek | 1 | 84 | 41 | 33 | 49% | 39% |
| reminder | Qwen | 2 | 199 | 112 | 58 | 56% | 29% |
| subgoal | DeepSeek | 1 | 73 | 37 | 30 | 51% | 41% |
| subgoal | Qwen | 2 | 199 | 155 | 43 | 78% | 22% |

**Reading:** clicks dominate, but drags reach a **39–41% share** in the conditions that most strongly expose the wrong modality (DeepSeek reminder/subgoal). Qwen execution has the lowest share (14%) and its snap-assisted episodes use mostly clicks.

## What the drags actually do

Judge-verified state-change checks show most drags produce *some* frame change, so the problem is not that drag "does nothing" mechanically. The problem is what it tries to do.

Using a conservative coordinate heuristic (drag starting in the right-hand inventory strip `x>=700` and ending in scene `x<700` or `y<300`) plus the models' own action notes:

| Condition | Model | Drags | Inventory→scene | Combine/place note |
| --- | --- | ---: | ---: | ---: |
| baseline | DeepSeek | 26 | 15 | 24 |
| baseline | Qwen | 24 | 4 | 3 |
| execution | DeepSeek | 19 | 11 | 16 |
| execution | Qwen | 28 | 7 | 9 |
| reminder | DeepSeek | 33 | 21 | 31 |
| reminder | Qwen | 58 | 33 | 54 |
| subgoal | DeepSeek | 30 | 16 | 21 |
| subgoal | Qwen | 43 | 25 | 37 |

Representative notes include *"Drag worm onto hook to combine into baited hook"*, *"Drag hook from inventory directly onto the fishing line in the scene to attach it"*, and *"Drag the rod item from inventory onto the tripod... to set up the fishing rig."* The game's accepted interaction is selection+click, not inventory-to-scene drag-and-drop.

## Conclusion

This supports the earlier reading **with evidence**:

- The models do not merely "cannot click": they frequently apply a **drag-and-drop mental model to a click/select interface**.
- The wrong-modality pattern is strongest in DeepSeek reminder (21/33 drags inventory→scene) and persists across conditions, including after coordinate assistance.
- It is **not** simply repeated dead clicks: many of these drags are model-verifiable attempts to combine or place items where the game accepts no such gesture.

It does **not** establish:

- That every inventory-to-scene drag is an error (the coordinate heuristic is conservative and model notes are untrusted text, not verified game facts).
- A single "drag is the failure cause": those episodes also show low interface-control scores, failed state tracking, and repetitive recovery.
- Any full-game or benchmark ranking: these are 14 short lake checkpoints.

**Artifacts.** `evaluations/diagnostic32-lake-process-v1/raw-modality.json` and `drag-wrong-modality.json` contain the machine-computed rows.
