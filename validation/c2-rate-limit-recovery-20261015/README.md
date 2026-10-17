# C2 recovery-only overlay

This overlay reuses the unchanged player runtime from
[`collection-c2-20261015`](../collection-c2-20261015/README.md). It changes only
recovery eligibility for **known rejected HTTP 429 requests** after a live
systemd terminal check. It is not a new player condition or a new funding pool.

The checked recovery permit may retain unknown-cost attempts when every such
attempt is a recorded `RateLimitError`, HTTP 429, `unknown` state, with the full
$0.20 conservative reservation intact. Those holds continue to reduce the
original pool's spendable balance. Nothing marks them free or releases them.
Pending requests, timeouts, unpriced returned responses and other failures do
not qualify. All other source-integrity, exclusive-claim, budget and visual
restoration gates remain mandatory.

Use the scoped [rate-limit continuation entry point](../../scripts/resume_c2_rate_limit.py)
with a valid original approval, explicit resume direction, the original ledger,
and the recorded terminal source. The ordinary
[storage continuation entry point](../../scripts/resume_c2.py) keeps the stricter
frozen-runtime rule. Neither entry point authorizes a fresh independent trial.

The initial DeepSeek/Arles continuation ended after four returned decisions
because the pinned provider rate-limited requests. Its final scene and logs
were audited, the stopped service was verified, and its exclusive recovery
claim was finalized with its terminal artifact hash. Its second continuation
starts at cumulative decision 571 with 429 decisions left. All prior charges
and rejected-request holds stay in the same $100 cell.

Tests: `tests/test_c2_rate_limit_recovery.py` exercises the narrow rejection
exception and proves that other error types, budget gates and claim gates
are not relaxed. These are safety tests, not game-save fidelity evidence.
