import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from playwright.sync_api import Page

from lakebench.__main__ import run


ROOT = Path(__file__).resolve().parents[1]


class ManualReferenceReplayTests(unittest.TestCase):
    def test_rejects_model_fresh_and_accounted_use(self):
        for changes in ({'mode': 'model'}, {'resume_run': None}, {'resume_storage_from': '/tmp/source'}):
            args = SimpleNamespace(**({'mode': 'manual', 'resume_run': '/tmp/source',
                'resume_storage_from': None, 'manual_reference_fast_replay': True} | changes))
            with self.assertRaisesRegex(ValueError, 'restricted'):
                run(args)
        args = SimpleNamespace(mode='manual', resume_run='/tmp/source', resume_storage_from=None,
                               manual_reference_fast_replay=True)
        with self.assertRaisesRegex(ValueError, 'restricted'):
            run(args, accounting=object())

    def test_replays_inputs_and_explicit_waits_without_operator_deliberation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(mode='manual', model=None, url=(ROOT / 'tests/fixture.html').as_uri(),
                headless=True, skip_setup=True, width=900, height=600, crop=[100, 80, 600, 400],
                steps=2, minutes=1, token_budget=1000, max_output_tokens=100, history=12,
                settle_ms=30, condition='notes', output=str(root / 'source'), env_file='/dev/null')
            with patch('builtins.input', side_effect=[
                    '{"kind":"click","x":250,"y":180,"milliseconds":50}',
                    '{"kind":"wait","milliseconds":80}']):
                run(args)
            source = next((root / 'source').iterdir())
            log = source / 'steps.jsonl'
            entries = [json.loads(line) for line in log.read_text().splitlines()]
            for entry in entries:
                entry['decision_seconds'] = 123
            log.write_text(''.join(json.dumps(entry) + '\n' for entry in entries))
            before = log.read_bytes()
            args.resume_run = str(source)
            args.output = str(root / 'restore')
            args.manual_reference_fast_replay = True
            observed = []
            original_wait = Page.wait_for_timeout

            def bounded_wait(page, milliseconds):
                self.assertNotEqual(milliseconds, 123000)
                observed.append(milliseconds)
                return original_wait(page, milliseconds)

            with patch.object(Page, 'wait_for_timeout', bounded_wait), patch('builtins.input', side_effect=['ready', 'continue-replay', 'continue', 'q']):
                run(args)
            restored = next((root / 'restore').iterdir())
            self.assertEqual((source / 'final.png').read_bytes(), (restored / 'restored.png').read_bytes())
            self.assertEqual(log.read_bytes(), before)
            self.assertTrue({50, 80, 30} <= set(observed))
            metadata = json.loads((restored / 'restoration.json').read_text())
            self.assertEqual(metadata['omitted_operator_deliberation_seconds'], 246)
            self.assertEqual(json.loads((restored / 'summary.json').read_text())['prior_actions'], 2)


if __name__ == '__main__':
    unittest.main()
