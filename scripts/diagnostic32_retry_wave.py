"""Execute an explicitly authorized retry wave for seven untouched pilot slots."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone


ALLOWED = {
    'lake-deepseek-reminder-r1', 'lake-deepseek-execution-r1', 'lake-deepseek-subgoal-r2',
    'lake-qwen-baseline-r1', 'lake-qwen-baseline-r2', 'lake-qwen-execution-r1', 'lake-qwen-execution-r2',
}
PROTOCOL = '62eb9972ccc9c0c2d349b3b9555824207fc3b88ca869afc9ea7b0f3e4ea12a0c'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_wave(root, path):
    wave = json.loads(Path(path).read_text())
    if (wave.get('base_protocol_sha256') != PROTOCOL or digest(root / 'protocol.json') != PROTOCOL
            or wave.get('owner_request') != 'retry' or wave.get('assignment_ids') != sorted(ALLOWED)
            or type(wave.get('max_new_setup_attempts')) is not int or not 1 <= wave['max_new_setup_attempts'] <= 3
            or wave.get('id') != 'seven-slot-retry-20261019'
            or wave.get('worker_script') != 'cluster_diagnostic32_ready.sbatch'
            or wave.get('worker_script') not in wave.get('implementation_sha256', {})):
        raise PermissionError('Retry authorization differs from the seven approved unused slots')
    for name, expected in wave['implementation_sha256'].items():
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()) or digest(path) != expected:
            raise PermissionError('Retry implementation changed')
    return wave


def request_count(root, identity):
    with sqlite3.connect(f'file:{root / "ledger.sqlite"}?mode=ro', uri=True) as connection:
        policy = connection.execute('SELECT digest,cap,extra_limit,halted FROM policy').fetchone()
        if policy != (PROTOCOL, 40_000_000_000, 20, 0):
            raise PermissionError('Original ledger binding or safety policy differs')
        return connection.execute('SELECT COUNT(*) FROM attempts WHERE pool=?', (identity,)).fetchone()[0]


def run(root, wave_path, index):
    root = Path(root)
    wave = checked_wave(root, wave_path)
    protocol = json.loads((root / 'protocol.json').read_text())
    identity = protocol['execution_order'][index]
    if identity not in ALLOWED:
        raise PermissionError('Cannot retry a different assignment')
    if request_count(root, identity):
        raise PermissionError('A model request already exists; never fresh-restart it')
    folder = root / 'trials' / identity
    if folder.exists():
        raise PermissionError('Existing assignment directory needs reconciliation; do not duplicate it')
    registry = root / 'retry-waves' / wave['id']
    registry.mkdir(parents=True, mode=0o700, exist_ok=True)
    status = {'assignment': identity, 'wave': wave['id'], 'slurm_job': os.environ['SLURM_JOB_ID'],
              'phase': 'claimed', 'base_protocol_sha256': PROTOCOL, 'new_setup_attempts': 0}
    claim = registry / (identity + '.json')
    with claim.open('x') as stream:
        json.dump(status, stream, indent=2)

    def save():
        status['updated_utc'] = datetime.now(timezone.utc).isoformat()
        temporary = claim.with_suffix('.tmp')
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(claim)

    for attempt in range(1, wave['max_new_setup_attempts'] + 1):
        checked_wave(root, wave_path)
        if request_count(root, identity):
            raise PermissionError('Request appeared before setup; do not duplicate it')
        status.update(phase='running', new_setup_attempts=attempt)
        save()
        result = subprocess.run(['bash', str(root / wave['worker_script'])])
        if result.returncode == 0:
            status['phase'] = 'worker_finished'
            save()
            return
        if request_count(root, identity):
            status.update(phase='post_request_failure_preserved', worker_exit=result.returncode)
            save()
            raise RuntimeError('Worker failed after a request; original episode must not fresh-restart')
        summary_path = folder / 'summary.json'
        if not summary_path.exists():
            status['phase'] = 'missing_terminal_evidence'
            save()
            raise RuntimeError('No terminal summary; investigate before any retry')
        summary = json.loads(summary_path.read_text())
        if (summary['phase'] != 'operational_error' or summary['decisions_received'] != 0
                or summary['actions_executed'] != 0 or not summary.get('ended_utc')):
            raise PermissionError('Cannot retry anything except a terminal zero-request setup failure')
        archive = root / 'precall-setups' / f'{identity}-{wave["id"]}-job{os.environ["SLURM_JOB_ID"]}-attempt{attempt}'
        folder.rename(archive)
        status.update(phase='zero_call_setup_archived', last_archive=str(archive), worker_exit=result.returncode)
        save()
    status['phase'] = 'setup_attempts_exhausted'
    save()
    raise RuntimeError('Renewed setup attempts exhausted; evidence retained, no model request repeated')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(os.environ['SLURM_ARRAY_TASK_ID']))
