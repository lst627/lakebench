# LakeBench compute strategy

Owner direction: use the local device for model testing while it is on; do not
make Cluster readiness a prerequisite for all calibration work.

## Daily availability

- Local device is off every day from 01:00 through 10:00, America/Vancouver time.
- Use local compute during 10:00–01:00 the following day only when the approved trial can finish within that window with a safety margin.
- Start runs that may cross 01:00 on Cluster from the outset; finish their operator setup/visual gates while the local device is still on.
- Use 00:30 as a planning buffer for final local checks or an explicitly verified handoff, not a promise that automatic migration exists.
- Never rely on a local process, tmux session, or desktop-agent turn to execute during device shutdown.
- Do not shorten approved action/time caps merely to fit the local window. If a safe handoff is unavailable, keep the trial on Cluster instead of duplicating it or resetting budgets.

This is compute-placement policy, not a newly created automation. Unattended
Cluster model loops can continue after their start gate, but any unimplemented
operator/recovery gate must not be represented as autonomous overnight work.

## Placement

- Local first for protocol debugging, smoke tests, and short cheap-model calibration runs while the device is awake.
- Cluster for long trials, unattended/overnight model workers, and workload continuity when the local device may sleep.
- Do not wait for a server slot or remote setup when an equivalent local runtime can execute the next approved trial sooner.
- Keep an already-running useful trial on its current host unless there is a concrete reason to move it; never launch a duplicate to chase capacity.
- The currently submitted C1 smoke remains on Cluster. Prefer local execution for the next eligible cheap-model calibration after its smoke review.

## Same protocol and one campaign budget

Host choice does not change model/provider, reasoning, prompt, crop, history,
decision counting, output limits, or trial caps. Verify the local browser/runtime
against the recorded Cluster environment before a local paid run; record host and
runtime in each artifact. Disclose a mismatch rather than call it equivalent.

The owner's $20 C1 cap is shared across both hosts, not $20 per host. Keep one
authoritative campaign ledger and one active owner of each trial. Use serialized
execution/handoff initially rather than building a new cross-host scheduler or
budget service. Do not copy a live ledger and spend independently from both
copies. Before relocating accounting, verify that its prior worker is terminal,
preserve all usage/liabilities and approval bindings, and record the handoff.

The current approval binding names the Cluster ledger path. A local launcher must
perform that reviewed handoff or use the same accounting authority; it must not
create a fresh independent budget. No local paid launch is claimed enabled yet.

## Operational priorities

Finish the approved smoke, review its real requests and effects, then run the
approved cheap-model matrix. Guided references and broader infrastructure work
must not displace that critical path. Keep operational diagnostics out of the
main model-results table. Opus/gpt-astra remain excluded from tuning, and neither
host choice nor this strategy authorizes spending above the existing cap.
