# Astra `retrained_chunked` smoke, 2026-12-10

Purpose: calibration of the user-supplied harness on The Lake and Arles, separate from existing Paradigm 3 and C2 comparison cells. The supplied README reports MiniMax results, not Astra evidence.

Current code: `experiments/retrained_chunked.py`, installed via `experiments.retrained_chunked.install()` in the same process as `lakebench.cli.main`. The December 10 smoke used the original `m4_retained_chunked` registration copied byte-for-byte from `/home/sitingli/Downloads/m4_retained_chunked.py`. The later rename changes the registration and file name, not the context-management behavior or the recorded run.

Protocol: Astra `openai/gpt-6-astra`, provider `openai`, effort `low`; first playable scene, 1280x900 viewport, 800x480 crop, explicit JSON action schema, efficiency instruction and visible decision budget, invalid-action feedback, retained reasoning and history, default chunked thresholds 36/18 turns and 7/2 committed images. Each smoke is capped at 40 returned decisions, 15 minutes, and $3 OpenRouter reported spend. Setup actions excluded; no puzzle hints.

Authority: the user requested trying this harness for Astra on LakeBench games in this task. These are small calibration trials, not new full-length comparisons. Current project budget context from the December 8 note is $1,484.7429235 settled charges under a $1,700 cap plus two reserved $1 liabilities; these trials have their own $3 per-game guards.

Existing evidence: the Nov 19 Paradigm 3 Astra Lake smoke reached 12 decisions/12 inputs at $0.181397. No matching retained-chunked Astra live runs found in the local repository. Process inspection found no active LakeBench workers.

Preflight: 100-turn synthetic check passed (first request byte-equivalent to Paradigm 3; image batch trims, 36-to-18 turn cut, and checkpoint serialization checked).

Results: The Lake completed 40 returned decisions / 40 executed inputs, 0 invalid actions, action-budget stop, OpenRouter reported $0.8591655, 203167 input tokens and 2606 output tokens. Live request manifests show 8 images on decision 8 and 3 on decision 9; committed-history items fell from 78 on decision 36 to 43 on decision 37. This is a smoke, not a full-game outcome.

Arles was started locally, then the user requested an immediate stop and Klone CPU for future work. The local process was sent SIGINT then SIGTERM and confirmed absent. Its last progress file reports 1 returned decision / 1 executed input and $0.020955; no summary.json was written. Treat this as interrupted operational evidence, not a game result. No Klone run was started.
