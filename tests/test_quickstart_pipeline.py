"""Offline end-to-end check of `grade --judge` -> `diagnose`.

No network and no paid call: the judge sender is a fake that returns a valid
verdict for whatever packet it is handed. This exercises the same packaging,
WebP conversion, approval, ledger, review storage, and aggregation paths the
quickstart uses.
"""
import json
import tempfile
import unittest
from pathlib import Path

from lakebench import judge_pipeline
from lakebench.diagnosis import DIMENSIONS
from lakebench.judge import judge_spec
from lakebench.judge_evidence import digest
from io import BytesIO

from PIL import Image


def png_bytes(value):
    """A real 800x480 game-crop image, which the outcome detector requires."""
    buffer = BytesIO()
    Image.new('RGB', (800, 480), (value, value, value)).save(buffer, format='PNG')
    return buffer.getvalue()


def summarize(run, url, decisions=4):
    (run / 'config.json').write_text(json.dumps({
        'mode': 'model', 'url': url, 'model': 'player/model', 'provider_only': 'player/provider',
        'crop': [0, 0, 1, 1], 'settle_ms': 750}))
    (run / 'summary.json').write_text(json.dumps({
        'status': 'action_budget', 'actions_executed': decisions,
        'decisions_received': decisions, 'estimated_cost_usd': 0.01}))
    rows = []
    for index in range(decisions):
        row = {'step': index, 'decision_recorded': True, 'executed': True,
               'action': {'kind': 'click', 'x': 0, 'y': 0, 'milliseconds': 50, 'note': 'open the drawer'}}
        for role, value in (('before', 10 + index), ('after', 20 + index)):
            name = f'{index:04d}-{role}.png'
            data = png_bytes(value)
            (run / name).write_bytes(data)
            row[role], row[role + '_sha256'] = name, digest(data)
        rows.append(row)
    (run / 'steps.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))


class FakeJudge:
    """Return a minimally valid verdict for every packet, without a network call."""

    def __init__(self):
        self.calls = 0

    def __call__(self, payload):
        self.calls += 1
        schema = payload['messages'][0]['content']
        user = json.loads(payload['messages'][1]['content'][0]['text'])
        packet = user['packet']
        packet_id = packet['packet_id']
        case_id = packet['case_id']
        packet_hash = user['packet_sha256']
        start, end = packet['core_start'], packet['core_end']
        events = []
        for dimension in DIMENSIONS:
            events.append({
                'dimension': dimension, 'anchor_decision': start,
                'start_decision': start, 'end_decision': end,
                'puzzle_key': 'fishing_rig', 'score': 3,
                'evidence_refs': [f'd{start:04d}_before', f'd{start:04d}_after'],
                'rationale': 'Synthetic offline fixture; not a behavioral gold example.',
                'unjustified_repeat_decisions': [],
                'ui_attempt_decisions': [start] if dimension == 'interface_control' else [],
                'ui_success_decisions': [start] if dimension == 'interface_control' else []})
        verdict = {'schema_version': 1, 'case_id': case_id, 'packet_id': packet_id,
                   'packet_sha256': packet_hash,
                   'dimensions': [{'dimension': d, 'status': 'scored', 'context_sufficient': True,
                                   'note': 'Synthetic offline fixture'} for d in DIMENSIONS],
                   'events': events, 'outcome_suggestions': [], 'ending_visible': False,
                   'ending_evidence_refs': [], 'limitations': ['Synthetic offline fixture']}
        return {'id': 'fake-response', 'model': 'google/gemini-3.8-flash',
                'usage': {'cost': 0.0001, 'total_tokens': 10},
                'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(verdict)}}]}


class QuickstartPipelineTests(unittest.TestCase):
    def test_grade_runs_the_rule_based_outcome_detector(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games, grade
            summarize(run, games.GAMES['the-lake'].url)
            result = grade.grade_run(run, game='the-lake')
            detector = result['outcome_detector']
            self.assertEqual(detector['status'], 'scan_completed')
            self.assertEqual(detector['frames_evaluated'], 4)
            self.assertFalse(detector['completion_verified'])

    def test_grade_judge_then_diagnose_produces_process_scores(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = root / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['the-lake'].url)
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='the-lake', sender=sender)
            self.assertGreater(sender.calls, 0)
            self.assertEqual(summary['completed_new_reviews'], sender.calls)
            profile = summary['process']['profile']
            for dimension in DIMENSIONS:
                self.assertEqual(profile[dimension]['scored'], sender.calls)
                self.assertEqual(profile[dimension]['mean_0_4'], 3.0)
            self.assertEqual(json.loads(json.dumps(summary))['process']['profile'], profile)
            stored = judge_pipeline.load_verdicts(run)
            self.assertEqual(len(stored), sender.calls)
            from lakebench.diagnosis import report
            again = report(run)
            self.assertEqual(again['profile']['interface_control']['mean_0_4'], 3.0)


if __name__ == '__main__':
    unittest.main()
