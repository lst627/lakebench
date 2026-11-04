"""Compatibility entry point for :mod:`lakebench.package_judge_bundle`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.package_judge_bundle import (  # noqa: E402,F401
    CONTEXT, FINAL_STATUSES, WINDOW, build, collect_records, main, resolve_identity,
    resolve_segments, run_status, sha, windows,
)


if __name__ == '__main__':
    main()
