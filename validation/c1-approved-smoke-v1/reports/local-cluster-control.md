# Matched local/Cluster title-input control — 2026-10-11

A separate, model-free Arles control was executed locally and on Cluster. Both
used fresh browser contexts, Chromium **153.0.8010.12**, viewport 1280×900,
crop `(240, 229, 800, 480)`, the same mouse action implementation, a 500 ms
button hold, and 750 ms post-action settle. Their recorded action objects are
identical. Both fetched the same Arles SWF:

`4fc8d5516cc44550a23e3ab189faa619e4793b4e36f66924c69cfa4c6b6e1ea8`

The player started at a visually verified fresh title screen. Normal launcher
setup was separate from the three measured inputs. No model API calls were made.

| Input, crop-relative pixels | Local after-frame | Cluster after-frame |
| --- | --- | --- |
| Click (400, 302), hold 500 ms | Title remains | Title remains |
| Click (400, 307), hold 500 ms | Title remains | Title remains |
| Click (400, 322), hold 500 ms | Arles intro text appears | Arles intro text appears |

All six resulting frames were inspected together, not inferred from an initial
screenshot. Both integrity audits passed with three recorded actions and six
before/after hashes each. Local run: `20261011T091201Z-3644b588`. Cluster run:
`20261011T091453Z-eac595ab`, job **41725846**, two CPUs and no GPU allocation.

This establishes matching semantic outcomes for this specific sequence. It
does **not** establish pixel-identical rendering, full local/remote equivalence,
all-game control correctness, or a cause for every model failure. Ambient title
colors differ, and inter-command wall-clock delays are not asserted identical.
In particular, the results do not support attributing these title-click failures
specifically to Cluster. They also do not diagnose a general coordinate offset.

The local navigation initially returned a verification/loading page with HTTP
403, which cleared during an ordinary wait; no verification puzzle was solved
or bypassed. The game resource subsequently loaded with HTTP 200. This is why
the saved frame sequence, not the initial HTTP code alone, is the access evidence.

These controls are not player trials and introduce no extra credited progress
into the benchmark. Original prompts, scores, and trial conditions stay frozen.
