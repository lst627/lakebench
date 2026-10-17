# Matched FlashAdventure pilot

Observation: **October 16, 2026, 19:21 PDT**. This is a live collection audit,
not model-performance results or a reproduction of the published leaderboard.

## Scope and launch evidence

| Player | Game | Job | Decisions | Inputs | Live state |
| --- | --- | --- | ---: | ---: | --- |
| DeepSeek V4.1 Flash | Computer Office Escape | 41933976 | 45 | 43 | Running |
| Qwen3.8-27B | Computer Office Escape | 41933978 | 27 | 27 | Running |
| DeepSeek V4.1 Flash | Geometric Room Escape | 41933977 | 4 | 4 | Running |
| Qwen3.8-27B | Geometric Room Escape | 41933979 | 2 | 2 | Running |

Both `squeue` and `sacct` were checked. All four returned actual decisions after
operator-reviewed fresh rooms/empty inventories. Geometric was set to English.
No model saw launch controls, walkthroughs, evaluator criteria, DOM or game state.
The actual first-request system-prompt SHA-256 was
`1ec5041478e8065d14c4290fdb391596ab142f55cf9b18998bbe4c1c2e0ade96`
for every cell, matching C2, with used/remaining counters 0/1,000. Returned model
identities matched. The wire transport enforces the compiled request contract
and a matching ledger reservation before dispatch.

The owner requested comparator testing and retained a **$100 maximum per original
episode**. Four separate pools share an unchanged $400 maximum, not a spending
target. At the ledger read, **$0.050448481 was settled and $0.60 reserved for
in-flight calls**. Counters and ledger reads are non-atomic; a response may settle
between them. Existing C2/player and judge liabilities are separate and unchanged.
No paid FlashAdventure judge, extra repetitions, GPT/Opus or Arles continuation
is included. See the [aggregate](flashadventure-pilot-2026-10-16.json).

## What is controlled

The [frozen protocol](../experiments/flashadventure-c3-pilot-1000.json) preserves
C2's player, model, transport and retry fields exactly: low reasoning; pinned
DeepInfra FP8 for DeepSeek and BF16 for Qwen; no fallback; the same efficiency
instruction, explicit action schema, twelve-turn history, rolling notes,
16,384 output-token limit, 750 ms settling and 1,000 returned-decision ceiling.
Invalid and terminal turns consume decisions; executed inputs are reported
separately. Engine/build and game UI are declared environmental differences.

The environment adapter repositions the existing author iframe into the same
1280×900 viewport and `[240,229,800,480]` observation crop. It preserves native
aspect ratio with opaque white letterboxing and does not modify puzzle logic.
The native canvas is approximately 580×480, so the games' native interface scales
are not identical to Rusty Lake. Audio remains unavailable. These differences
must accompany any cross-game difficulty claim.

Official catalog provenance is pinned to upstream FlashAdventure commit
`c2a9cdad5dc03df1c901f0f5f872f7e21238e248`, using its task catalog and evaluator
definitions, **not** its COAST/default player or paid judge. The author-hosted
build fingerprints are:

| Game | Author page | Observed bootstrap SHA-256 |
| --- | --- | --- |
| Computer Office Escape | `https://masasgames.com/computerofficeescape` | `468fa2018cf131e0d107aa92d63e2cce0c4b7cc0eeb0c09fe52f6f1cefaddc7a` |
| Geometric Room Escape | `https://masasgames.com/geometricroomescape` | `367c9f119b3407175a409a3421f3d6c3587ecc6c140b5d25cb780076fdf2934a` |

The resource list/hashes and accepted Chromium version are verified before paid
calls. This pins observed 2026 author builds; binary identity with the original
paper's evaluation is not established. Camping Room Escape failed model-free
readiness with a blank zero-size canvas and remains an accessibility hold, not
a model failure. Selection is an accessibility pilot, not selection by scores.

## Execution and recovery

Each Cluster worker uses two CPUs, 8 GiB, zero GPUs and a 12-hour operational limit.
All four have passed their operator gate and can run while the local device is
off. Advanced game-save restoration has **not** been validated; storage export
alone does not prove that a future interrupted scene can be recovered faithfully.

An initial environment-argument forwarding bug stopped setup before any API
attempt. It was fixed, tested through an actual offline browser runner, and
reissued in isolated server snapshot `flashadventure-c3-pilot-20261016-r2`.
The original zero-attempt ledger/approval and source are retained. Only the
implementation binding changed; the existing pools, caps and player settings
were preserved. These zero-call setup failures are not model-result episodes.
The final protocol hash is
`a5bda3d4078d938df93399a801235e1925e1c9e4e7eb5e45dc778f357ed84118`.

Six focused tests pass, including C2 reverse-diff parity, actual prompt equality,
changed-setting rejection, source/build hashes and real adapter-hook execution.
The [overlay notes](../validation/flashadventure-c2-environment-v1/README.md)
describe the implementation and node-local control requirement.

## Difficulty comparison, not a premature ranking

1. Verify ending evidence at matched decision budgets **100/250/500/1,000**.
2. For verified completions, report decisions and executed inputs to the **first**
   verified ending. Failure at 1,000 does not measure solution length.
3. Include genuine early failure/completion terminals in success denominators;
   never pad them or continue a sealed terminal. Recover infrastructure prefixes
   under their original budgets instead of scoring them as model failures.
4. Report milestone coverage within each game's rubric, not as equal units of
   difficulty across games. Apply shared process dimensions with opportunity
   counts and adjudication/context limitations.
5. Treat four single episodes as a pilot. They cannot establish benchmark-wide
   statistical superiority, longer optimal solutions or universal hardness.
   Do not compare our player directly with published scores from other harnesses.

The Lake judge now has full decision coverage, but semantic adjudication and
accepted outcomes remain pending. LongPuzzleBench is the next secondary comparator
to reconcile, not an already launched batch. Deferred Rusty Lake games stay
deferred, and DeepSeek/Arles remains sealed at its genuine 767-decision terminal.
