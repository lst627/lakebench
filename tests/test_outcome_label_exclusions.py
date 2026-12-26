"""Large title and recipe text must not count as acquired item labels."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lakebench import outcome_judge


class LabelContextTests(unittest.TestCase):
    def check_hits(self, game, milestone_ids, texts, expected):
        spec = outcome_judge.spec_for_game(game)
        spec['milestones'] = [m for m in spec['milestones'] if m['id'] in milestone_ids]
        with TemporaryDirectory() as directory:
            frames = Path(directory)
            for step in range(len(texts)):
                (frames / f'{step:04d}-after.png').write_bytes(b'fixture')
            with patch.object(outcome_judge, 'label_text',
                              side_effect=lambda path: texts[int(path.name[:4])]):
                result = outcome_judge.judge(frames, spec)
        self.assertEqual(result['milestones'], expected)

    def test_mill_title_does_not_count_as_white_cube(self):
        self.check_hits('the-mill', {'white_cube'},
                        ['rusty lake cube escape the mill', 'white cube'],
                        {'white_cube': {'status': 'achieved', 'first_step': 1}})

    def test_seasons_title_does_not_count_as_spring_cube(self):
        self.check_hits('seasons', {'spring_cube'},
                        ['rusty lake cube escape seasons more cube escape', 'black cube'],
                        {'spring_cube': {'status': 'achieved', 'first_step': 1}})

    def test_theatre_title_and_recipe_do_not_count_as_rewards(self):
        self.check_hits('theatre', {'first_white_cube', 'screwdriver_reward'},
                        ['cube escape theatre', 'screwdriver cocktail vodka',
                         'screwdriver', 'white cube'],
                        {'first_white_cube': {'status': 'achieved', 'first_step': 3},
                         'screwdriver_reward': {'status': 'achieved', 'first_step': 2}})


if __name__ == '__main__':
    unittest.main()
