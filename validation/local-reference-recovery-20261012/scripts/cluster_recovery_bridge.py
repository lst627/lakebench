"""Run a child with access to one live host-side scheduler verifier, not paid authority."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.slurm_bridge import scheduler_bridge
from lakebench.slurm_recovery import local_scheduler_terminal_evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--job-id', required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('A child command is required')
    local_scheduler_terminal_evidence(args.source, args.job_id, args.project)
    with scheduler_bridge(args.source, args.job_id, args.project) as bridge:
        environment = dict(os.environ)
        environment.update(bridge)
        environment.update({'APPTAINERENV_' + key: value for key, value in bridge.items()})
        result = subprocess.run(command, env=environment)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
