import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lakebench.package_judge_bundle import episode_player_cost


class MultiSegmentCostTest(TestCase):
    def test_interrupted_middle_segment_uses_saved_step_usage(self):
        with TemporaryDirectory() as temporary:
            folders = [Path(temporary) / str(i) for i in range(3)]
            for folder in folders:
                folder.mkdir()
                (folder / 'steps.jsonl').write_text('')
            (folders[0] / 'summary.json').write_text(json.dumps({'estimated_cost_usd': 17.3375}))
            (folders[1] / 'steps.jsonl').write_text('\n'.join(json.dumps({
                'decision_recorded': True, 'usage': {'cost': value}})
                for value in (40.0, 6.0645635)))
            (folders[2] / 'summary.json').write_text(json.dumps({'estimated_cost_usd': 5.2342315}))
            self.assertEqual(episode_player_cost(folders), 68.636295)

    def test_unpriced_interrupted_decision_fails_closed(self):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / 'steps.jsonl').write_text(json.dumps({'decision_recorded': True, 'usage': {}}))
            with self.assertRaisesRegex(ValueError, 'no priced usage'):
                episode_player_cost([folder])
