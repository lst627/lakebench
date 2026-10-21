"""Retry only terminal, zero-request checkpoint setup; never restart an attempted model episode."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone


def run(root, source, index, strategy='original'):
    root, source = Path(root), Path(source)
    protocol = json.loads((root / 'protocol.json').read_text())
    identity = protocol['execution_order'][index]
    if strategy not in ('original', 'loaded-page-v1'):
        raise ValueError('Unknown reviewed setup strategy')
    worker = (source / 'scripts/cluster_diagnostic32.sbatch' if strategy == 'original'
              else root / 'cluster_diagnostic32_ready.sbatch')
    folder = root / 'trials' / identity
    archive = root / 'precall-setups'
    archive.mkdir(mode=0o700, exist_ok=True)
    while True:
        connection = sqlite3.connect(f'file:{root / "ledger.sqlite"}?mode=ro', uri=True)
        requests = connection.execute('SELECT COUNT(*) FROM attempts WHERE pool=?', (identity,)).fetchone()[0]
        connection.close()
        if requests:
            raise PermissionError('An attempted model episode must not fresh-restart')
        previous = sorted(archive.glob(identity + '-*'))
        strategy_previous = previous if strategy == 'original' else [path for path in previous if '-loaded-page-v1-' in path.name]
        if folder.exists():
            summary_path = folder / 'summary.json'
            if not summary_path.exists():
                raise PermissionError('An existing setup may still be live; do not duplicate it')
            summary = json.loads(summary_path.read_text())
            if (summary['phase'] != 'operational_error' or summary['decisions_received'] != 0
                    or summary['actions_executed'] != 0 or not summary.get('ended_utc')):
                raise PermissionError('Only a terminal zero-request setup error is eligible')
            if summary['slurm_job'] != os.environ['SLURM_JOB_ID']:
                result = subprocess.run(['sacct', '-n', '-X', '-j', summary['slurm_job'], '--format=State', '-P'],
                                        text=True, capture_output=True, check=True)
                states = [line.strip().split('|')[0] for line in result.stdout.splitlines() if line.strip()]
                if len(states) != 1 or states[0] not in ('FAILED', 'COMPLETED', 'CANCELLED', 'TIMEOUT', 'NODE_FAIL', 'OUT_OF_MEMORY'):
                    raise PermissionError('Prior worker termination is not verified')
            destination = archive / f'{identity}-{strategy}-job{summary["slurm_job"]}-attempt{len(previous)+1}'
            folder.rename(destination)
            record = {'assignment': identity, 'source_job': summary['slurm_job'], 'source': str(destination),
                      'model_calls': 0, 'protocol_unchanged': True, 'ledger_unchanged': True,
                      'setup_strategy': strategy,
                      'recorded_utc': datetime.now(timezone.utc).isoformat(),
                      'reason': 'Bounded retry of terminal setup before any request; no threshold, game, player or budget change'}
            with (root / 'precall-retries.jsonl').open('a') as stream:
                stream.write(json.dumps(record) + '\n')
            previous.append(destination)
            strategy_previous.append(destination)
        if len(strategy_previous) >= 3:
            raise RuntimeError('Three preserved zero-call setup attempts exhausted; operator review needed')
        result = subprocess.run(['bash', str(worker)])
        if result.returncode == 0:
            return
        print(json.dumps({'assignment': identity, 'worker_exit': result.returncode,
                          'checking_zero_request_retry': True}), flush=True)


if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], int(os.environ['SLURM_ARRAY_TASK_ID']), sys.argv[3] if len(sys.argv) > 3 else 'original')
