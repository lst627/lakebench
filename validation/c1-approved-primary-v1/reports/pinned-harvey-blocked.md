# DeepSeek FP8 / Harvey's Box: model-reported blocked

The transport-qualified v3 run used `deepseek/deepseek-v4.1-flash`, low reasoning,
and the explicitly requested `deepinfra/fp8` endpoint, with fallbacks disabled.
It ended at **214 returned decisions / 213 executed actions**, with no rejected
arguments and **$0.099808436** in returned usage cost. The cap was 1,000 decisions;
the model stopped early with `blocked` rather than exhausting that cap.

All 214 recorded after-frames show only the title or settings screens. The model
repeatedly attempted to activate PLAY and eventually claimed the launcher did
not work. **That claim is not an independently verified infrastructure diagnosis.**
The earlier auto-routed Harvey trace reached the interior and collected a paper
fragment. Nonintuitive hit targets, grounding errors, or other interaction issues
must not be conflated with a demonstrated server outage.

The predeclared milestone score is **0/100**, completion is not verified, and the
outcome is a model-reported blocked early stop. The audit passed: 214 responses,
214 request records, and 428 before/after hashes agree with the counters. The
review is assistant-assisted, not independent human labeling.

This trace is retained as-is. It is not resumed after telling the player where
to click, and it is not relabeled as a completed 1,000-decision playthrough.
Further accessibility checks must be separate from the measured run.

Private artifact identity: `deepseek-harveys-box-v3-fp8 / 20261011T023802Z-d89e9951`.
