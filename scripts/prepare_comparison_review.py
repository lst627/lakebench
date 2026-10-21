"""Index and hash-check retained episodes without player or judge API calls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lakebench.metrics import load_trajectory
from lakebench.judge_evidence import image_bytes, trajectory_stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--case', action='append')
    options = parser.parse_args()
    manifest = json.loads(options.manifest.read_text())
    options.output.mkdir(parents=True, exist_ok=True)
    for case in manifest['cases']:
        if options.case and case['id'] not in options.case:
            continue
        run = (options.workspace / case['run']).resolve()
        initial, records = load_trajectory(run)
        stats = trajectory_stats(records)
        if (stats['returned_decisions'], stats['executed_inputs']) != (case['decisions'], case['inputs']):
            raise ValueError('Declared counters differ: ' + case['id'])
        rows = []
        checked = 0
        for decision, (source, entry) in enumerate(records, 1):
            for role in ('before', 'after'):
                image_bytes(source, entry, role)
                checked += 1
            action = entry.get('action') or {}
            rows.append({'decision': decision, 'source': str(source), 'source_run': source.name,
                         'image': entry['after'], 'sha256': entry['after_sha256'],
                         'before_image': entry['before'], 'before_sha256': entry['before_sha256'],
                         'executed': entry.get('executed', True), 'kind': action.get('kind'),
                         'note': str(action.get('note', ''))[:500]})
        result = {'case': case, 'initial': str(initial/'initial.png'), 'final': str(run/'final.png'),
                  'final_sha256': hashlib.sha256((run/'final.png').read_bytes()).hexdigest(),
                  'stats': stats, 'checked_image_hashes': checked, 'records': rows,
                  'visual_review_completed': False, 'hash_audit_is_not_semantic_judgment': True}
        destination = options.output/(case['id']+'.json')
        if destination.exists():
            raise FileExistsError('Preserve previous evidence index: '+str(destination))
        destination.write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({'case': case['id'], 'decisions': len(rows), 'image_hashes_checked': checked}),flush=True)


if __name__ == '__main__':
    main()
