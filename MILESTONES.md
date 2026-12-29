# Milestone criteria and detectors

Authoritative list of every defined milestone, including unsupported ones, what
each means, and **how it can be detected**. Milestones are not one detector: each needs
the signal that actually exists for it. Human-readable companion to the machine
rubrics under [`rubrics/core-five-v1-draft/`](rubrics/core-five-v1-draft/) and the
detector specs `outcome-judge-<game>.json`.

- Criteria/weights: the per-game rubric files. Current deterministic scoring:
  [`outcome_judge.py`](lakebench/outcome_judge.py). The annotation-based
  [`metrics.py`](lakebench/metrics.py) path is historical.
- What is scored and why: [`RUBRICS.md`](RUBRICS.md).

## How the milestones were selected

The milestone lists were derived from the **guided reference playthroughs** and the
**published walkthroughs**, not by dividing the game into equal-length segments.
Each list enumerates the game's **required functional transitions** — every item
that must be acquired, every mechanism that must be operated, each puzzle reward,
and the accepted ending — at the granularity of one visible state change. Equal
milestone weights (all 1) are a transparent coverage convention, not a claim that
the steps are equally hard or equally long. Optional clue panels and alternate
routes are excluded or credited equivalently; see `RUBRICS.md` and
`reports/core-evaluation-rubrics-v1-draft.md`.

## Detector signal types

| Signal | Meaning | How it is read |
| --- | --- | --- |
| **label** | The game prints an item/action name when the player acts. | OCR of the label band, exact-token match. |
| **text** | A whole-frame phrase that appears only at a specific moment. | OCR of the whole frame, exact-phrase match. |
| **visual** | A visible state change with no printed text. | Pixel predicate (region + threshold vs a reference frame). |

A milestone is `achieved` only when its signal is seen in a hash-verified
after-frame; `not_achieved` if the signal never appears across the run.

The **Status** column has three values, and says only whether the milestone is
scorable — the **Signal** column already tells you which mechanism it uses:

| Status | Meaning |
| --- | --- |
| `ready` | The detector is implemented and validated; the judge returns `achieved` / `not_achieved`. |
| `not built` | No detector yet; reported `unsupported`, never counted as zero. |
| `unsupported` | No usable signal exists for this milestone; reported `unsupported`, never counted as zero. |

## Validation status

The outcome judge is implemented for all five games
(`lakebench/outcome_judge.py`, specs `outcome-judge-<game>.json`) and runs
deterministically over hash-verified after-frames. End-to-end validation so far:

| Game | Reference check | Result |
| --- | --- | --- |
| The Lake | opus-c3 (hand-verified) | `shrimp_processed` fires at the verified frame |
| The Lake | Historical P0+ Qwen x5 (Cluster, 2026-11-08) | **0 of 15** for all five then-tested harnesses (15 of 15 supported); these are not the current three selectable harnesses |
| The Lake | full reference lineage (4 segments) | **15 of 15** supported and achieved; all 4 visual detectors fire at the milestone frames |
| Arles | full reference | **14 of 14** supported achieved; all 6 visual detectors fire at the milestone frames |
| Arles | 8 same-game held-out runs (3,758 frames) | 0 false fires on all 6 visual detectors; same-game runs reach 1-2 of the 14 scored |
| The Mill | full two-segment reference | detects `milk_obtained`, `wool_obtained`, `duck_obtained`, `white_cube`; the separate `black_cube_activated` visual detector is ready, while `black_cube` acquisition remains unsupported because its printed label is ambiguous |
| Theatre / Seasons | per-game specs are present; no reference validation report is included in this checkout | validation evidence not reported here |

The reports under `reports/outcome-judge/` document the completed reference and
held-out checks available in this checkout. Absence of a report is not evidence
that an unlisted detector has passed validation.

Label milestones use OCR and exact-token matching. An `after_step` window can
disambiguate an earlier appearance of the same word, but The Mill's two cubes
share the printed `cube` label and are not distinguished by that signal. Every
visual milestone for The Lake (4) and Arles (6) is ready; The Mill has five
ready visual milestones, while its remaining unbuilt visuals are reported as
`unsupported`, never as zero. Two Arles label milestones are also unsupported
because their printed text is not unique to the object.

**Stride must be 1 for label milestones.** The game prints each item label for
about one frame (verified: `fishing rod` at step 9, `wire` at step 10, nothing at
11). Sampling every 3rd frame missed almost every label — a stride-3 pass reported
0–1 of 13 supported milestones on Qwen runs where the models had plainly collected
items. Run the judge at **stride 1** (≈17 min per 1,000-frame run, OCR-bound); use
a coarser stride only for a rough smoke test, never for a reported score.

## The Lake (15 milestones)

| # | Milestone | Criterion | Signal | Detector | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | `fishing_rig` | The rod, line and hook form a usable fishing rig. | visual | line end x490,y340 60x50; first fire at the hook attachment (ref @22); 0 fires in the five P0+ harness cells | ready |
| 2 | `wall_key` | The key hidden in the wall is visibly recovered. | label | `key` | ready |
| 3 | `shrimp_caught` | Fishing produces a shrimp that is collected. | label | `shrimp` | ready |
| 4 | `shrimp_processed` | Processing the shrimp exposes its usable puzzle reward; an unchanged shrimp is insufficient. | visual | cut-shrimp board region x313,y108 88×55; reference @46; threshold 8; checked against retained/Astra/Opus positives and DeepSeek/Qwen negatives | ready |
| 5 | `cabinet_supplies` | The cabinet supplies needed for further fishing, including magnet and worm, are obtained. | label | `magnet` | ready |
| 6 | `mold_obtained` | Mold is recovered from the glass cabinet. | label | `mold` | ready |
| 7 | `fish_caught` | A fish is successfully caught and collected. | label | `fish` | ready |
| 8 | `coin_obtained` | The coin is collected from its cabinet location. | label | `coin` | ready |
| 9 | `shell_obtained` | The shell is retrieved and collected. | label | `shell` | ready |
| 10 | `tree_grown` | The processed fish leads to the usable tree state. | visual | canopy x100,y0 240x280; grown <=1.1 vs >=27 elsewhere; ref @93-97; also fires on opus, which really did grow the tree | ready |
| 11 | `apple_obtained` | The retrieved body's apple is collected. | label | `apple` | ready |
| 12 | `eye_obtained` | The wall eye is collected. | label | `eye` | ready |
| 13 | `ending_gem` | A gem for a legitimate ending route is obtained from a safe. | label | `gem` | ready |
| 14 | `tree_objects_installed` | Apple, coin, shell, eye and the route's gem are all installed on the tree. | visual | pentagon crossing x250,y180 120x120; installed 0.0 vs >=50; ref @31; 0 fires in astra/opus | ready |
| 15 | `ending` | An accepted explicit whole-game ending is visibly reached. | text | `playing` | ready |

## Arles (16 milestones)

| # | Milestone | Criterion | Signal | Detector | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | `first_fragment` | At least one required painting fragment is collected. | label | `painting piece`; the literal `fragment` never prints | ready |
| 2 | `drink_fragment` | The drink transformation produces its collectible fragment. | label | prints the same `painting piece` label as any other fragment; in recorded runs the second occurrence is sometimes an unrelated portrait fragment | unsupported |
| 3 | `first_painting_restored` | Either fragmented painting is fully reassembled. | visual | v1.0.1 checks left and right portrait regions independently; either one complete; refs @114/@154 | ready |
| 4 | `both_paintings_restored` | Both fragmented paintings are fully reassembled; this credits completing the second one. | visual | v1.0.1 requires both left and right portrait regions complete in the same frame, in either order | ready |
| 5 | `sunflower_key` | The sunflower puzzle yields its key. | label | prints `key`/`small key`, identical to the floor key collected much earlier; the label cannot say which key | unsupported |
| 6 | `knife_obtained` | The knife is acquired. | label | `knife` | ready |
| 7 | `palette_obtained` | The visitor's palette is acquired. | label | `palette` | ready |
| 8 | `painting_tools_ready` | The paintbrush and water vessel are both acquired. | label | `brush` | ready |
| 9 | `black_cube` | The black cube is acquired after the relevant painting task. | label | `bldck cube` after step 415; excludes the sugar cube | ready |
| 10 | `ear_obtained` | The ear is obtained for the alternate-space sequence. | label | `edr` after step 185; the game's ear label OCRs as `edr 0` | ready |
| 11 | `ear_passage` | The ear-and-drinks passage is entered, not merely prepared. | visual | dark red halo x650,y40 100x80; fires 212-218 only; ref @212; 0 fires in astra/opus | ready |
| 12 | `revolver_obtained` | The revolver is acquired. | visual | inventory icon x700,y110 90x90 (the game's label 'gun' is unreadable on the near-black frame); ref @216; 0 fires in astra/opus | ready |
| 13 | `weight_door` | The weight-symbol door is opened and traversed. | visual | opened black door x480,y140 80x80; fires 241 only; ref @241; 0 fires in astra/opus | ready |
| 14 | `white_cube` | The white cube is acquired. | label | `white cube` after step 240 | ready |
| 15 | `exit_cubes_installed` | Both cubes are installed at the exit mechanism. | visual | exit slots x520,y160 40x40; fires 425 only; ref @425; 0 fires in astra/opus | ready |
| 16 | `ending` | The explicit episode-ending screen is reached after exiting. | text | `thank you for playing`; `rusty lake` also appears on the launch menu | ready |

## The Mill (21 milestones)

| # | Milestone | Criterion | Signal | Detector | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | `stove_lit` | Fuel is ignited and the stove is usable. | **visual** | reference-frame region and threshold in the outcome spec | ready |
| 2 | `cabinet_open` | The woman's cabinet is unlocked and opened. | **visual** | reference-frame region and threshold in the outcome spec | ready |
| 3 | `gold_tooth` | The teeth puzzle produces the gold tooth. | label | `tooth` | ready |
| 4 | `attic_access` | The cast key unlocks access to the attic. | **visual** | visual: attic entered | not built |
| 5 | `call_sequence` | The completed telephone/television sequence activates the clock-related story state. | **visual** | visual: clock hands set | not built |
| 6 | `basement_access` | The coded basement entrance is opened and traversed. | **visual** | reference-frame region and threshold in the outcome spec | ready |
| 7 | `grass_harvested` | The treated plant grows usable grass that is harvested. | label | `grass` | ready |
| 8 | `milk_obtained` | The cow sequence produces a collected pan of milk. | label | `milk` | ready |
| 9 | `wool_obtained` | Hair is spun into collected wool. | label | `wool` | ready |
| 10 | `duck_obtained` | The duck consumes the required plants and is collected in its fat state. | label | `duck` | ready |
| 11 | `clock_woman_released` | The clock opens and the woman is released. | **visual** | visual: woman freed | not built |
| 12 | `woman_positioned` | The woman reaches the extractor and is correctly seated in it. | **visual** | visual: seated in extractor | not built |
| 13 | `oven_glove` | The knitting and warm-milk exchange yields an oven glove. | label | `glove` | ready |
| 14 | `fishing_net` | The cooked-duck exchange yields the net. | label | `net` | ready |
| 15 | `strong_rope` | The cooked-fish exchange yields the strong rope. | label | `rope` | ready |
| 16 | `extractor_powered` | Rope connection and the rain/power sequence make extraction operational. | **visual** | visual: extractor running | not built |
| 17 | `white_cube` | The first memory-matching task yields the white cube. | label | `cube` | ready |
| 18 | `white_cube_activated` | The basement mechanism processes the white cube and changes the outside clue state. | **visual** | reference-frame region and threshold in the outcome spec | ready |
| 19 | `black_cube` | The coded second memory task yields the black cube. | unsupported | the same `cube` label is printed for both cubes | unsupported |
| 20 | `black_cube_activated` | The basement mechanism processes the black cube and enters the dark final phase. | **visual** | TV cube region x250,y175 55×55; reference @275–276; threshold 20; checked against pre-activation frames and recorded Mill negatives | ready |
| 21 | `ending` | The explicit whole-game ending appears after the final parrot interaction. | text | `playing` | ready |

## Theatre (21 milestones)

| # | Milestone | Criterion | Signal | Detector | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | `screwdriver_reward` | Serving the introductory cocktail yields the screwdriver tool. | label | `screwdriver` | ready |
| 2 | `piano_key` | The piano task yields its key. | unsupported | the label is clipped at the top edge and unreadable to OCR | unsupported |
| 3 | `sliding_rewards` | The sliding-board mechanism releases its required tools. | **visual** | visual: tools released | not built |
| 4 | `stage_light` | The stage lighting is repaired and operates. | **visual** | visual: light repaired | not built |
| 5 | `lady_reward` | The Lady of the Lake act yields its flower reward. | label | `flower` | ready |
| 6 | `signs_reward` | The Signs act produces its reward. | label | `sign` | ready |
| 7 | `wallbanger` | The required Harvey Wallbanger is successfully prepared. | **visual** | visual: cocktail prepared | not built |
| 8 | `guest_blood` | The guest interaction produces collected blood. | label | `blood` | ready |
| 9 | `guest_memory` | The Bloody Mary and guest sequence grants entry to his memory. | **visual** | visual: memory entered | not built |
| 10 | `first_white_cube` | At least one white cube is acquired. | label | `cube` | ready |
| 11 | `four_white_cubes` | All four white cubes are recovered, including subsequently placed cubes. | **visual** | visual: four cubes | not built |
| 12 | `fish_parrot_act` | The fish-and-parrot act reaches its completed transition. | **visual** | visual: act transition | not built |
| 13 | `crow_act` | Mr Crow's performance completes and the next act becomes available. | **visual** | visual: act transition | not built |
| 14 | `heart_obtained` | The heart required by the stage sequence is obtained. | label | `heart` | ready |
| 15 | `fetus_obtained` | The fetus required by the stage sequence is obtained. | label | `fetus` | ready |
| 16 | `portrait_composition` | The stage's woman, tree and moon are framed to match the picture, enabling the cube frames. | **visual** | visual: portrait framed | not built |
| 17 | `white_frames_filled` | Four white cubes are placed in their stage frames; opening optional clue panels is not required. | **visual** | visual: frames filled | not built |
| 18 | `black_cube` | The black cube is acquired. | unsupported | the printed `cube` label does not distinguish white and black cubes | unsupported |
| 19 | `black_frame_used` | The black cube activates its frame and advances the final act. | **visual** | visual: frame advanced | not built |
| 20 | `windmill_act` | The final windmill/blade task is completed. | **visual** | visual: windmill done | not built |
| 21 | `ending` | The final elevator ascent reaches the Rusty Lake end card. | text | `rusty lake` | ready |

## Seasons (21 milestones)

| # | Milestone | Criterion | Signal | Detector | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | `spring_egg` | The bird produces the Spring egg. | label | `egg` | ready |
| 2 | `spring_cube` | The prepared egg yields Spring's black cube. | label | `cube` | ready |
| 3 | `spring_transition` | Spring's photograph/task sequence is completed and Summer is reached. | **visual** | visual: season change | not built |
| 4 | `summer_safe` | The Summer safe opens and its shrimp is collected. | **visual** | visual: safe open | not built |
| 5 | `summer_lamp_fragment` | The repaired Summer lamp reveals its photograph fragment. | label | `fragment` | ready |
| 6 | `summer_cube` | Summer's black cube is retrieved through the oven sequence. | unsupported | the printed `cube` label is shared by all seasons' cubes | unsupported |
| 7 | `summer_transition` | Summer's photograph/task sequence is completed and Autumn is reached. | **visual** | visual: season change | not built |
| 8 | `autumn_cube` | The television task yields Autumn's black cube. | unsupported | the printed `cube` label is shared by all seasons' cubes | unsupported |
| 9 | `autumn_transition` | Autumn's photograph/task sequence is completed and Winter is reached. | **visual** | visual: season change | not built |
| 10 | `winter_blue_cube` | The Winter clock yields the blue cube. | unsupported | the printed `cube` label is shared by all seasons' cubes | unsupported |
| 11 | `season_travel` | The completed Winter mechanism enables revisiting earlier seasons. | **visual** | visual: time travel | not built |
| 12 | `past_seed` | The seed is planted in the earlier-season pot. | **visual** | visual: seed planted | not built |
| 13 | `bird_freed` | Harvey is freed through the Spring window. | **visual** | visual: bird freed | not built |
| 14 | `past_pipe` | The earlier Summer pipe is altered to drip. | **visual** | visual: pipe changed | not built |
| 15 | `past_candles` | The candles in Spring, Summer and Autumn are lit in the changed past. | **visual** | visual: candles lit | not built |
| 16 | `future_pill` | The melted Winter candle yields the pill. | unsupported | `prozac` also appears on menus and item-label OCR is unreliable | unsupported |
| 17 | `future_fruit` | The grown Winter plant yields its fruit. | label | `fruit` | ready |
| 18 | `future_mushroom` | The mushroom needed for the mixtures is collected in Winter. | label | `mushroom` | ready |
| 19 | `future_flower` | The returning bird yields the flower. | label | `flower` | ready |
| 20 | `generator_ready` | All required mixtures activate their fuel indicators and the mechanism is operated. | **visual** | visual: generator ready | not built |
| 21 | `ending` | The final Spring phone sequence reaches the explicit tree/window ending. | text | `the end` | ready |
