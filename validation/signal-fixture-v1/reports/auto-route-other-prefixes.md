# Other auto-routed v3 prefixes

These are retained **interrupted prefixes**, not completed 1,000-decision scores.
Both final API responses had status `failed`; neither is treated as a verified
game ending or a voluntary completion claim.

| Trial | Returned decisions | Executed actions | Rejected | Recorded cost | Milestone score at stop |
| --- | ---: | ---: | ---: | ---: | ---: |
| DeepSeek V4.1 Flash — Harvey's Box | 66 | 63 | 2 | $0.044107954 | 0/100 |
| Qwen 3.8 Flash — The Lake | 83 | 74 | 8 | $0.057793472 | 0/100 |

## Observations

Harvey's Box reached its actual interior, navigated among the fish/glass, fruit,
and paper views, and acquired a paper/tape fragment. The music sheet remained
partial and no declared puzzle transition was completed. This verifies basic
navigation and inventory interaction, not the full game or timed ending.

Qwen entered the Lake cabin, opened the drawer, and collected the knife. It then
repeatedly interacted with the cutting table/drawer. No fishing or later puzzle
transition was observed. A zero binary-milestone score is not a claim that no
interaction or item collection occurred.

All after-frames were reviewed in contact sheets, with full-resolution checks of
the collection and final views. Review was assistant-assisted, not independent
human labeling. Artifact audits passed: 132 images/66 requests for Harvey's Box,
and 166 images/83 requests for Qwen. The annotations retain per-criterion rationale.

These prefixes must remain outside the full-budget ranking. Their observations
cannot establish what the models would do with the remaining budget. Qwen 3.8
27B, if evaluated, is a separate model/transport condition—not a relabeling of
the Flash result.
