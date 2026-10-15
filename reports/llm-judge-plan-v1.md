# Hybrid LLM judging — implementation and rollout plan

This is an implementation note, not another rubric. Use **[RUBRICS.md](../RUBRICS.md)**
for the single current dimension table, meanings, calculation methods and code map.

October 14, 2026. This evaluates **existing trajectories**, not new player runs.
It does not change C1, authorize external judge spending, or promote exploratory
data to final controlled comparisons.

## Division of work

| Component | Deterministic checks | LLM judgment |
| --- | --- | --- |
| Evidence integrity | Source ancestry, counters, PNG hashes, immutable packet/rubric bindings | None; a model cannot waive a failed audit |
| Objective bookkeeping | Decisions, executed inputs, rejected replies, recorded costs, selected-window coverage | None |
| Outcome progress | Score reviewed annotations against the current packet rubric only; show unknown-evidence bounds | Propose current milestone/ending observations, with frame evidence; adjudication required |
| Repetition | Find exact-action and identical-image candidates | Decide whether the interaction is genuinely disconfirmed and unjustifiably repeated |
| Process profile | Validate score range, event scope, references and aggregation | Rate interface control, state tracking, clue integration, planning, recovery and verification |
| Reliability | Match event anchors and calculate agreement/disagreement coverage | Independent reviewer/adjudicator checks semantic correctness |

Repeated coordinates are **not** automatically mistakes. Conversely, a semantic
loop can use different coordinates. Rule-based candidate counts therefore remain
separate from LLM-labeled repetitive-error events. “Insight” means observable
clue-consistent behavior, not access to private reasoning or proof of originality.

## Implemented pipeline

1. **Curate the corpus.** An explicit manifest selects finalized, reviewed
   historical model trials. Resumed segments are combined using the existing
   ancestry resolver. Final operational interruptions and manual reference runs
   are rejected from this model-result bundle. Preserve game/prompt/provider
   conditions and expected cumulative counts. Require explicit returned-decision
   provenance and reject overlapping source ancestry under different case aliases.
2. **Audit all evidence before sampling.** Check every before/after image hash,
   cumulative terminal counter and fixed player/environment setting. Current
   reporting uses only the core-five outcome rubric. Optional outcome annotations
   must match its ID/version. Earlier visual observations may support criterion
   review, but earlier numerical scores are never substituted. Unsupported finer
   criteria remain unknown. Archive previous artifacts without reporting their
   percentages as current results.
3. **Build identity-masked packets.** Non-overlapping core windows get a small
   earlier-context prefix. Only numeric actions and bounded public action-purpose
   labels are retained. Model identity, provider labels, costs, persistent memory,
   raw API requests/responses and provider reasoning are not sent to the judge.
   The full provenance mapping stays in the private bundle, not in the prompt.
4. **Judge screenshots and actions.** A fixed system prompt and the six-dimension
   rubric ask for short, evidence-citing JSON judgments. The judge has no tools;
   game text/action labels are untrusted data. All frames are supplied, not just
   the end of the window. API requests use the original PNGs; contact sheets are
   optional reviewer aids and preserve aspect ratio.
5. **Validate the verdict.** Reject wrong case/packet hashes, fabricated frames,
   scores outside 0–4, context-only anchors, duplicate opportunity keys and
   individually classified inputs lacking their before/after evidence. N/A or
   missing context is not converted to zero or perfect performance. Validation
   checks structure/provenance, not the semantic truth of a plausible rationale.
6. **Aggregate without overclaiming.** Average within puzzle groups, then across
   scorable groups per dimension. Show opportunity counts, label coverage,
   unobservable dimensions and selection scope. No primary combined process
   scalar is produced. Sampled/targeted scores are diagnostics, not whole-run
   population estimates. Local non-ending frames do not prove the entire run
   never completed elsewhere.
7. **Adjudicate separately.** LLM outcome suggestions remain unverified and do
   not automatically become outcome scores. All new process labels remain pending
   independent adjudication. Comparing reviewer scores uses matching
   case/dimension/anchor keys and reports unmatched opportunity detection too;
   weighted kappa is null when undefined, not spuriously perfect.

Code: `lakebench/judge_evidence.py`, `lakebench/judge_contract.py`,
`lakebench/judge.py`, `lakebench/judge_api.py`.

## Applied current-rubric comparison

The [source manifest](../experiments/current-rubric-comparison-v1.json) selects:

- DeepSeek / The Lake: 1,000 returned decisions and executed inputs.
- DeepSeek / Arles: 499 original + 501 recovered decisions, one cumulative
  1,000-decision trajectory, not two independent trials.
- Qwen3.8-27B / Arles: 167 decisions and 166 inputs, ending in a false completion
  claim. The Qwen Lake cell is missing eligible terminal evidence and is not
  scored from an infrastructure-interrupted prefix.

These low-reasoning retrospective cohorts have different efficiency-prompt
settings: false for DeepSeek, true for Qwen. They are evaluator-development data,
not a controlled ranking. The paired target is the same two models on Lake and
Arles, with three of four eligible cells currently available.

All **2,167 decisions and 4,334 before/after hashes** were audited. New-rubric
annotations use criterion-relevant visual-review observations and explicit spot
checks, not a second independent full review. Four DeepSeek Arles criteria remain
unknown. Neither player has a verified ending in these available runs.

Three seeded random windows and one targeted diagnostic window were prepared
per run: **twelve packets**. Core size is eight except the seven-decision Qwen
terminal window; each has two earlier context decisions. Targeted windows are
labeled and are not a representative random sample.

Eight DeepSeek process reviews were reused after exact packet-digest checks;
four Qwen windows received new in-session review. Coverage is **32/1,000** for
each DeepSeek run and **31/167** for Qwen. Reviews are **not blinded**, not
independent gold labels, and not reliability validation. This comparison makes
no new external judge calls and does not release earlier campaign liabilities.

See [current tables](current-rubric-comparison-2026-10-14.md) and the
[aggregate output](current-rubric-comparison-2026-10-14.json). Raw screenshots, private
packets, detailed judgments and player reasoning are not published here.

## Reproduction

From the repository checkout, with the private evidence workspace available:

```bash
python -m lakebench.judge prepare \
  --manifest experiments/current-rubric-comparison-v1.json \
  --workspace /path/to/private/workspace \
  --output /path/to/new/private/judge-bundle \
  --window-size 8 --context 2 --sample-windows 3 --seed 20261014

python -m lakebench.judge import-review \
  --bundle /path/to/private/judge-bundle \
  --verdict /path/to/evidence-bound-verdict.json \
  --reviewer reviewer-name --method interactive_llm --blinding not_blinded

python -m lakebench.judge report \
  --bundle /path/to/private/judge-bundle --reviewer reviewer-name \
  --output /path/to/new/aggregate-report.json

python -m lakebench.judge agreement \
  --bundle /path/to/private/judge-bundle --first reviewer-a --second reviewer-b \
  --output /path/to/new/agreement.json
```

`prepare --full` prepares all non-overlapping core windows instead of a sample.
For the three selected traces at size 8, full coverage is **271 packets**.
This
is a request-count plan, **not a dollar-cost estimate**; cost depends on the
approved vision model/provider and its current image/token pricing.

The optional contact-sheet script requires Pillow in the chosen Python runtime;
the evidence packer, judge contract and API runner do not add that dependency.
Use `--first-decision`/`--last-decision` to keep reviewer pages legible, and inspect
original-resolution frames whenever text/item identity is ambiguous.

## External judge API gate and accounting

The existing C1 player ledger and paid-player client lock are unchanged. The
new judge transport is separate and will not issue requests until an actual
owner-approved record is supplied. Start from the
[unapproved template](../experiments/judge-api-approval.template.json), not a
fabricated approval. Obtain the exact evidence/code bindings with:

```bash
python -m lakebench.judge api-info --bundle /path/to/private/judge-bundle

python -m lakebench.judge api-run \
  --bundle /path/to/private/judge-bundle \
  --approval /path/to/owner-approved-judge-policy.json \
  --env-file /path/to/authorized/env-file
```

Before approval, pin a **vision-capable, structured-output-capable model and
provider**, review current capabilities/prices, and agree a judge-only cap,
conservative per-request reservation, packet allowlist and call/token/image
limits. No model/provider is silently chosen or substituted. A small smoke
batch should precede full-trajectory judging.

The owner subsequently approved a $2 smoke test; see its
[current transport/accounting handoff](external-judge-smoke-2026-10-14.md).
It returned no valid external judgments, and its unresolved holds block more
calls until request-level reconciliation. This does not invalidate or replace
the earlier in-session pilot.

Optional `provider_max_price` sets prompt/completion USD-per-million routing
ceilings. `schema_profile` defaults to `full`; the opt-in `gemini_subset_v1`
adapter changes only provider-facing schema representation, not strict local
validation. That adapter is offline-tested but not live-validated. HTTP errors
now retain bounded private diagnostic bodies without automatically releasing
their cost reservations.

- Approval binds the absolute bundle path, manifest digest and implementation
  digest. Changes fail closed. It cannot silently reset the same ledger's cap.
- A separate SQLite judge ledger reserves cost before each request. Existing C1
  allocations are not borrowed. Settled charges and held/unresolved liabilities
  are reported separately.
- No automatic retry, provider fallback, web tool, response-healing plugin or
  credential-bearing redirect is used. Unknown calls retain reservations.
- An unpriced response stops further calls. A malformed/truncated/refused
  judgment gets no score; known actual cost is still retained. An observed cost
  above reservation is recorded and halts the ledger.
- Cached, validated and settled responses can be reused without paying again.
  Unknown or invalid responses are not silently resubmitted.
- Conservative reservations are **not a provider-side billing guarantee**.
  A genuinely hard billing limit also needs an appropriately configured provider
  key/account limit; this implementation does not modify account permissions.
- This version supports one fixed API-judge policy per bundle. A second API
  model or deliberate repeat needs an explicitly authorized separate campaign;
  do not reset the first ledger or overwrite its judgments. Human/other approved
  reviews may be imported under distinct reviewer IDs for comparison.

## Next validation steps

1. Independently review the pilot's positive/negative/ambiguous examples. Fix
   opportunity eligibility and anchor definitions before using agreement as a
   quality gate. The in-session reviewer is not an independent gold standard.
2. Run an owner-approved, identity-masked external judge smoke batch on the same
   packets. Inspect semantic false positives, especially state assumptions,
   legitimate retries, inferred insight and outcome suggestions. Include adverse
   instruction-like text as a separate judge-robustness test; schema tests alone
   do not prove an LLM resists prompt injection.
3. Measure reviewer agreement, detection disagreements and missing-context rates.
   Select gold examples/acceptance targets before evaluating a held-out subset.
   Do not cherry-pick only easy successful UI operations or only flagged failures.
4. After that validation and budget approval, judge the full existing traces.
   Add targeted earlier clue context when necessary, retaining packet versions
   and avoiding duplicate core credit. Final milestone scores require adjudicated
   criteria/evidence, not automatic migration from coarse old negative labels.
5. Expand to other audited 1,000-decision trajectories and then the five-game
   controlled study. Keep older prompt/provider cohorts separate. New player
   runs, expensive models and changed evaluation conditions retain their own gates.

## Verified implementation checks (October 14, 2026)

- **62 offline tests passed:** 31 judge tests, 13 metric tests,
  6 spending tests, 7 five-game rubric-structure tests and 5 current-comparison tests. API transport tests
  use synthetic responses, not paid requests.
- The packer checks all **2,167 returned decisions and 4,334 image hashes**,
  including current annotation identities and recovery settings. Reused DeepSeek
  packet digests match the original eight exactly.
- The current public aggregate derives from twelve private process reviews and
  current-rubric outcome annotations; missing criteria are explicit, not zeros.
- This current-comparison bundle has no external judge ledger or receipts. The
  preceding separate smoke campaign still has unresolved liabilities. These
  checks establish implementation/provenance consistency, not semantic judge
  accuracy, live provider compatibility, or independent reviewer agreement.

## Design references

The primary paper *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*
(arXiv:2306.05685) documents judge biases and limitations; it does not validate
our game-specific scoring scheme. The implementation follows OpenRouter's
official image-input, structured-output and usage-accounting documentation.
Structured output constrains format, **not judgment correctness**.
