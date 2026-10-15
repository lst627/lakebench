"""Offline fixture for a scheduler-delivered SIGTERM; never calls a model."""
import argparse
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lakebench.__main__ import main
from lakebench.audit import audit_run


def worker():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve existing diagnostic output; do not restart silently')
    inputs = []

    def fixture_input(prompt):
        inputs.append(prompt)
        if len(inputs) == 1:
            return '{"kind":"wait","milliseconds":0}'
        print('WAITING_FOR_SCHEDULER_SIGTERM_AFTER_ONE_ACTION', flush=True)
        time.sleep(150)
        raise TimeoutError('Expected scheduler signal was not received within the fixture window')

    command = ['lakebench', 'run', '--mode', 'manual', '--url', (ROOT / 'tests/fixture.html').as_uri(),
        '--headless', '--skip-setup', '--crop', '100', '80', '600', '400', '--width', '900', '--height', '600',
        '--steps', '12', '--minutes', '3', '--output', str(args.output)]
    with patch('sys.argv', command), patch('builtins.input', side_effect=fixture_input):
        main()
    folders = list(args.output.glob('20*'))
    if len(folders) != 1:
        raise ValueError('Expected exactly one fixture trajectory')
    folder = folders[0]
    summary = json.loads((folder / 'summary.json').read_text())
    audit = audit_run(folder)
    passed = (summary['status'] == 'interrupted' and summary.get('termination_signal') == 'SIGTERM'
        and summary['actions_executed'] == 1 and audit['integrity_verified']
        and (folder / 'final.png').is_file() and (folder / 'checkpoint.json').is_file())
    report = {'passed':passed, 'scope':'scheduler signal finalization only; not crash takeover or visual resume',
        'model_calls':0, 'source_run':str(folder), 'summary':summary, 'audit':audit}
    (args.output / 'signal-fixture-result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'signal_fixture_passed':passed, 'model_calls':0}), flush=True)
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    worker()
