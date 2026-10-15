# Pinned DeepSeek v3 pilot review

All three runs used low reasoning with `deepseek/deepseek-v4.1-flash`, pinned
`deepinfra/fp8`, baseline notes condition (no efficiency prompt), and a
1,000-returned-decision ceiling. Exact settings and model metadata are in the
versioned experiment files. There is only one trajectory per game in this
condition; these are not variance or success-rate estimates.

| Game | Decisions / inputs | Milestone score | Outcome | Returned cost |
| --- | --- | --- | --- | --- |
| The Lake | 1000 / 1000 | 5/100 | Full decision budget, no verified completion | $0.409616 |
| Arles | 499 / 499 | 0/100 at interruption | Provider HTTP 502 | $0.243348 |
| Harvey's Box | 214 / 213 | 0/100 | Model reported blocked | $0.099808 |

The integrity audits passed for all three. The newly exported Lake and Arles
traces have 2,000 and 998 verified before/after image hashes, respectively, and
1,000 and 499 matching recorded requests. Integrity does not itself establish
semantic scoring accuracy. Review is assistant-assisted, not independent human
labeling. All after-frames were inspected in consecutive contact sheets, with
full-resolution checks for the Lake wall-key reward and terminal frames.

## The Lake

The wall-recess key is verified in the full-resolution after-frame at decision
809. Its first acquisition time is not asserted as exact. No other predeclared
milestone was met: placing the rod alone does not complete fishing setup. The
trajectory repeatedly revisits the empty cutting board, initial cabinets, and
window; no fish/shrimp retrieval or later puzzle transition appears. The final
frame is still the fishing view, with the hook separate in inventory.

Normalized progress AUC is bounded by 0.96–5.00 percent because the exact first
achievement time is not claimed. The final cumulative milestone score is 5/100,
not 5 percent of an optimal solution. Menu/intro revisits occur; they are not
credited as endings or treated as fresh independent trials.

## Arles

The trace spends its first 102 decisions at the title/settings screens, then
reaches the intro and initial room. It collects and places some painting pieces
and obtains other early inventory items, but neither fragmented painting is
fully restored and the combined painting milestone is not met. No later rubric
transition appears before the provider error. Its 0/100 is an interrupted-prefix
score, not a hypothetical score after 1,000 decisions and not a claim of zero
interaction progress.

## Harvey's Box and comparison limits

See `pinned-harvey-blocked.md` for the separate reviewed early stop and
`batch-status-2026-10-11.md` for the independent successful launch control.
These results do not establish that Cluster input is broken. They also do not
establish a model ranking against Qwen. Its preempted trajectory has since been
preserved and reviewed separately in `preempted-review.md`; it remains an
interrupted prefix, not a matched full-budget completion.

The coarse pilot rubrics intentionally reward puzzle transitions rather than
every inventory pickup. Do not change their weights after viewing these results.
A future finer-grained rubric must receive a new version and be reported as a
separate analysis.
