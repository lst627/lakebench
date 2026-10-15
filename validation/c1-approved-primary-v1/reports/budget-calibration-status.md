# Action-budget calibration: evidence and limits

Earlier reference inspection, October 11, 2026. Rusty Lake's official walkthrough pages for The Lake,
Arles, and Harvey's Box contain embedded videos, not published primitive-input
counts. The official linked video identities are:

| Game | Official page | Linked YouTube video | Verified input count |
| --- | --- | --- | --- |
| The Lake | https://www.rustylake.com/walkthroughs/cube-escape-the-lake/ | C7Oj4HqIS0E | Not established |
| Arles | https://www.rustylake.com/walkthroughs/cube-escape-arles/ | 4E942y8RdI8 | Not established |
| Harvey's Box | https://www.rustylake.com/walkthroughs/cube-escape-harveys-box/ | 2IOc3wABcGw | Not established |

The page text was accessible. Fetching all three video embeds was throttled, so
an action-by-action review of their video content was not completed. Identifying
an official video does not mean its clicks have been counted. No video or
walkthrough content is redistributed with this source package.

Earlier discussion gave rough planning ranges of 120–200, 180–300, and 150–250
inputs respectively. Those estimates are **not measured reference trajectories,
official counts, lower bounds, or proven optimal solutions** and must not be
used to normalize or rank these results. Numbered paragraphs in third-party
guides are likewise not primitive inputs.

The current 1,000-decision cap is a fixed pilot exploration budget. Retain it
for the existing experiments instead of changing it after seeing outcomes.
Report executed inputs separately from returned decisions, retain genuine model
stops in model results and operational interruptions in the private audit, and do not infer required solve length
from a model's repeated unsuccessful clicks.

A calibrated reference requires a recorded complete playthrough of the exact
browser build through the same action interface, including inventory selections,
navigation, drags, and explicit waits. Verify the accepted ending and count the
recorded primitives. Such a reference is a demonstrated solution length, not
an optimum. Keep reference walkthrough access isolated from measured player
prompts. The owner subsequently approved an eight-game roster and a two-stage
workflow: cheap-model calibration first, then all selected models under the
established controlled protocol. Opus/gpt-astra remain excluded from protocol
tuning and need the final execution gates; game selection is not spending approval.

The table above is a historical reference lookup, not the complete current roster.
No official minimum or measured browser reference count has been established for
the expansion games. Their initial-room controls must not be presented as full
walkthroughs or used to infer solve length.

The model-free Lake reference is planned in `experiments/lake-reference-plan.json`.
It targets a self-contained standard ending with the same crop/input interface,
counts all post-start primitives, and excludes walkthrough access from player
context. Its 300-action manual ceiling is a collection limit, not a proposed
change to the 1,000-decision model budget or a claim about required solve length.
