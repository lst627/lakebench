"""Matched pilot arithmetic; visual labels retain their declared review status."""
import hashlib
import json
from pathlib import Path

from .judge_evidence import image_bytes, trajectory_stats
from .metrics import compute_metrics, load_trajectory, verify_evidence


def summarize_cases(cases, checkpoints=(100, 250, 500, 1000)):
    if not cases or len({case['id'] for case in cases}) != len(cases):
        raise ValueError('Unique nonempty case identities are required')
    if any(type(case['decisions']) is not int or not 1 <= case['decisions'] <= 1000 for case in cases):
        raise ValueError('Recorded decision counts must remain within the declared pilot ceiling')
    models = {case['model'] for case in cases}
    benchmarks = sorted({case['benchmark'] for case in cases})
    if len(models) != 2 or len(benchmarks) != 2:
        raise ValueError('This pilot compares two exact models across two benchmark subsets')
    results = []
    for benchmark in benchmarks:
        selected = [case for case in cases if case['benchmark'] == benchmark]
        games = {case['game'] for case in selected}
        if len(games) != 2:
            raise ValueError('Each declared pilot subset contains two games')
        pairs = {(case['model'], case['game']) for case in selected}
        if len(pairs) != len(selected) or pairs != {(model, game) for model in models for game in games}:
            raise ValueError('Each benchmark needs the complete declared model-by-game pilot matrix')
        at_budget = []
        for budget in checkpoints:
            successes = unknown = 0
            for case in selected:
                completed = case['completion']['verified']
                if completed is not None and type(completed) is not bool:
                    raise ValueError('Completion must be true, false or unknown')
                if completed is None:
                    unknown += 1
                elif completed:
                    first = case['completion'].get('actions_to_verified_completion')
                    if type(first) is not int or not 1 <= first <= case['decisions']:
                        raise ValueError('A positive ending needs an in-trajectory decision')
                    successes += int(first <= budget)
            at_budget.append({'decision_budget': budget, 'assigned_episodes': len(selected),
                              'reviewed_successes': successes, 'unknown_episodes': unknown,
                              'success_rate_lower': successes / len(selected),
                              'success_rate_upper': (successes + unknown) / len(selected)})
        results.append({'benchmark': benchmark, 'games': sorted(games), 'models': sorted(models),
                        'episodes': len(selected), 'outcomes_by_budget': at_budget,
                        'uncompleted_episodes_are_not_solution_lengths': True})
    return {'benchmarks': results, 'cross_game_milestone_average': None,
            'can_establish_benchmark_wide_difficulty_order': False,
            'reason': 'Two selected games per benchmark and one episode per model/game; descriptive pilot, not independent repeated trials',
            'no_success_does_not_prove_equal_difficulty': True}


def score_review(workspace, repository, case, review):
    if review['case_id'] != case['id']:
        raise ValueError('Review identity mismatch')
    run = (Path(workspace) / case['run']).resolve()
    initial, records = load_trajectory(run)
    stats = trajectory_stats(records)
    if (len(records), stats['executed_inputs']) != (case['decisions'], case['inputs']):
        raise ValueError('Review source counters changed')
    for source, entry in records:
        for role in ('before', 'after'):
            image_bytes(source, entry, role)
    rubric_path = Path(repository) / review['rubric']
    rubric = json.loads(rubric_path.read_text())
    annotations = review['annotations']
    metrics = compute_metrics(rubric, annotations, initial, records, 1000, run)
    supports = [verify_evidence(item, initial, records, len(records), run)
                for item in review['supporting_evidence']]
    if not supports:
        raise ValueError('A reviewed outcome needs retained visible evidence')
    observed = {item['id']: item['status'] for item in metrics['milestones']}
    return {'id': case['id'], 'benchmark': case['benchmark'], 'game': case['game'], 'model': case['model'],
            'decisions': len(records), 'executed_inputs': stats['executed_inputs'],
            'terminal_status': json.loads((run / 'summary.json').read_text())['status'],
            'completion': metrics['completion'], 'review_status': review['review_status'],
            'review_method': review['review_method'], 'visual_coverage': review['visual_coverage'],
            'completion_rationale': review['completion_rationale'],
            'milestones': {'rubric_id': rubric['id'], 'rubric_version': rubric['version'],
                           'progress_semantics': review['progress_semantics'], 'total': len(observed),
                           'achieved': sum(status == 'achieved' for status in observed.values()),
                           'unknown': sum(status == 'unknown' for status in observed.values()),
                           'statuses': observed, 'bounds_percent': metrics['progress_at_review']},
            'mechanical_diagnostics': {'invalid_actions': stats['rejected_decisions'],
                 'invalid_action_percent': 100 * stats['rejected_decisions'] / len(records),
                 'adjacent_identical_command_candidates': len(stats['adjacent_identical_action_candidate_decisions']),
                 'identical_command_and_before_image_candidates': len(stats['adjacent_identical_action_and_before_hash_candidates']),
                 'longest_identical_command_streak': stats['longest_identical_action_streak'],
                 'not_semantic_process_ratings': True},
            'verified_image_hashes': 2 * len(records), 'evidence': supports,
            'rubric_sha256': hashlib.sha256(rubric_path.read_bytes()).hexdigest(),
            'review_sha256': hashlib.sha256(json.dumps(review,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
