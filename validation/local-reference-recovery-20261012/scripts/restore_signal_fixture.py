"""Restore only the offline signal fixture; this does not authorize model recovery."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lakebench.__main__ import run
from lakebench.audit import audit_run


def fixture_recovery_args(source, output, config, summary):
    if (config.get('mode') != 'manual' or config.get('model') is not None or config.get('resume_run')
            or config.get('url') != (ROOT / 'tests/fixture.html').as_uri()):
        raise ValueError('Only the original offline manual fixture may use this diagnostic')
    if summary.get('status') != 'interrupted' or summary.get('termination_signal') != 'SIGTERM':
        raise ValueError('Expected the signal-interrupted fixture')
    if summary.get('total_tokens') != 0 or summary.get('estimated_cost_usd') != 0:
        raise ValueError('This fixture must have no model usage or cost')
    used, ceiling = summary.get('actions_executed'), config.get('steps')
    elapsed, minutes = summary.get('play_seconds'), config.get('minutes')
    if type(used) is not int or type(ceiling) is not int or not 0 <= used < ceiling:
        raise ValueError('Invalid remaining action budget')
    if (type(elapsed) not in (int, float) or type(minutes) not in (int, float)
            or not math.isfinite(elapsed) or not math.isfinite(minutes) or not 0 <= elapsed < minutes * 60):
        raise ValueError('Invalid remaining play-time budget')
    values = config | {'steps':ceiling - used, 'minutes':minutes - elapsed / 60,
        'resume_run':str(source.resolve()), 'resume_storage_from':None, 'output':str(output),
        'headless':True, 'skip_setup':True, 'setup_console':False}
    return argparse.Namespace(**values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve existing restore output; do not restart silently')
    source = args.source.resolve()
    original = json.loads((source / 'config.json').read_text())
    prior = json.loads((source / 'summary.json').read_text())
    audit = audit_run(source)
    if not audit['integrity_verified'] or audit['warnings'] or audit['recorded_responses']:
        raise ValueError('Fixture source must have complete audited, model-free evidence')
    resumed = fixture_recovery_args(source, args.output, original, prior)
    print(json.dumps({'remaining_actions':resumed.steps, 'remaining_play_seconds':resumed.minutes * 60,
                      'visual_confirmation_required':True, 'model_calls':0}), flush=True)
    run(resumed)
    folders = list(args.output.glob('20*'))
    if len(folders) != 1:
        raise ValueError('Ambiguous restored fixture run')
    folder = folders[0]
    summary = json.loads((folder / 'summary.json').read_text())
    target_audit = audit_run(folder)
    report = {'scope':'manual fixture only; not accounted model crash takeover', 'model_calls':0,
        'source_run':str(source), 'restored_run':str(folder),
        'source_final_sha256':hashlib.sha256((source / 'final.png').read_bytes()).hexdigest(),
        'restored_sha256':hashlib.sha256((folder / 'restored.png').read_bytes()).hexdigest(),
        'cumulative_actions':prior['actions_executed'] + summary['actions_executed'],
        'cumulative_play_seconds':prior['play_seconds'] + summary['play_seconds'],
        'original_action_ceiling':original['steps'], 'original_play_seconds':original['minutes'] * 60,
        'visual_gate_crossed':(folder / 'initial.png').is_file(), 'audit':target_audit}
    report['within_original_time_budget'] = report['cumulative_play_seconds'] <= report['original_play_seconds']
    (args.output / 'restore-fixture-result.json').write_text(json.dumps(report, indent=2) + '\n')
    if (not target_audit['integrity_verified'] or report['cumulative_actions'] > original['steps']
            or not report['within_original_time_budget']):
        raise ValueError('Restored fixture failed integrity/budget checks')


if __name__ == '__main__':
    main()
