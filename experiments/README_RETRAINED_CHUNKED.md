# `retrained_chunked` harness

The current registration name is `retrained_chunked`. Its implementation is
[`retrained_chunked.py`](retrained_chunked.py); call
`experiments.retrained_chunked.install()` before `lakebench.cli.main` in the
same process.

This is a rename of the user-provided `m4_retained_chunked` experimental
harness. It keeps the Paradigm 3 system prompt and action schema, cuts retained
history from 36 turns to 18 at a boundary, and strips historical screenshots
in batches from more than 7 committed images down to 2. The current screenshot
is sent separately. The rename does not change those thresholds or the
context-management algorithm.

The [December 10 Astra smoke record](retrained-chunked-astra-smoke-2026-12-10.md)
used the original `m4_retained_chunked` registration. Saved run configs and
frozen experiment records keep that original identifier for provenance.
