# Efficiency protocol v4 — draft, not approved

The single parameter authority is `efficiency-v4-draft.json`. Nothing in this
draft authorizes spending. No model inference call has been made for v4.
Historical baseline results stay unchanged and must not be relabeled v4.

## Approval and execution gates

1. Resolve exact IDs/routes from public metadata without inference. Account
   entitlement and actual API compatibility remain unverified until an approved
   paid smoke/probe. No floating latest aliases or silent route substitution.
2. Validate the actual SDK-serialized request, not just flags. Require the full
   efficiency instruction, visible cumulative used/remaining decision counts,
   explicit low effort, pinned provider/no fallback, correct image dimensions,
   memory/history, JSON schema, and output cap. Snapshot/hash the approved prompt.
3. Validate each fresh first-playable starting scene with model-free controls,
   no collected items or solved puzzle transitions. This is a proposed change
   from the old title-start protocol, not a retroactive correction of old data.
4. Freeze rubric versions and input/sensory limitations. Seasons is proposed as
   the third game; it needs a rubric and gameplay controls. Harvey remains an
   optional diagnostic, not a paid completion comparison, until its audio and
   timing limitations are resolved. No substitution is approved yet.
5. Implement and fault-test bounded same-condition retries, state restoration,
   request-cost reservations, global spending reconciliation, and approval
   digest checks. No legacy launcher is authorized by this draft.
6. Present the complete evidence packet, exact matrix, and proposed $220 total
   funding ceiling for explicit user approval. Then run only the approved cheap
   25-decision smoke test, review it, and release expensive models only on pass.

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
It has no CLI activation flag. Accounted resume is explicitly rejected until
cumulative recovery accounting is integrated and tested; the older unaccounted
resume path is not an approved alternative. Returned failures with status `failed`
and error code `server_error` or `rate_limit_exceeded` now support at most two
consecutive continuations and twenty total per episode, separately from the
unreturned transport-retry allowance. Each failed response consumes a decision
and retains its cost. The next request has updated counters and explicit no-input
infrastructure feedback; it is not disguised as an identical transport retry.
Delays are 5/15 seconds, extended by valid `Retry-After` headers, and never exceed
the remaining time/decision budget. Refusals, policy/unknown error fields, and
unpriced responses stop. The continuation counters currently live within one
episode; durable restoration of these counters remains part of the blocked
accounted-resume path. Accounting metadata and a final ledger snapshot (or an
explicit snapshot-error marker) are included in private evidence exports.

The full local suite passed **106 tests** in 21.864 seconds; evidence:
`runs/protocol-v4-preflight/tests-returned-failure-suite.log`. Tests establish
these fixture behaviors, not real provider compatibility or crash-safe cluster
coordination. The source changes have not yet been deployed/tested on Cluster.

**Still blocking paid execution:** the authoritative controller and crash-takeover
policy, safe durable storage on Cluster, conservative per-request price bounds,
provider-side funding boundary, approval-digest binding, cumulative recovery
accounting, Cluster integration tests, and
per-game validation. Do not deploy concurrent SQLite writers across GPFS
nodes based on local tests; SQLite's network-filesystem cautions apply. Creating
another ledger copy is not a new spending authorization and must not reset funds.
The local default inference-denial transport remains unchanged.

Implementation references:
- https://www.sqlite.org/atomiccommit.html
- https://www.sqlite.org/useovernet.html
- https://openrouter.ai/docs/api_reference/errors-and-debugging

## Metadata sources (checked October 11, 2026)

- Public catalog: https://openrouter.ai/api/v1/models
- Per-model provider metadata: `https://openrouter.ai/api/v1/models/MODEL_ID/endpoints`
- Requested Astra family: https://developers.openai.com/api/docs/models/gpt-6-astra
- Anthropic effort semantics: https://platform.claude.com/docs/en/build-with-claude/effort

Provider/effort labels are not equivalent compute budgets across vendors.
Before sign-off, revalidate metadata and record the exact selected snapshot.
