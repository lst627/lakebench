"""Bind the owner-approved pilot to reviewed, repeated reference evidence."""
import argparse
import json
from pathlib import Path
import random

from diagnostic32 import BATCH, MODELS, assignments, checked_manifest, digest, write_json
from diagnostic32_images import region_features, feature_distance


def bind(root, source, sources, acceptance):
    root, source = Path(root).absolute(), Path(source).absolute()
    if (root / 'protocol.json').exists() or (root / 'approval.json').exists() or (root / 'ledger.sqlite').exists():
        raise FileExistsError('Do not replace an existing protocol, approval or ledger')
    review_path = Path(acceptance)
    review = json.loads(review_path.read_text())
    if review.get('accepted') is not True or review.get('reviewer') != 'assistant_visual_review':
        raise ValueError('Both local outcomes need an explicit visual acceptance record')
    checkpoints = {}
    for game, evidence_folder in sources.items():
        evidence_folder = Path(evidence_folder).absolute()
        evidence = json.loads((evidence_folder / 'reference-results.json').read_text())[game]
        checkpoint = json.loads((evidence_folder / 'reference-config.json').read_text())[game]
        if len(evidence) != 2:
            raise ValueError('Two fresh reference reproductions are required')
        for repetition in evidence:
            for record in repetition['prefix'] + repetition['suffix']:
                if digest(evidence_folder / repetition['folder'] / record['image']) != record['sha256']:
                    raise ValueError('Reference image hash mismatch')
        first, second = evidence
        if game == 'lake':
            checkpoint['checkpoint_regions'] = checkpoint['success_regions'] + [[220, 116, 265, 10]]
        def features(repetition, record, regions):
            return region_features((evidence_folder / repetition['folder'] / record['image']).read_bytes(), regions)
        detector = {'first_scene': [], 'checkpoint': [], 'success': []}
        for repetition in evidence:
            detector['first_scene'].append(features(repetition, repetition['prefix'][0], checkpoint['checkpoint_regions']))
            detector['checkpoint'].append(features(repetition, repetition['prefix'][-1], checkpoint['checkpoint_regions']))
            detector['success'].append(features(repetition, repetition['suffix'][-1], checkpoint['success_regions'])[0])
        threshold = .25 if game == 'lake' else .15
        checkpoint_threshold = .20 if game == 'lake' else .15
        for stage in ('first_scene', 'checkpoint'):
            if max(feature_distance(left, right) for left, right in zip(*detector[stage])) > checkpoint_threshold:
                raise ValueError('Repeated reference state exceeds the declared rendering tolerance: ' + stage)
        positive_distance = max(feature_distance(left, right) for left in detector['success'] for right in detector['success'])
        negative_distance = min(feature_distance(actual, expected) for repetition in evidence
            for record in repetition['prefix'] + repetition['suffix'][:-1]
            for actual in features(repetition, record, checkpoint['success_regions']) for expected in detector['success'])
        wrong_checkpoint_distance = min(min(max(feature_distance(actual, expected)
            for actual, expected in zip(features(repetition, record, checkpoint['checkpoint_regions']), candidate))
            for candidate in detector['checkpoint']) for repetition in evidence for record in repetition['prefix'][:-1])
        if positive_distance > threshold or negative_distance <= threshold or wrong_checkpoint_distance <= checkpoint_threshold:
            raise ValueError(f'Reference validation lacks a positive/negative margin: {positive_distance}, {negative_distance}, {wrong_checkpoint_distance}')
        accepted_images = {record['sha256'] for record in review['games'][game]['ending_images']}
        if accepted_images != {row['suffix'][-1]['sha256'] for row in evidence}:
            raise ValueError('Visual review does not cover both exact reference endings')
        negative = sorted({record['sha256'] for repetition in evidence
            for record in repetition['prefix'] + repetition['suffix'][:-1]})
        detector_path = root / (game + '-private-detector.json')
        write_json(detector_path, detector)
        checkpoint.pop('suffix')
        checkpoint.update(accepted=True, independent_adjudication=False, fresh_reference_repetitions=2,
            first_scene_regions=[row['prefix'][0]['sha256'] for row in evidence],
            checkpoint_hashes=[row['prefix'][-1]['sha256'] for row in evidence],
            success_hashes=[row['suffix'][-1]['sha256'] for row in evidence], negative_success_hashes=negative,
            detector_path=str(detector_path), detector_sha256=digest(detector_path),
            success_threshold=threshold, checkpoint_threshold=checkpoint_threshold,
            detector_validation={'maximum_cross_positive_distance': positive_distance,
                'minimum_negative_success_distance': negative_distance,
                'minimum_wrong_checkpoint_distance': wrong_checkpoint_distance},
            reference_suffix_inputs=len(first['suffix']), reference_evidence_sha256=digest(evidence_folder / 'reference-results.json'),
            acceptance_sha256=digest(review_path), prefix_observations=[
                {'path': str((evidence_folder / first['folder'] / record['image']).relative_to(root)),
                 'sha256': record['sha256']} for record in first['prefix'][:-1]])
        checkpoints[game] = checkpoint
    source_files = sorted((source / 'validation/collection-c2-20261015/lakebench').glob('*.py'))
    source_files.append(source / 'requirements.txt')
    # Original pilot snapshots included this supplement. Hash it when present,
    # while allowing current source trees to use the Pillow pin in requirements.txt.
    pilot_requirements = source / 'requirements-diagnostic32.txt'
    if pilot_requirements.is_file():
        source_files.append(pilot_requirements)
    source_files += [source / 'scripts' / name for name in (
        'diagnostic32.py', 'diagnostic32_environment.py', 'launch_diagnostic32.py',
        'bind_diagnostic32.py', 'diagnostic32_images.py', 'flashadventure_environment.py', 'cluster_diagnostic32.sbatch')]
    order = [row['id'] for row in assignments()]
    first_wave = ['lake-deepseek-baseline-r1', 'lake-qwen-reminder-r1',
                  'office-deepseek-execution-r1', 'office-qwen-subgoal-r1']
    remainder = [identity for identity in order if identity not in first_wave]
    random.Random(20261018).shuffle(remainder)
    manifest = {'schema_version': 1, 'id': BATCH,
        'purpose': 'Exploratory matched-checkpoint assistance pilot; not full-game scores or an ability ranking',
        'assignments': assignments(), 'execution_order': first_wave + remainder,
        'decision_limit': 100, 'settle_ms': 750, 'max_output_tokens': 16384, 'history': 12, 'effort': 'low',
        'request_timeout': 600, 'pool_usd': '1.25', 'total_usd': '40', 'max_extra_attempts': 20,
        'spending_guard_basis': 'Implementation guard within the discussed approximately $20-40 pilot estimate; not target spend or recycled funds',
        'paid_judging_included': False, 'models': {key: {'id': model, 'provider': provider}
            for key, (model, provider) in MODELS.items()}, 'checkpoints': checkpoints,
        'implementation_hashes': {str(path.relative_to(source)): digest(path) for path in source_files},
        'success_validation': 'Screenshot-only 10x7 BOX RGB templates with white-contrast-normalized L1 tolerance, calibrated on two reviewed reference positives and all preceding reference negatives; narrow provisional detector, not independent ground truth',
        'prefix_history_policy': 'Identical fixed chronological setup observations on the first model request only; later notes and last 12 actions are model-maintained',
        'setup_inputs_counted_separately': True,
        'execution_assistance_scope': 'Fixed UI-landmark center snapping within radius 12, not an execution oracle; no selection of a correct target'}
    checked_manifest(manifest)
    write_json(root / 'protocol.json', manifest)
    approval = {'id': BATCH, 'approved': True, 'episodes': 32,
        'owner_authorization': 'start with the 32-probe pilot on the server.',
        'execution_environment': 'cluster_slurm', 'protocol_sha256': digest(root / 'protocol.json'),
        'ledger_path': str(root / 'ledger.sqlite'), 'total_usd': '40',
        'scope': 'Two checkpoints, two exact models, four conditions, two repetitions; no sealed episode continuation',
        'funds_are_new_scoped_guard_not_prior_pool_reset': True}
    write_json(root / 'approval.json', approval)
    print(json.dumps({'protocol_sha256': approval['protocol_sha256'], 'episodes': 32, 'paid_calls': 0}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--office-reference', type=Path, required=True)
    parser.add_argument('--lake-reference', type=Path, required=True)
    parser.add_argument('--acceptance', type=Path, required=True)
    options = parser.parse_args()
    bind(options.campaign, options.source,
         {'office': options.office_reference, 'lake': options.lake_reference}, options.acceptance)
