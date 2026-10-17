# Lake/Arles C2: four approved trajectories launched

**Observed October 15, 2026 at 13:41 PDT.** This is a launch/protocol audit,
not a model-performance ranking or a completed trajectory report.

## Approved scope and limits

The owner selected **The Lake and Arles first**, with DeepSeek V4.1 Flash and
Qwen3.8-27B, low reasoning, and **1,000 decision turns per run**. The owner then
authorized each run to remain within **$100**. This creates four separate
funding pools, at most $400 in aggregate by arithmetic; it is not a target spend.
Retries and unknown-charge reservations count inside each original $100 pool.
No extra smoke, fresh replacement run or retry allowance exists outside them.

The previous suggested larger per-game step limits and ten-cell plan were not
launched. Other games, FlashAdventure, Opus, GPT and paid judging are excluded
from this batch. The old C1 ledger and the external judge's unresolved holds
were neither reset nor charged to this new allocation.

## Launch evidence

All four durable local user services were live at the observation time. The
[aggregate audit](lake-arles-c2-launch-2026-10-15.json) contains exact run IDs,
observed decision/input counts, live PIDs, settled costs and in-flight holds.
These are dated observations, not a claim of continuous liveness afterward.

| Model | Game | Service | Recorded run |
| --- | --- | --- | --- |
| DeepSeek V4.1 Flash | Lake | `lakebench-c2-deepseek-lake-20261015` | `20261015T203225Z-b4d0c912` |
| Qwen3.8-27B | Lake | `lakebench-c2-qwen-lake-20261015` | `20261015T203225Z-11161957` |
| DeepSeek V4.1 Flash | Arles | `lakebench-c2-deepseek-arles-20261015` | `20261015T203225Z-a9cbd222` |
| Qwen3.8-27B | Arles | `lakebench-c2-qwen-arles-20261015` | `20261015T203225Z-2fcbf554` |

Launch-only screenshots were inspected before entering `ready`: the initial
Lake room and Arles bedroom both had empty inventories and no puzzle inputs.
The runtime checked the accepted SWF hashes and Chromium **153.0.8010.12**
before releasing any API call. The crop is **800×480** at `(240,229)` within
a **1280×900** viewport, with **750 ms** settling. Setup logs, including one
corrected Arles title-screen click, remain separate from measured inputs.

The first returned decision of every cell passed these checks:
- Exactly the same system/efficiency prompt hash across both games and models.
- Empty starting notes/history; visible counters `0 used / 1000 remaining`.
- Canonical request hashes match the frozen payload and reserved ledger entry.
- Requested and returned model IDs match; responses reflect `reasoning.effort=low`.
- Responses contain actions accepted by the action schema and priced usage.
- Accepted game-build and initial screenshot evidence exists before inference.

This validates initial request acceptance, not equal internal reasoning compute,
whole-episode correctness, semantic judge accuracy or completed-game success.
The pins remain `deepinfra/fp8` for DeepSeek and `deepinfra/bf16` for Qwen; do not
silently describe them as equal precision or allow provider fallback.

At the audit instant, the ledger held **$0.045984528 settled** and **$0.60 in
three active request reservations**, with **zero unknown attempts**. Holds are
not settled charges. Logs and accounting continue to change during execution.

## Runtime and next actions

The [isolated source snapshot](../validation/collection-c2-20261015/README.md)
preserves the full accounted runtime without replacing older/frozen snapshots
or the top-level judge implementation. **75 focused offline tests passed**,
including new four-cell scope, protocol/approval drift, independent $100 pool
enforcement, no hidden resend, device-window and startup-build checks.

The [protocol](../validation/collection-c2-20261015/experiments/lake-arles-c2-1000.json)
SHA-256 is `6e44c53c3a65db9fa78cb0e97c8b8602524594c7cd66683a6d9df71fd9effa3e`.
Private approval, ledger, controller FIFOs and trajectories are rooted at
`runs/lake-arles-c2-20261015/` in the evidence workspace, not in this repository.
The generic client remains locked; only the exact approved contract and
matching ledger reservation authorize the scoped launcher.

Workers stop at **00:40 PDT on October 16**, with up to 660 seconds allowed
for request shutdown/cleanup before the 01:00 device-off period. New dispatches
are also prohibited from 00:40 through 10:00 Vancouver time. These are
operational safeguards, not benchmark time limits or model-failure conditions.
The protocol's large finite wall-time value is runner compatibility, not an ETA.
No local service can continue while the computer is powered off or asleep.

Immediate next work:
1. Observe live workers and actual terminal artifacts; do not duplicate active
   cells or infer liveness from progress files alone.
2. Retain all decisions, action effects, usage, unknown costs and genuine model
   failures. Transport retries are bounded and accounted. A declared `done`
   ends that run but still requires independent completion review.
3. If a worker is operationally interrupted, verify its terminal checkpoint
   and cumulative counters before continuation. The fresh-launch entry point
   intentionally refuses attempted cells; unattended restoration is not yet
   implemented. Do not erase a prefix or silently fund a replacement episode.
4. Apply only the current outcome/process rubrics to all recorded decisions.
   Rubric validation and independent adjudication remain unfinished; do not
   call this a final leaderboard or a comparison with FlashAdventure yet.
