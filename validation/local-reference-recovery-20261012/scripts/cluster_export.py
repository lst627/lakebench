import argparse
from datetime import datetime, timezone
import io
import getpass
import json
from pathlib import Path
import re
import sys
import subprocess
import tarfile


NAMES = {'config.json','environment.json','summary.json','progress.json','steps.jsonl',
         'responses.jsonl','checkpoint.json','launch-review.json','restoration.json',
         'recovery-validation.json','setup.jsonl','initial.png','final.png','restored.png',
         'replay.html','terminal-generation.json','request-accounting.json','request-accounting-final.json',
         'recovery-authorization.json','restoration-review.json','protocol-contract.json','recovery-dispatch-review.json'}
PATTERN = re.compile(r'\d{4,}-(?:(?:before|after)\.png|(?:request|returned-response)\.json)$')
TERMINAL = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'PREEMPTED', 'NODE_FAIL', 'OUT_OF_MEMORY', 'BOOT_FAIL', 'DEADLINE'}


def terminal_observation(trial, manifest):
    data = json.loads(manifest.read_text())
    matches = [job for job in data.get('jobs', [data]) if job.get('id') == trial]
    if len(matches) != 1 or not str(matches[0].get('job_id', '')).isdigit():
        raise ValueError('Manifest must identify exactly one job for this trial')
    identifier = str(matches[0]['job_id'])
    live = subprocess.run(['squeue', '-h', '-u', getpass.getuser(), '-o', '%i|%T'], capture_output=True, text=True, check=True, timeout=30)
    accounting = subprocess.run(['sacct', '-n', '-X', '-j', identifier,
        '--format=JobIDRaw,State,Elapsed,ExitCode', '-P'], capture_output=True, text=True, check=True, timeout=30)
    rows = [line.strip().split('|') for line in accounting.stdout.splitlines() if line.strip()]
    matches = [row for row in rows if row[0] == identifier]
    queue_rows = [line.strip().split('|') for line in live.stdout.splitlines() if line.strip()]
    if any(len(row) != 2 or not re.fullmatch(r'[0-9][0-9_+%\[\],:-]*', row[0]) or not row[1] for row in queue_rows):
        raise ValueError('Malformed live scheduler response; terminal state is not verified')
    live_rows = [row for row in queue_rows if row[0] == identifier]
    if live_rows or len(matches) != 1 or len(matches[0]) < 4:
        raise ValueError('Job is live or terminal accounting is ambiguous/missing')
    state = matches[0][1].split()[0].rstrip('+')
    if state not in TERMINAL:
        raise ValueError('Job is not scheduler-terminal')
    return {'schema_version': 1, 'trial': trial, 'job_id': identifier,
            'checked_at': datetime.now(timezone.utc).isoformat(), 'scheduler_state': state,
            'squeue_rows': [], 'sacct_rows': rows, 'kind': 'scheduler_interrupted',
            'note': 'No harness terminal summary. Progress is a recorded prefix, not proof of a live process or game completion.'}


def selected_files(root, trial, interruption=None):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', trial):
        raise ValueError('Invalid trial ID')
    folders = list((root/'runs'/trial).glob('20*'))
    if len(folders) != 1:
        raise ValueError('Expected one run directory; inspect ambiguous lineage before export')
    folder = folders[0]
    if not (folder/'summary.json').is_file() and interruption is None:
        raise ValueError('No terminal summary; do not export a changing run as final')
    if interruption is not None:
        if interruption['trial'] != trial or interruption['scheduler_state'] not in TERMINAL:
            raise ValueError('Interruption evidence does not identify this terminal trial')
        interruption['run'] = folder.name
    files = []
    for path in sorted(folder.iterdir()):
        if path.name in NAMES or PATTERN.fullmatch(path.name):
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(folder.resolve()):
                raise ValueError('Unsafe run artifact')
            files.append(path)
    return folder, files


def main():
    parser = argparse.ArgumentParser(description='Stream a PRIVATE, terminal evidence export; excludes browser storage and credentials')
    parser.add_argument('trials', nargs='+')
    parser.add_argument('--job-manifest', type=Path, help='Verify scheduler termination when a run lacks a harness summary')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    interruptions = {}
    if args.job_manifest:
        interruptions = {trial: terminal_observation(trial, args.job_manifest) for trial in args.trials}
    selections = [(trial, *selected_files(root, trial, interruptions.get(trial))) for trial in args.trials]
    manifest = {'private_evidence_export': True, 'publication_authorized': False,
                'note': 'Contains game screenshots and raw inference records; not the source-only release package.',
                'runs': [{'trial':trial,'source_run':str(folder),'files':[path.name for path in files]
                          + (['interruption.json'] if trial in interruptions and not (folder/'summary.json').exists() else [])}
                         for trial, folder, files in selections]}
    with tarfile.open(fileobj=sys.stdout.buffer, mode='w|') as archive:
        for trial, folder, files in selections:
            for path in files:
                archive.add(path, arcname=f'{trial}/{folder.name}/{path.name}')
            if trial in interruptions and not (folder/'summary.json').exists():
                payload = json.dumps(interruptions[trial], indent=2).encode()
                info = tarfile.TarInfo(f'{trial}/{folder.name}/interruption.json')
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
        payload = json.dumps(manifest,indent=2).encode()
        info = tarfile.TarInfo('export-manifest.json')
        info.size = len(payload)
        archive.addfile(info,io.BytesIO(payload))


if __name__ == '__main__':
    main()
