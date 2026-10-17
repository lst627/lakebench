"""Verify original-job termination and run provenance without launching work."""
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.request


TERMINAL = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'PREEMPTED', 'NODE_FAIL',
            'OUT_OF_MEMORY', 'BOOT_FAIL', 'DEADLINE'}


def scheduler_terminal_evidence(source, job_id, project):
    endpoint = os.environ.get('LAKEBENCH_SLURM_BRIDGE')
    token = os.environ.get('LAKEBENCH_SLURM_BRIDGE_TOKEN')
    if endpoint is None and token is None:
        return local_scheduler_terminal_evidence(source, job_id, project)
    if not endpoint or not token or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/terminal', endpoint):
        raise ValueError('Invalid live scheduler bridge configuration')
    identity = {'source': str(Path(source).resolve()), 'job_id': str(job_id), 'project': str(Path(project).resolve())}
    request = urllib.request.Request(endpoint, data=json.dumps(identity).encode(),
                                     headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=75) as response:
        body = response.read(65537)
    if len(body) > 65536:
        raise ValueError('Oversized scheduler bridge response')
    evidence = json.loads(body)
    if (not isinstance(evidence, dict) or any(evidence.get(key) != value for key, value in identity.items())
            or evidence.get('kind') != 'live_slurm_terminal_query_and_original_stdout'
            or evidence.get('scheduler_state') not in TERMINAL or evidence.get('squeue_rows_for_job') != []):
        raise ValueError('Scheduler bridge evidence does not match this source')
    return evidence


def local_scheduler_terminal_evidence(source, job_id, project):
    source, project = Path(source).resolve(), Path(project).resolve()
    identifier = str(job_id)
    if not identifier.isdigit() or not source.is_relative_to(project / 'runs'):
        raise ValueError('Recovery requires an exact job ID and project run path')
    user = getpass.getuser()
    queue = subprocess.run(['squeue', '-h', '-u', user, '-o', '%i|%T'],
                           capture_output=True, text=True, check=True, timeout=30)
    queue_rows = [line.strip().split('|') for line in queue.stdout.splitlines() if line.strip()]
    if any(len(row) != 2 or not re.fullmatch(r'[0-9][0-9_+%\[\],:-]*', row[0]) or not row[1]
           for row in queue_rows):
        raise ValueError('Malformed live scheduler observation')
    if any(row[0] == identifier for row in queue_rows):
        raise ValueError('Source job is still live; do not take over')
    accounting = subprocess.run(['sacct', '-n', '-X', '-j', identifier,
                                 '--format=JobIDRaw,User,State,WorkDir,StdOut', '-P'],
                                capture_output=True, text=True, check=True, timeout=30)
    rows = [line.strip().split('|') for line in accounting.stdout.splitlines() if line.strip()]
    if len(rows) != 1 or len(rows[0]) != 5:
        raise ValueError('Missing or ambiguous source-job accounting')
    recorded_id, owner, state, workdir, stdout = rows[0]
    state = state.split()[0].rstrip('+') if state else ''
    if recorded_id != identifier or owner != user or state not in TERMINAL:
        raise ValueError('Source job is not terminal and owned by the current user')
    if not Path(workdir).is_absolute() or Path(workdir).resolve() != project:
        raise ValueError('Source job belongs to a different project')
    expanded = stdout.replace('%j', identifier)
    if '%' in expanded or not Path(expanded).is_absolute():
        raise ValueError('Unresolved scheduler stdout path')
    log = Path(expanded).resolve()
    if not log.is_relative_to(project / 'logs') or not log.is_file():
        raise ValueError('Source job log is missing or outside the project logs')
    runs = [Path(line[5:].strip()).resolve() for line in log.read_text().splitlines() if line.startswith('Run: ')]
    if runs != [source]:
        raise ValueError('Source run does not match the original scheduler job log')
    return {'kind': 'live_slurm_terminal_query_and_original_stdout', 'job_id': identifier,
            'checked_at': datetime.now(timezone.utc).isoformat(), 'scheduler_state': state,
            'source': str(source), 'project': str(project), 'stdout': str(log),
            'squeue_rows_for_job': [], 'sacct_rows': rows}
