# Approved external judge smoke test — October 14, 2026

**No new external-judge scores were obtained.** Two requests for the same first
packet were rejected with HTTP 400. This is a transport/compatibility blocker,
not a model-performance result. The remaining seven packets were not sent.

## Attempt and accounting

The owner approved **up to $2 total**, separately from player evaluation.
Selected judge: **Gemini 3.8 Flash**, low reasoning, temperature 1, 16,384
maximum output tokens, standard Google AI Studio route, no fallback or tools.
OpenRouter metadata reported the underlying endpoint as
`google/gemini-3.8-flash-20260902`; the requested API model ID is an alias, not a
guaranteed immutable version. The verified route advertised $0.75/M input/image
tokens and $3.75/M output/reasoning tokens; requests enforced those price ceilings.

- The first request failed with HTTP 400. Its transport did not retain the
  error body. Its **$1.10 reservation remains unresolved**.
- After adding private HTTP-error capture, one **deliberate diagnostic retry**
  used the identical request payload. Its allocation was limited to the remaining
  **$0.90**, not another $2. It also failed; the retained provider response says
  `INVALID_ARGUMENT`, without identifying the particular rejected argument.
- **$0 is settled; $2 is held/unresolved. Actual charges are unknown.** These are
  reservations, not a claim that $2 was charged or that the attempts were free.
- Immediate API-key usage counters were unchanged around the diagnostic. A
  later key-wide check changed, so these aggregates cannot establish either
  request's charge. No hold was released. The activity endpoint excludes the
  current incomplete UTC day; the available browser requires sign-in.
- Both local request processes terminated. No additional request is running,
  no further paid call is authorized while these holds occupy the cap, and no
  player trial or Cluster job was launched. Original logs and ledgers are preserved.

The original ledger retains its historical $2 cap, but that does **not** provide
an additional spendable allocation: the stopped original attempt accounts for
$1.10 and the diagnostic allocation for $0.90 under the same owner authorization.
Do not resume either old policy or reset a ledger to obtain fresh funds.

## Repairs and limitations

- Provider price ceilings and bounded private HTTP-error capture are implemented
  and tested. Errors retain unresolved liabilities; they never receive scores.
- An opt-in `gemini_subset_v1` response-schema adapter now expands references,
  maps constants to enums and simple nullable unions to type arrays, and removes
  string/array-size constraints from the **provider-facing** schema. The original
  strict local verdict validator, rubric, evidence and score requirements remain
  unchanged. The `full` profile remains the default.
- This adapter is a **candidate compatibility repair, not a confirmed fix**.
  Google's documentation describes a supported JSON-schema subset and warns
  that large/deep schemas can be rejected. The actual error was generic, and
  no third inference request was made to test the hypothesis.
- **55 offline tests pass:** 29 judge, 13 metric, 6 spending and 7 rubric tests.
  Passing tests does not establish live compatibility or semantic judge accuracy.

## How to proceed

1. Obtain request-level OpenRouter activity/billing evidence for the two Google
   AI Studio requests starting **October 14, 2026, 22:35:13 and 22:43:20
   Vancouver time** (October 15, 05:35:13 and 05:43:20 UTC), using an authenticated
   Activity view or export.
   Do not infer their costs from unrelated key-wide usage.
2. Reconcile the existing reservations against that evidence. Calculate the
   remaining amount under the **same $2 authorization**; do not increase or reset
   the budget. Preserve the failed transport attempts outside model-result tables.
3. If funds remain, explicitly bind the compatibility profile and implementation
   to a continuation using the same evidence/model/settings, then validate a
   first returned judgment before expanding. No automatic restart is scheduled.
4. Only valid, independently checked labels may enter process diagnostics. The
   earlier in-session pilot and historical outcome scores remain unchanged.

See the [aggregate operational audit](external-judge-smoke-2026-10-14.json).
Raw error bodies, account identifiers, billing snapshots, screenshots and detailed
packets remain private.

Primary implementation references: Google's
[structured-output](https://ai.google.dev/gemini-api/docs/structured-output) and
[media-resolution](https://ai.google.dev/gemini-api/docs/media-resolution)
documentation, and OpenRouter's
[provider routing](https://openrouter.ai/docs/guides/routing/provider-selection)
and [error documentation](https://openrouter.ai/docs/api_reference/errors-and-debugging).
Their capability descriptions are not evidence that our rejected request was valid.
