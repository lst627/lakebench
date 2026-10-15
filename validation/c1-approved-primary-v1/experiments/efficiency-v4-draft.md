# Efficiency protocol v4 — draft, not approved

The single parameter authority is `efficiency-v4-draft.json`. Nothing in this
draft authorizes spending. No model inference call has been made for v4.
Historical baseline results stay unchanged and must not be relabeled v4.

## Approved game selection

On October 11, the owner approved the previously listed eight-game roster,
including Case 23: The Lake, Arles, Seasons, Case 23, The Mill, Birthday, Theatre,
and The Cave. See `approved-game-roster.json` for the approval scope and validation
status. Harvey's Box remains held out. Game approval does not waive access,
sensory/timing, rubric, or ending validation and does not authorize paid calls.

The executable-settings draft below still describes the earlier three-game
development subset; it is not the complete approved game scope. Keeping all four
candidate models would produce 32 primary cells across eight games, before any
smoke test or repeats. The old $220 proposal is unapproved and must not be treated
as approval or a complete budget for the expanded matrix. Finalize the expanded
settings and development budget before requesting execution approval.

## Scope of money reservations

Per the owner's clarification, money reservation is **only a development
safeguard for this campaign**. The reservation ledger, funding pools, proposed
$220 allocation, and financial-controller checks are not part of the public
benchmark's definition, metrics, or required user workflow. Do not expand them
into a benchmark feature or make public adoption depend on them.

Keep actual token/cost reporting, explicit run limits, failure records, and
reproducible retry accounting in the benchmark. Keep reservation machinery
optional and development-only in the release. Existing evidence and cost records
must be preserved. This scoping change does not approve spending or remove the
current owner's approval gate; further work should prioritize game/rubric
validation, evaluation correctness, and the public benchmark interface.

## Two-stage evaluation workflow

The owner's plan is to **establish the protocol using cheaper models first**, then
evaluate all selected models under the established controlled protocol. Do not
require a fully finished final benchmark before allowing an approved cheap
calibration batch, and do not spend on Opus/Astra while still tuning the protocol.

### Stage 1 — cheap-model calibration

1. Prepare a bounded, explicitly approved development batch using the cheap
   candidates (currently DeepSeek and Qwen). Specify exact IDs/routes, effort,
   starting states, prompt, decision ceiling, output limits, retries, and cost cap
   for that batch. Approval of the game roster alone is not spending approval.
2. Before its first call, verify the efficiency instruction and counters in the
   actual serialized request, and verify basic game access/start/input behavior.
   A small compatibility smoke may precede longer cheap-model pilots.
3. Use those pilots to discover and fix observation, action, memory/history,
   timing/audio, scoring, budget, and recovery issues. The final rubric and protocol
   may evolve during this stage. Version every changed condition and preserve all
   failures/costs; a changed-condition rerun is a new calibration experiment.
4. Label these runs **calibration/development**, not final comparative results.
   Keep walkthrough-guided reference traces separate from blind model pilots.

### Stage 2 — frozen controlled comparison

1. Review the cheap-model calibration evidence and freeze the final protocol,
   game-specific starts/limitations, rubrics, budgets, repetition counts, and
   recovery rules. Present the exact expanded matrix and development spending cap
   for approval before executing it.
2. Evaluate all selected models, including the cheap models again, under that
   same frozen protocol. Opus and gpt-astra belong here, after the reviewed gates.
3. Do not fold exploratory calibration samples into the final comparison or
   reuse a favorable pilot as a substitute for a fresh controlled trial. If a
   material protocol defect is discovered, stop, version the correction, disclose
   affected runs, and obtain approval for the required reruns.

Reservation machinery is only an optional development safeguard. It is neither
a scientific benchmark requirement nor a reason to indefinitely postpone the
cheap calibration needed to establish the protocol. Actual usage/cost reporting,
explicit bounded spending approval, and transparent failure/retry records remain.

## Candidate matrix and spending proposal

The draft crosses four exact candidate model IDs with three proposed games,
one primary repetition per cell: 12 primary trials, each with a 1000-decision
ceiling. The proposed total cap is **$220**, allocated as $195 in primary-trial
ceilings, $1 for the cheap smoke test, and $24 reserved for bounded retries.
This is **not approved**, not a cost forecast, and not a guarantee of full-budget
completion. No project-wide production spending boundary is active yet. An
offline single-ledger reservation prototype is now implemented, not deployed.

Historical Astra low-effort efficiency data recorded roughly $26.70 for one
1000-action Lake trajectory. That is context for proposing a $40 Astra trial
ceiling, not a quote or guarantee for other games/prompts. Opus has no matched
cost observation here. Current catalog pricing is only a snapshot. Failed or
timed-out requests may have unreturned charges; they must retain reservations,
not be counted as free. A dedicated evaluation-key spending limit or equivalent
operator-controlled funding boundary is required before paid execution; an
existing shared credential's limits must not be changed without approval.

## Budget and retry semantics to implement

Every returned model response consumes a decision, including invalid actions,
explicit waits, known output truncations, terminal model actions, and failed
responses carrying a parsed model response. Transport failures with no returned
model response consume attempt/cost/time allowances but not a decision. Retry
the same request only within the explicit attempt limits and remaining monetary
reservation. No game action may execute twice because a response was uncertain.

Restore only from verified state with preserved notes/history and cumulative
accounting. If replay cannot restore the state, retain the failure and permit a
separately labeled fresh trial only within the preapproved retry allowance.
Never call it the same resumed trajectory. Refusals/content filters are terminal,
not bypass targets. A model saying blocked is a reviewed model outcome unless
independent evidence establishes an actual infrastructure failure.

## Current no-spend protection and tests

The local `create_client` now uses a denying offline transport by default.
There is deliberately no production unlock flag yet. Only an explicit offline
`httpx2.MockTransport` can be injected for dry-run tests. The pinned installed
SDK uses `httpx2`, whose version is now explicitly pinned. The lock is deployed
to Cluster with matching SHA-256 and compute-node offline denial tests. Do not invoke
old model launchers or archives. See `experiments/v4-control-validation.md` for
the limited model-free validation evidence; paid execution remains unauthorized.

`tests/test_wire_preflight.py` captures the actual serialized JSON from the
installed SDK for all four candidate IDs at decisions 0, 1, and 999. The tests
read the actual draft matrix rather than a separate hard-coded configuration. They check
the efficiency text, counters, image bytes, reasoning, provider controls, schema,
and output allowance. A mock response proves serialization only, not real model
access, vision competence, or provider acceptance. Existing browser fixtures
provide separate pixel/input checks. The default network-denial test patches
the real network transport to fail if it is reached.

## Offline retry and accounting prototype

`lakebench.retrying` performs request-only retries, never game inputs. It freezes
the exact JSON request, permits at most two additional attempts, respects
Retry-After and the remaining deadline, and passes a bounded timeout to the
request operation. Typed policy/refusal, authentication, invalid-request, and
unknown errors do not become retries merely because an HTTP status looks
transient. A parsed returned response is returned once, not hidden inside a
transport retry loop. Missing cost keeps a returned-response reservation held;
it does not authorize replaying that already received decision.

`lakebench.spending` records nanodollar-rounded reservations in one SQLite
ledger tied to a protocol digest. Transactions enforce pool/total limits and
retry allowances; duplicate request attempts and changed request hashes are
rejected. Unknown/in-flight charges survive restart without becoming zero.
Reconciliation needs an evidence identifier. If a reported charge exceeds its
reservation, the true amount is retained and new requests are halted rather
than clamping the charge. This is conservative accounting, not a provider
invoice guarantee or permission to execute.

Fault tests cover concurrent local processes, crashes before/after commit,
HTTP 502 then 429 then success, deadline expiry, insufficient funds, typed
refusals, missing usage, and over-reservation charges. An actual SDK mock-transport
test confirms a retried request keeps identical serialized prompt/provider
fields. No inference is involved.

The optional `run(args, accounting=...)` path now connects the reservation/retry
controller to the actual episode loop and SDK request builder. Browser-fixture
tests use a locked client with an injected mock transport: a 502 followed by an
invalid action and a wait produces three HTTP attempts, two returned decisions,
and one executed action. The retry's wire payload is unchanged; the next returned
decision receives updated counters. Unknown transport charges remain reserved.
Unpriced returned responses and reservation overruns are logged as consumed
decisions, preserve their usage and raw action text, execute no game input, and
stop as `accounting_unresolved`. Even failure to read the ledger while handling
an accounting error cannot discard the already returned response.

This is an offline integration, not a production approval or unlock mechanism.
It has no CLI activation flag. Accounted resume now has a restricted in-process
offline integration described below; it is not a Slurm takeover or paid-run unlock.
The older unaccounted resume path is not an approved alternative. Returned failures with status `failed`
and error code `server_error` or `rate_limit_exceeded` now support at most two
consecutive continuations and twenty total per episode, separately from the
unreturned transport-retry allowance. Each failed response consumes a decision
and retains its cost. The next request has updated counters and explicit no-input
infrastructure feedback; it is not disguised as an identical transport retry.
Delays are 5/15 seconds, extended by valid `Retry-After` headers, and never exceed
the remaining time/decision budget. Refusals, policy/unknown error fields, and
unpriced responses stop. The in-process recovery path restores continuation counts
and a conservative outstanding delay from the audited ancestry; crash-safe remote
takeover remains unfinished. Accounting metadata and a final ledger snapshot (or an
explicit snapshot-error marker) are included in private evidence exports.

The full local suite passed **127 tests** in 41.342 seconds; evidence:
`runs/protocol-v4-preflight/tests-inprocess-recovery-suite.log`. Tests establish
these fixture behaviors, not real provider compatibility or crash-safe cluster
coordination. The preceding 106-test integration snapshot is deployed to Cluster;
its 106 tests passed on Cluster in 41.484 seconds under model-free control job
`41735291`. The newer cumulative preflight and in-process recovery are local only.

**Still blocking paid execution:** the authoritative controller and crash-takeover
policy, safe durable storage on Cluster, conservative per-request price bounds,
provider-side funding boundary, approval-digest binding, abrupt-termination recovery
and reconciliation, Cluster recovery integration tests, and
per-game validation. Do not deploy concurrent SQLite writers across GPFS
nodes based on local tests; SQLite's network-filesystem cautions apply. Creating
another ledger copy is not a new spending authorization and must not reset funds.
The local default inference-denial transport remains unchanged.

Implementation references:
- https://www.sqlite.org/atomiccommit.html
- https://www.sqlite.org/useovernet.html
- https://openrouter.ai/docs/api_reference/errors-and-debugging

## Cumulative recovery preflight

`python -m lakebench.recovery_accounting --source RUN --ledger LEDGER --output NEW_REPORT`
produces a read-only accounting review, not an executable resume or permission to
spend. It audits every recorded ancestor, checks remaining decision/token/time/cost
budgets against the original ceilings, and retains cumulative returned usage plus
the ledger's outstanding reservations. It reconstructs each received request from
the recorded prompt, screenshot, and settings and checks its hash and charge
against the corresponding ledger settlement. Source hashes accompany the report.

The review rejects changed settings, reset budgets, altered prompts, missing
settlements, invalid time values, and model stops. Returned-failure continuation
counts and a conservative delay survive the review. Attempts outside the supplied
ancestry are flagged rather than ignored; unresolved requests remain liabilities,
not free funds. Token totals explicitly cover returned usage only—unknown requests
may have additional unreported usage.

Tests cover real offline browser-run artifacts and an explicitly assembled
two-segment fixture. That fixture tests ancestry arithmetic and request/ledger
matching, **not an actual resumed browser execution**. The CLI neither sends model
requests nor modifies the ledger and refuses to overwrite an existing report.

The CLI report alone cannot enable a resume. It always requires authoritative
terminal-state verification, an exclusive recovery claim, and visual restoration;
unknown requests additionally require reconciliation. Controller takeover,
durable cluster coordination, and abrupt-termination recovery are still required.
The restricted in-process integration below is not yet deployed to Cluster; the
running Arles job has the preceding 106-test source set.

### Exclusive recovery claims

New ledgers also record recovery claims. A transaction permits at most one active
claim per funding pool and one target per source-artifact digest. Claims bind the
protocol/pool, source manifest, target run, caller-stable claim ID, and the digest
of terminal-state evidence. The digest records supplied evidence; it does **not**
verify that a scheduler job is terminal. That remains a controller responsibility.

Four competing local processes produced one winning claim. A separate process
crash preserved its claim; another caller could not take it over. An identical
request returns the existing record with `created:false`, not permission to launch
again. All claim results explicitly set `execution_authorized:false`. There is no
age-based expiration or automatic release. Completion evidence cannot be replaced,
and a completed source cannot be replayed as a fresh recovery. Claim completion is
bookkeeping, not a claim that the game or benchmark is complete.

The read-only recovery report has a stable source-manifest digest and flags active
claims. Legacy ledgers without the new claim table still expose their original
charges/reservations but reject claim creation; do not recreate them to reset
funding. A reviewed migration/takeover mechanism is still needed. These primitives
are not connected to an authorized production recovery dispatcher, and local
SQLite tests do not validate cross-node Cluster storage or fencing.

### In-process offline recovery integration

`lakebench.episode_recovery` connects the cumulative review, exclusive claim,
remaining budgets, and actual browser replay for episodes that return within the
same Python process. `run` issues an in-memory terminal receipt only after its
browser and SDK client have closed and artifacts are saved. A saved status file
alone is rejected. Preparing a recovery verifies that receipt, source hashes,
ledger settlements, and completed ancestry claims; unresolved requests block it.
Changed settings, remaining budgets, or permit contents cannot dispatch requests.

The recovered run claims its source before restoration, replays the recorded
inputs, and requires explicit visual confirmation before creating its model client.
It records both review-image hashes and checks that source artifacts stayed
unchanged. Responses receive cumulative used/remaining counters; token and play
budgets are reduced, costs stay in the original ledger, and the summary includes
cumulative actions, decisions, tokens, play time, and estimated returned cost.

Offline tests clicked the fixture's door, interrupted before another request,
replayed the input in a fresh browser, compared restored/final pixels, and verified
that no mocked model request occurred before confirmation. Another test resumed
through three actual segments without resetting counters or spending. Denied
visual confirmation, source mutation, forged status data, and altered budgets
prevented dispatch. These are fixture results, not real-game restoration proof.
Another resumed-episode test retained an earlier returned-failure continuation,
its outstanding delay, and the model-visible infrastructure feedback rather than
resetting the retry allowance.

There is still no paid-network unlock or CLI recovery activation. This in-memory
receipt does not survive a process crash and does not prove Slurm termination.
Uncaught failures may leave a claim requiring controller reconciliation. A real
Cluster supervisor, authoritative terminal observations, crash-safe takeover/fencing,
and actual Rusty Lake restoration evidence remain mandatory before paid execution.

## Metadata sources (checked October 11, 2026)

- Public catalog: https://openrouter.ai/api/v1/models
- Per-model provider metadata: `https://openrouter.ai/api/v1/models/MODEL_ID/endpoints`
- Requested Astra family: https://developers.openai.com/api/docs/models/gpt-6-astra
- Anthropic effort semantics: https://platform.claude.com/docs/en/build-with-claude/effort

Provider/effort labels are not equivalent compute budgets across vendors.
Before sign-off, revalidate metadata and record the exact selected snapshot.
