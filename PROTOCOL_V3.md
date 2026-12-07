# Explicit JSON contract pilot, protocol v3 (historical)

> Historical record of the v3 pilot conditions. This is not the current
> registered rollout contract; see [README.md](README.md) and
> [CLUSTER.md](CLUSTER.md) for current launch guidance.

V2 DeepSeek runs stopped at 24–35 returned decisions with incomplete responses.
Two recorded outputs contained long whitespace tails after a partial action;
another used almost its entire 4,096-token allowance for reasoning. Qwen's v2
run stopped after two executed inputs because its upstream provider rate-limited
the request. These outcomes remain in the record and are not renamed as v3.

V3 keeps v2's rejection handling and 1,000-decision limit, but adds a generic
model-visible JSON action schema and a format-only `wait` example. It explicitly
requires every field, including memory, and reiterates pixel—not normalized—
coordinates. No puzzle solutions, target click positions, or rubric content are
added. The original prompt remains available when the flag is absent.

The per-response output allowance became 16,384 tokens for all models in this
pilot. This is a joint contract
and output-allowance change, not a controlled estimate of either component's
individual effect. Compare v3 models under v3 settings; do not pool protocol
versions or claim that a format fix demonstrates better puzzle reasoning.

DeepSeek's JSON guidance recommends explicit JSON wording, an example, and enough
output allowance. This motivated the generic contract diagnostic, not a guarantee
that it cures every incomplete response. The three saved-failure diagnostics with
the explicit contract returned complete, in-bounds actions; they executed no game
inputs and are excluded from measured trial counts.

V3 also enables `--token-limit-feedback`: only an explicitly reported
`max_output_tokens` truncation becomes a rejected no-op decision with compact-JSON
feedback. It consumes the budget and its returned usage is logged. No partial
JSON is repaired or executed. Refusals, content-filter stops, other/unknown
incomplete reasons, and transport failures still terminate. This is not an
unbounded retry of the same request.

References:
- https://api-docs.deepseek.com/guides/json_mode/
- https://api-docs.deepseek.com/api/create-chat-completion/

CLI: add `--explicit-action-schema --invalid-action-policy feedback --token-limit-feedback
--max-output-tokens 16384`. On Cluster, set `LAKEBENCH_EXPLICIT_SCHEMA=1` and
`LAKEBENCH_MAX_OUTPUT_TOKENS=16384` and `LAKEBENCH_TOKEN_LIMIT_FEEDBACK=1` in the submission environment, and choose the
launcher’s `feedback` policy. These settings appear in each run's configuration.

## Transport-qualified variants

Default OpenRouter routing can mix providers and quantizations. The auto-routed
Arles v3 terminal response was traced to an OpenInference FP4 provider error,
not a refusal. A transport-qualified variant may opt into `--provider-only`:
this restricts requests to a declared endpoint, disables fallback, and requires
advertised parameter support. Such a variant is labeled separately, never
silently mixed into or resumed from an unpinned trajectory. Provider pinning is
not a claim that the model always returns correct actions.
