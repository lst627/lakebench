# Approved Lake/Arles C2 runtime snapshot

This isolated snapshot is the runtime used for the four Lake/Arles development
trajectories launched October 15, 2026. It preserves newer accounted recovery
infrastructure without overwriting the root judge code or frozen C1 snapshots.
The [source manifest](source-manifest.json) lists the exact source/test/config
hashes captured before launch. Do not modify this runtime under active workers.

- **Scope:** DeepSeek V4.1 Flash and Qwen3.8-27B, Lake and Arles, one run per cell.
- **Limits:** 1,000 returned decisions and $100 per cell, retries/unknown costs included.
- **Protocol:** [lake-arles-c2-1000.json](experiments/lake-arles-c2-1000.json).
- **Entry point:** [`lakebench.collection`](lakebench/collection.py), requiring
  a matching private owner approval and separate ledger. An API key alone is
  insufficient; the generic [`create_client`](lakebench/config.py) remains locked.
- **Evidence:** [launch report](../../reports/lake-arles-c2-launch-2026-10-15.md).

The two older experiment JSON files are regression-test fixtures, not active
approval or scope for this batch. No game assets, screenshots, browser state,
private approval, raw model output, ledger or credentials are distributed here.

From this directory with the project dependencies installed, API-free tests are:

```bash
PYTHONPATH=tests python -m unittest test_collection test_protocol test_calibration test_calibration_smoke test_spending test_retrying test_feedback
```

Browser fixture tests need the recorded Playwright Chromium installation.
Fresh launches reject previously attempted cells. Infrastructure recovery still
requires verified state and cumulative-accounting authorization; this snapshot
does not claim unattended recovery or execution while the local device is off.
