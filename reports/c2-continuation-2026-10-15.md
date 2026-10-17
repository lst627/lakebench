# C2 continuation after the owner-requested pause

The owner requested **resume at approximately 20:32 PDT on October 15**.
The three interrupted original episodes were restored; DeepSeek/Lake remains
terminal at its exhausted 1,000-decision limit. No new independent trial or
additional funding was created.

## Verified continuation

At **21:44 PDT**, live systemd queries and returned-decision records showed:

| Cell | Original prefix | Continuation decisions observed | Cumulative decisions | State |
| --- | ---: | ---: | ---: | --- |
| Qwen / Lake | 696 | 184 | 880 | Running |
| Qwen / Arles | 519 | 130 | 649 | Running |

**Pending operational recovery:** DeepSeek/Arles returned four decisions in
its first continuation and five in its second, reaching 576 cumulatively. The
pinned provider again returned HTTP 429 after bounded retries. The second
worker is stopped; its final checkpoint and exclusive claim are audited/sealed.
There are 424 decisions left in the same episode. It is not a model failure
and is not presented as a completed comparison cell.

These are dated execution observations, not completion or milestone scores.
Read live service state before assuming the workers remain active. The
[aggregate audit](c2-continuation-2026-10-15.json) records the observed lineage
and accounting. The original 1,000-decision and $100-per-cell caps remain in
force across all segments.

The first-request audit verified that original used/remaining counters, the
last 12 actions, persistent notes, system/efficiency prompt, elapsed play time
and exact ledger cost units carried forward. Models, reasoning settings,
provider pins, screenshot policy, input interface and settling are unchanged.
No model request was sent before the restored scene was confirmed.

## What restoration required

Terminal browser-storage snapshots were preferred over replaying the entire
model history. Startup inputs and restoration-only operations are separately
recorded, not added to model decisions or represented as new puzzle progress:

- **Qwen/Lake:** restore the saved inventory, then navigate back to the recorded
  cabinet-wall viewpoint.
- **Qwen/Arles:** the saved portrait layout persisted; restore its inventory
  scroll offset to match the terminal screenshot.
- **DeepSeek/Arles:** restore the portrait close-up and its fragment stacking
  order by reapplying the already-recorded source click at decision 542. No
  fragment was solved or newly placed during restoration.

Before releasing each continuation, the actual restored frame was visually
compared with its source's final frame. Ambient animation prevents treating
pixel identity as the criterion. This establishes reviewed observable-state
agreement for these restorations, not generic or hidden-state-perfect save
fidelity. Original and restored images, storage and full logs remain private.

## Provider interruption and retained liabilities

DeepSeek/Arles initially returned four additional decisions, then stopped on
upstream HTTP 429 after bounded retries. This is not a model-performance
failure. Its terminal source was verified stopped and audited before continuing
from **571 used / 429 remaining**, on the same provider and ledger pool.

The [recovery-only overlay](../validation/c2-rate-limit-recovery-20261015/README.md)
allows confirmed rejected-rate-limit attempts to remain conservatively held
while a verified continuation proceeds. It does **not** assume failed requests
were free, zero charges, release reservations, or permit unresolved live calls.
All such reservations still count against the original $100 cap.

At the 21:44 audit, C2 had **$2.947730842 settled**, **$2.60 retained for 13
rejected-request attempts**, and **$0.40 in two in-flight reservations**. These
are changing runtime totals; held amounts are not confirmed charges. Historical
C1 and external-judge liabilities remain separate and untouched.

## Handoff

Private workspace root: `runs/lake-arles-c2-20261015/`.

- `resume1-workers.json`: Qwen/Lake and Qwen/Arles live continuation identities;
  its DeepSeek entry is a terminal earlier segment, not the current worker.
- `resume2-workers.json`: latest DeepSeek/Arles continuation identity, now stopped
  after another upstream rate-limit error; do not infer it is live from this file.
- `resume1-audit.json`: original first-request preservation checks.
- `continuation-status-audit.json`: dated live-state, lineage and ledger audit.
- `resume2-terminal-reconciliation.json`: terminal claim seal; no request cost
  or reservation was changed during reconciliation.

All current services retain the **00:40 PDT October 16** shutdown guard before
the normal 01:00 device-off period. A shutdown is operational, not a model
score. Future continuations still require a stopped-source check, full ancestry
accounting, matching scene and the same remaining original budgets. Do not
restart DeepSeek/Lake, overwrite old traces, or silently switch providers.
