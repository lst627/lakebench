# Feedback protocol v2: decision-budgeted trials (historical)

> Historical experiment protocol. Current rollouts use the registered settings
> described in [README.md](README.md); do not treat this document as current
> launch instructions.

The strict v1 pilots remain preserved. DeepSeek's Arles pilot stopped after one
executed action because a subsequent click had null coordinates. Qwen's Lake
pilot stopped before executing a returned out-of-bounds point. These are real
strict-interface failures, not completed 1,000-action trajectories.

V2 introduces a bounded tool-error response rather than ending at the first
invalid argument. It does not strengthen the efficiency instruction or add any
puzzle hints. The baseline screenshot, notes, 12-action history, action schema,
pixel-coordinate convention, and no-error system prompt remain unchanged.

## Rules

- Maximum **1,000 returned decision turns**, not a promise of 1,000 valid mouse
  inputs. Invalid decisions consume the budget and receive no inferred movement.
- Log response ID, model identity, raw visible output, and returned usage before
  semantic action validation. A network failure can still have unreported charges.
- Reject schema errors or points outside the crop. Never clamp coordinates,
  guess missing values, or silently reinterpret normalized coordinates as pixels.
- Return only generic schema/bounds feedback and the rejected action, excluding
  its memory field from history. Keep the previous valid memory on rejection.
- A rejected turn has a fresh after-image, `executed: false`, and a recorded
  validation error. Background animation/time can still advance.
- Stop on refusals, incomplete/no output, unexpected browser execution failures,
  navigation, completion claims, or normal resource limits. Do not retry refusals.
- Track returned decisions, rejected decisions, and executed inputs separately.
  Completion claims remain unverified until independent screenshot review.
- Resume only with the same protocol and prompt condition. Rejected decisions
  replay as elapsed time/no-ops. Checkpoint freshness includes decision counts.
  Deduct previous returned costs from any per-trial remaining cost allowance.
- Model/API failures stay in the reports. Prior strict failures are not overwritten
  or reclassified as successful v2 trials.

## Comparability

Within v2, use the same decision budget, generic feedback, observation interface,
and rubric. Qwen's provider-default reasoning is explicitly distinct from
DeepSeek's low reasoning. Historical Astra runs used strict behavior; their
no-error requests are unchanged by v2, but they are not new controlled v2 repeats.
Report the protocol alongside any comparison rather than asserting causality
from one run. Costs, invalid-action rate, progress bounds, and verified completion
answer different questions.

The manual JSON-schema request has been checked against the pinned SDK helper's
wire schema. Refusal/incomplete handling follows the Responses API shape; the
API route remains OpenRouter for the non-GPT trial matrix.
