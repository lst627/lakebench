> **Superseded (2026-11-09).** The 0-of-12 figures below are stale: they counted
> only the 12 milestones that had a text signal at the time. All 15 are now
> supported. Current numbers: `four-model-outcome-2026-11-09.md`.
>
> **Harness comparison invalidated (2026-11-29).** The runner did not dispatch
> named harness `build_messages()` or `postprocess()` for the four non-baseline
> cells. Their raw trajectories and judge files remain for audit, but their
> harness-attributed results are excluded from comparisons.

# Outcome-judge results — The Lake, P0+ harnesses (2026-11-08)

Deterministic outcome judge (`lakebench/outcome_judge.py`, spec
`outcome-judge-the-lake.json`), run on **Cluster CPU** (job 43056072, `ckpt-all`,
4 CPUs) over the staged text-frames of each P0+ Qwen cell. No model/API spend.

## Result

| Harness | Milestones reached | Supported |
| --- | ---: | ---: |
| baseline | **0 of 15** | 15 |
| cpk_tiered | Invalid harness attribution | — |
| escapeagent | Invalid harness attribution | — |
| mage_tree | Invalid harness attribution | — |
| stacked | Invalid harness attribution | — |

The baseline reached no milestone. The four named-harness runs cannot establish
the performance of their selected harnesses.

## What "supported" means here

All 15 of The Lake's milestones now have a signal. At the time of the original run,
12 had a text signal and 3 were `unsupported`; the three visual ones are now built
and validated:

- `fishing_rig` — **downgraded during this run.** The label stream shows
  `fishing rod` / `wire` / `hook` as *separate selections*, identically in the
  completed reference and in failed runs, so text cannot distinguish an assembled
  rig from its parts. Initially a text predicate fired `fishing_rig` at step 9–94
  on every cell; that was a **false positive**, verified against frame 94 (which
  shows the bare rod, no line). It now needs a visual predicate.
- `tree_grown`, `tree_objects_installed` — visual state changes, no label.

## Evidence

Each cell's staged frames contained only tools (`crowbar, fishing rod, insect,
knife, wire, hook`) and never a puzzle item (`shrimp`, `magnet`, `mold`, `fish`,
`coin`, `shell`, `apple`, `eye`, `gem`). So 0 achieved is genuine, not a staging
miss. Per-cell JSON: `reports/outcome-judge/the-lake-<harness>.json`.

## Caveats

- All 15 milestones are now supported (the 3 visual ones were built on 2026-11-09).
- **Staging caveat for the original run:** one cell (baseline) had 128 staged frames
  out of 1,000, pre-selected by the label pre-filter, so a milestone whose label was
  never printed could not appear. The 5-cell 0-of-15 table above is the full-frame
  re-run and does not depend on that filter.
- Single run per cell; not a ranking.
