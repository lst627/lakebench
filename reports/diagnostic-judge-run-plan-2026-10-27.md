# Diagnostic judge run plan (Lake-only)

## Scope (revised)
- 14 collected Lake episodes, excluding all office episodes.
- 1,214 returned decisions, 159 8-decision windows (ceil).
- Full six-dimension process judging: interface_control, state_tracking, clue_integration,
  exploration_planning, error_recovery, verification_stopping.

## Read-only guarantees
- Do not alter any trial directory, steps.jsonl, summary.json, checkpoint.json, or detector file.
- Judge bundle is a separate versioned output directory.

## Evidence adaptation
- Diagnostic trial schema: summary.json assignment + phase, checkpoint.json, steps.jsonl with
  before/after PNGs and shas, setup/*, requests/*/responses.
- Full-game prepare() expects config.json/status/artifact_root; write diagnostic-only packager.
- Keep model identity withheld from the judge; keep condition label as untrusted data, not a score hint.
- No ending rubric (core-five milestones absent for local checkpoints). Judge contract for this run
  uses the same six dimensions but an empty outcome/milestone list, so paid calls validate.

## Judge identity/pricing
- OpenRouter endpoint via existing api.env. Confirm model catalog just now: google/gemini-3.8-flash.
- Existing prior route: input <= $0.75/M, output <= $3.75/M; low reasoning, JSON schema, 16,384 output tokens.
- Re-check live endpoints at approval binding; pin returned model identity.

## Budget estimate (Lake-only)
- 159 windows; prior Lake C2 empirical rate ~$9.76 / 250 windows = ~$0.039/window.
- Expected ~$6.20; cap $12 judge-only; max_request reservation $0.20.
- Stop on unpriced/halted/unexpected identity; preserve receipts and ledger.

## Authorization
- User: "use the openrouter key for all API calls, and do it" then "do not use the ones for office".
- No player/gameplay calls.
