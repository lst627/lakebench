# Reviewed Slurm-interrupted Lake prefixes

Qwen 3.8 27B / pinned DeepInfra BF16 returned 938 decisions, executing 932 inputs
and rejecting six. Auto-routed DeepSeek V4.1 Flash returned 479 decisions,
executing 465 inputs and rejecting 14. Both declared a 1,000-decision budget;
Slurm preemption/requeue and the deliberate exit-75 restart guard ended them.
Neither declared a gameplay block or exhausted its budget.

Both prefixes score **0/100** under the frozen Lake v1 rubric. All 938 and 479
after-frames were visually reviewed in consecutive contact sheets. Qwen's final
recorded frame was also inspected at full resolution. The traces stay in the
initial cabin, with repeated window, cupboard, drawer, and note interactions.
Qwen placed the rod, but neither trace completes the fishing assembly or any
other rewarded puzzle transition. No ending is verified. The score does not
mean that no inventory item was acquired, nor predict what later actions would do.

The private exports include explicit scheduler observations in `interruption.json`.
The original stale `progress.json`, checkpoint, and trajectory records are not
rewritten into fabricated terminal summaries. Qwen's audit verified 1,876 image
hashes and 938 request records; DeepSeek's verified 958 hashes and 479 requests.
Both disclose older checkpoint counters as warnings. These warnings prevent
assuming that stored browser state represents the final recorded action.

Review is assistant-assisted, not independent human labeling. Returned costs
were $1.1691682500 and $0.3614764125, respectively. Scoring uses the recorded
prefix and does not invent the missing 62 or 521 decisions. No recovery segment
has been started or silently joined. Any future restoration must have separate
lineage and visual state verification before further player calls.
