# V4 rubric review — evaluator-only draft

No rubric in this review is newly frozen or approved. Do not put these criteria,
walkthroughs, or reference-route notes into player prompts or memory.

## Quantitative outputs

Report three separate quantities:

1. **Verified completion:** an independently reviewed accepted ending, never the
   model's `done` claim. Keep the ending identity and decision count to evidence.
2. **Milestone coverage:** `100 × achieved weight / total weight`, with an upper
   endpoint that also includes unresolved weight. Unknown is not zero progress.
3. **Decision-normalized progress AUC:** reward earlier verified achievements
   over the fixed decision ceiling; include invalid outputs and explicit waits.

Report physical inputs, returned decisions, tokens, costs, and stop/retry
dispositions separately. Money reservations are development controls, not scores.
Do not invent an optimal-action ratio before measuring a successful reference.

## Arles v2 proposal

The v1 first painting criterion bundles two restorations and their rewards. The
proposed v2 exposes earlier acquisition and single-painting landmarks, with twenty
equal five-point weights. This measures landmark coverage, not equal difficulty.
It is a new version, not a correction applied retrospectively to old results.

The written reference is AppUnwrapper's April 13, 2016 guide:
https://www.appunwrapper.com/2016/04/13/cube-escape-arles-walkthrough-guide/

Evaluator cross-reference to its numbered paragraphs (not primitive actions):

| Draft landmark IDs | Reference paragraphs |
| --- | --- |
| paintbrush, water_vessel | 5 |
| first_key, hat, absinthe | 3 |
| first_fragment | 2; additional fragments later |
| wine | 9 |
| drink_fragment | 11 |
| first_painting, both_paintings | 12 |
| sunflower_key | 13 |
| knife | 14 |
| palette | 15 |
| black_cube | 16 |
| ear | 18–19 |
| ear_passage | 19–21 |
| revolver | 22 |
| weight_door | 23–25 |
| white_cube | 25 |
| ending | 26 |

The official reference page is:
https://www.rustylake.com/walkthroughs/cube-escape-arles/

Browser milestone and final-ending screenshots remain required. The successful
three-control Arles trace verifies navigation/zoom only; it does not validate
these twenty achievement criteria.

## Other games and calibration

The Lake's v1 rubric is unchanged. Its accepted-ending policy still needs browser
verification, especially the distinction between an explicit ending and a brief
attack/death animation. The written reference includes an alternative ending
whose clue comes from another episode; do not require out-of-episode information
without declaring that condition. Seasons remains a draft: its later seasonal
transitions, sound-related interactions, and final ending are not established by
the initial-room controls.

Official pages:
- https://www.rustylake.com/walkthroughs/cube-escape-the-lake/
- https://www.rustylake.com/walkthroughs/cube-escape-seasons/

The 1,000-decision ceiling remains an uncalibrated, fixed pilot ceiling. Count a
complete, recorded browser reference through the same action interface before
claiming a reference length. Navigation, inventory selections, drags, explicit
waits, mistakes, and recoveries must remain visible. A successful guided route is
demonstrated length, not a proven minimum. Keep its data separate from blind
player trials and report the exact ending and build.
