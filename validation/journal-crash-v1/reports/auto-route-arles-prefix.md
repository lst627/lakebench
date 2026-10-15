# Auto-routed Arles v3: interrupted prefix, not a full-budget result

This retained pilot contains **42 returned decisions and 41 executed actions**.
Its declared maximum was 1,000 decisions, but a provider error ended it early.
Do not rank it as a completed 1,000-decision model evaluation.

| Field | Recorded result |
| --- | --- |
| Requested model | `deepseek/deepseek-v4.1-flash` |
| API route | OpenRouter default provider selection |
| Prompt / control protocol | v3 explicit JSON contract, notes, validation feedback |
| Reasoning | Low requested |
| Output allowance | 16,384 tokens per response |
| Returned decisions / executed actions | 42 / 41 |
| Rejected actions | 0 |
| Framework stop label | `model_no_action` |
| Terminal response status | `failed` |
| Terminal generation finish reason | `error`, not a refusal |
| Terminal provider | OpenInference; the inspected endpoint catalogue advertised FP4 |
| Recorded API cost | $0.029866054 |
| Predeclared milestone score at interruption | 0/100 |
| Completion verified | No |

## What the images show

The model remained at the title for its first 17 recorded turns, reached the
intro/room, then explored the blue table, cabinet, and vase area. It collected an
absinthe spoon, two painting fragments, and a sugar cube. No predeclared
puzzle-transition milestone was reached. **A zero milestone score does not mean
that nothing was collected or that the game controls did not work.**

The review covered all 42 after-frames, a contact sheet, and full-resolution
collection/final frames. It is assistant-assisted screenshot review, not a claim
of independent human labeling. The annotation and metric artifacts retain the
reviewer identity and rationale for every criterion.

## Verification and limitation

The artifact audit verified 84 before/after image hashes, all 42 request records,
counter agreement, and returned usage totals. The terminal response consumed
13,521 output tokens (13,520 reported as reasoning), returned no usable action,
and was recorded with zero returned cost for that response. A separate read-only
generation lookup identified the provider error. This is not evidence that the
model chose to stop or could not solve the puzzle.

This infrastructure-interrupted prefix is retained outside the full-budget
comparison. Its score describes only the recorded prefix; it does not predict
what would happen with the remaining budget. Auto-routed and provider-pinned
traces must remain separate conditions.

Private artifact identity: `deepseek-arles-v3 / 20261011T010742Z-8322f0b2`.
Private files include `audit.json`, `annotations-v1.json`, `metrics-v1.json`, the
original logs, and replay images. They are not silently bundled into a public
source release.
