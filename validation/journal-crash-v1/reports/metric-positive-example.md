# Positive-evidence metric check on a historical trajectory

To test the scorer on real nonzero progress, selected frames from the earlier
Astra max-reasoning Lake trajectory were reviewed. The reviewed evidence verifies
fishing setup, shrimp acquisition/processing, cabinet supplies, fish, coin, apple,
gem, tree growth, and placement of apple/coin/gem.

The scorer returns a **verified lower bound of 62/100** by the selected frame at
action 489. Unreviewed criteria remain unknown, giving an upper bound of 100.
The first-achievement times were not claimed to be exact. This is a positive-
evidence sanity check, **not a fully reviewed final score or a controlled v3
comparison**. `review_complete` is false, so the result-table builder refuses to
publish it as a final reviewed row.

The rubric was created after this historical run. The historical prompt,
reasoning level, output allowance, and control protocol differ from current v3
trials. Do not use this check as evidence of a causal model ranking.

Private artifacts: `max-1000-complete-replay/metric-positive-example.json` and
`metrics-positive-example.json`. The source-only release excludes the screenshots
and raw trajectory.
