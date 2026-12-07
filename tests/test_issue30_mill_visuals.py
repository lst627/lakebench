import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lakebench.outcome_judge import judge


class MillVisualReferenceTest(TestCase):
    def test_each_visual_rule_uses_its_own_positive_and_rejects_prior_state(self):
        workspace = Path(__file__).resolve().parents[3]
        spec = json.loads((Path(__file__).resolve().parents[1] / 'rubrics/core-five-v1-draft/'
                           'outcome-judge-the-mill-v1.0.2.json').read_text())
        base = workspace / 'runs/local-mill-guided-reference-v1/20261014T022651Z-4ba387c2'
        resume = workspace / 'runs/local-mill-guided-reference-v1-resume1/20261014T051852Z-db7f33e1'
        heldout = workspace / 'local-only/issue30-mill-template-audit'
        cases = {
            'stove_lit': ([base / '0011-after.png', heldout / 'v16-0015-stove-after.png'],
                          base / '0010-after.png'),
            'cabinet_open': ([base / '0022-after.png', heldout / 'v16-0095-cabinet-after.png'],
                             base / '0021-after.png'),
            'basement_access': ([base / '0176-after.png'], base / '0175-after.png'),
            'white_cube_activated': ([resume / '0227-after.png'], resume / '0226-after.png'),
            'black_cube_activated': ([resume / '0275-after.png'], resume / '0268-after.png'),
        }
        if any(not frame.is_file() for positives, negative in cases.values()
               for frame in [*positives, negative]):
            self.skipTest('Saved Mill reference or V16 audit frame unavailable')
        for milestone, (positives, negative) in cases.items():
            one = dict(spec, milestones=[m for m in spec['milestones'] if m['id'] == milestone])
            for frame, expected in [(p, 'achieved') for p in positives] + [(negative, 'not_achieved')]:
                with self.subTest(milestone=milestone, frame=frame.name), TemporaryDirectory() as temporary:
                    (Path(temporary) / '0000-after.png').write_bytes(frame.read_bytes())
                    result = judge(temporary, one)
                    self.assertEqual(result['milestones'][milestone]['status'], expected)
