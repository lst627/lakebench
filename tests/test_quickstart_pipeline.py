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
from unittest.mock import patch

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


def summarize(run, url, decisions=4, status='action_budget'):
    (run / 'config.json').write_text(json.dumps({
        'mode': 'model', 'url': url, 'model': 'player/model', 'provider_only': 'player/provider',
        'crop': [0, 0, 1, 1], 'settle_ms': 750}))
    (run / 'summary.json').write_text(json.dumps({
        'status': status, 'actions_executed': decisions,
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
        puzzle_key = packet['outcome_rubric']['milestones'][0]['id']
        events = []
        for dimension in DIMENSIONS:
            events.append({
                'dimension': dimension, 'anchor_decision': start,
                'start_decision': start, 'end_decision': end,
                'puzzle_key': puzzle_key, 'score': 3,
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
    def test_nonterminal_episode_leaves_no_partial_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['arles'].url, status='running')
            with self.assertRaisesRegex(ValueError, 'not a terminal model outcome'):
                judge_pipeline.judge_run(run, game='arles', sender=FakeJudge())
            self.assertFalse((run / 'judge' / 'bundle').exists())

    def test_cost_budget_is_a_terminal_process_judge_episode(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['arles'].url, status='estimated_cost_budget')
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='arles', sender=sender)
            self.assertTrue(summary['full_coverage'])
            self.assertGreater(sender.calls, 0)

    def test_resume_preserves_partial_raw_bundle_and_rebuilds_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['arles'].url, status='estimated_cost_budget')
            partial = run / 'judge' / 'bundle'
            partial.mkdir(parents=True)
            (partial / 'judge-spec.json').write_text('{}')
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='arles', sender=sender, resume=True)
            self.assertTrue(summary['full_coverage'])
            self.assertTrue((run / 'judge' / 'bundle.incomplete-001' / 'judge-spec.json').is_file())

    def test_resume_converts_complete_raw_bundle_after_transport_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games, prepare_transport
            summarize(run, games.GAMES['the-lake'].url)
            with patch.object(prepare_transport, 'convert', side_effect=RuntimeError('transport interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'transport interrupted'):
                    judge_pipeline.judge_run(run, game='the-lake', sender=FakeJudge())
            self.assertTrue((run / 'judge' / 'bundle' / 'manifest.json').is_file())
            self.assertFalse((run / 'judge' / 'bundle-webp').exists())
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='the-lake', sender=sender, resume=True)
            self.assertTrue(summary['full_coverage'])
            self.assertGreater(sender.calls, 0)

    def test_resume_rejects_early_transport_manifest_and_rebuilds(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games, prepare_transport
            summarize(run, games.GAMES['the-lake'].url)
            with patch.object(prepare_transport, 'convert', side_effect=RuntimeError('transport interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'transport interrupted'):
                    judge_pipeline.judge_run(run, game='the-lake', sender=FakeJudge())
            webp = run / 'judge' / 'bundle-webp'
            webp.mkdir()
            (webp / 'manifest.json').write_bytes((run / 'judge' / 'bundle' / 'manifest.json').read_bytes())
            (webp / 'packets').mkdir()
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='the-lake', sender=sender, resume=True)
            self.assertTrue(summary['full_coverage'])
            self.assertTrue((run / 'judge' / 'bundle-webp.incomplete-001' / 'manifest.json').is_file())
            self.assertGreater(sender.calls, 0)

    def test_interrupted_transport_never_publishes_final_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games, prepare_transport
            summarize(run, games.GAMES['the-lake'].url)
            with patch.object(prepare_transport, '_encode_one', side_effect=RuntimeError('encoding interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'encoding interrupted'):
                    judge_pipeline.judge_run(run, game='the-lake', sender=FakeJudge())
            self.assertFalse((run / 'judge' / 'bundle-webp' / 'manifest.json').exists())

    def test_resume_refuses_corrupted_transport_with_paid_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary) / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['the-lake'].url)
            judge_pipeline.judge_run(run, game='the-lake', sender=FakeJudge())
            webp = run / 'judge' / 'bundle-webp'
            asset = next((webp / 'assets').glob('*.webp'))
            asset.write_bytes(b'corrupted')
            sender = FakeJudge()
            with self.assertRaisesRegex(SystemExit, 'incomplete but has paid-judge state'):
                judge_pipeline.judge_run(run, game='the-lake', sender=sender, resume=True)
            self.assertEqual(sender.calls, 0)
            self.assertTrue((webp / 'approval.json').is_file())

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

    def test_rejected_packet_does_not_discard_the_rest_of_the_batch(self):
        """One malformed verdict must not throw away a whole cell's paid reviews."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = root / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['the-lake'].url, decisions=16)

            class PoisonFirstPacket(FakeJudge):
                def __call__(self, payload):
                    user = json.loads(payload['messages'][1]['content'][0]['text'])
                    if user['packet']['core_start'] == 1:
                        self.calls += 1
                        # 'Invalid opportunity span': the end reaches past core_end.
                        packet = user['packet']
                        payload_verdict = {'schema_version': 1, 'case_id': packet['case_id'],
                            'packet_id': packet['packet_id'], 'packet_sha256': user['packet_sha256'],
                            'dimensions': [{'dimension': d, 'status': 'scored', 'context_sufficient': True,
                                            'note': 'Synthetic offline fixture'} for d in DIMENSIONS],
                            'events': [{'dimension': d, 'anchor_decision': packet['core_end'],
                                        'start_decision': packet['core_start'],
                                        'end_decision': packet['core_end'] + 5,
                                        'puzzle_key': 'fishing_rig', 'score': 3,
                                        'evidence_refs': [f"d{packet['core_start']:04d}_before"],
                                        'rationale': 'Synthetic malformed fixture',
                                        'unjustified_repeat_decisions': [],
                                        'ui_attempt_decisions': [], 'ui_success_decisions': []}
                                       for d in DIMENSIONS],
                            'outcome_suggestions': [], 'ending_visible': False,
                            'ending_evidence_refs': [], 'limitations': ['Synthetic malformed fixture']}
                        return {'id': 'fake-response', 'model': 'google/gemini-3.8-flash',
                                'usage': {'cost': 0.0001, 'total_tokens': 10},
                                'choices': [{'finish_reason': 'stop',
                                             'message': {'content': json.dumps(payload_verdict)}}]}
                    return super().__call__(payload)

            sender = PoisonFirstPacket()
            summary = judge_pipeline.judge_run(run, game='the-lake', sender=sender)
            self.assertEqual(summary['total_packets'], 2)
            self.assertEqual(summary['judged_packets'], 1)
            self.assertFalse(summary['full_coverage'])
            self.assertEqual(len(summary['rejected_packets']), 1)
            self.assertIn('rejected', summary['coverage_warning'])
            self.assertEqual(len(judge_pipeline.load_verdicts(run)), 1)

    def test_resume_reuses_stored_approval_without_rebuilding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = root / 'runs' / 'trial'
            run.mkdir(parents=True)
            from lakebench import games
            summarize(run, games.GAMES['the-lake'].url)
            sender = FakeJudge()
            summary = judge_pipeline.judge_run(run, game='the-lake', sender=sender)
            self.assertEqual(summary['completed_new_reviews'], sender.calls)
            again = judge_pipeline.judge_run(run, game='the-lake', sender=FakeJudge(), resume=True)
            self.assertEqual(again['cached_reviews'], summary['completed_new_reviews'])
            self.assertEqual(again['completed_new_reviews'], 0)


if __name__ == '__main__':
    unittest.main()
