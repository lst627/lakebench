# Goal completion audit — technical deliverables

This records the completed pilot work and its explicitly retained limitations.
The final source archive has a separate membership/hash audit. Publication is
not authorized by this checklist.

| Requirement | Current evidence | Status |
| --- | --- | --- |
| CPU-only Cluster deployment independent of desktop | Original Slurm outcomes, verified recovery allocation/outcome, persisted traces; `CLUSTER.md` | Verified for launched player loops; setup/recovery gates require operator review |
| Evidence-backed quantitative progress and uncertainty | `lakebench/metrics.py`, `METRICS.md`, three versioned rubrics, reviewed annotations and hash-checked metrics | Implemented and exercised on zero and nonzero progress |
| Action-efficiency reporting | Decision-aware AUC bounds, executed-input/rejection counters, completion evidence; metric tests | Verified; no optimal-solution length claimed |
| At least three accessible games | Lake cabin, Arles room/interactions, Harvey interior/interactions; `BROWSER_GAMES.md` | Basic playability verified; full endings and audiovisual/timed sections explicitly unverified |
| Fresh 1,000-budget DeepSeek trials on three games | Pinned v3 configs/audits/results: 1000, 499, 214 decisions | Trials executed; full-budget, provider-error, and model-block outcomes distinguished |
| Other inexpensive non-GPT Lake model | Qwen 27B 938-decision prefix; earlier Qwen Flash retained separately | Executed and reviewed; preemption is not a full-budget outcome |
| No GPT player calls on additional games | DeepSeek/Qwen-only launcher and saved model configs/request audits; controls are model-free | Verified for this batch |
| Baseline/efficiency and provider conditions preserved | Protocol documents, experiment manifests, exact resumed-prompt comparison, separate result scopes | Verified; no causal ranking or pooling across variants |
| Scored results | Eight original v3 traces and cumulative Arles recovery audited and annotated; `RESULTS.md`, four detailed result tables, a headline pilot summary view, and evaluator-only records | Verified; interrupted prefixes and recovered full-budget scope kept separate, with no duplicate trial in the headline view |
| Replays | Nine private H.264 800×592 replay segments checked with ffprobe; reviewed screenshot trajectories retained | Original and recovery segments available |
| Local-versus-Cluster input concern | Same browser/SWF/crop/actions and matching outcomes for three title clicks; `local-cluster-control.md` | Narrow matched control completed, not a general equivalence proof |
| Honest recovery and cumulative budgets | `lakebench.resume`, Arles restored-state evidence, separate lineage, remaining budgets; ancestry/result tests | Completed at 1000 cumulative decisions, score 0/100, $0.5155940944 returned cost; original error retained |
| Tests | 62 passing tests in the recorded full suite; matched real-game controls separately audited | Verified at the current code revision |
| Reproducibility documentation | Dependency pins, browser version, compiled game-build snapshot, protocol/settings, export/scoring/recovery instructions | Present; external frontend and model/provider services are not bit-reproducibly pinned |
| Clean publication package | Final allowlisted source archive, adjacent file/hash audit, and extracted-package validation | Verify the final archive sidecar and release-check record; older preview archives are superseded |
| No unauthorized publication | No push/publication performed; `PUBLISHING.md` requires owner decisions | Preserved; license, repository, visibility, and publication authorization remain owner-controlled |

## Pending decisions and limitations

The two preempted Lake prefixes remain final interrupted observations for this
pilot, not silently replayed or extended. Their storage trails their action logs;
no state-equivalent continuation is claimed. Their costs, scores, and replays
are retained. The separate Arles recovery used an exact checkpoint and exhausted
its remaining 501 decisions. Its cumulative result is labeled recovered, not
uninterrupted.

Official walkthrough primitive-input counts have not been established. See
`budget-calibration-status.md`; rough discussion estimates are not measured
reference lengths. The fixed-budget pilot can be reported honestly, but it must
not advertise optimal-action-normalized scores or fully calibrated budgets.

The harness records SWF hashes, not the entire hosted Ruffle/frontend dependency
graph. Hosted game pages, emulator assets, and API endpoints may change. A future
rerun should revalidate access and record new provenance rather than promise
pixel-identical playback or identical model outputs.

No game ending is claimed verified by these cheap-model trials. This is a
fixed-budget pilot with documented access/sensory limits, not a statistically
established ranking, an optimal-solution reference suite, or a guarantee of
future hosted-service availability. Repository, source license, visibility, and
publication decisions remain with the owner. Do not publish the source archive
or private media without the appropriate authorization/review.
