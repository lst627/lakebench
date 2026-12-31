"""Large title and recipe text must not count as acquired item labels."""
from pathlib import Path
from shutil import copyfile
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

    def test_seasons_bulletin_note_does_not_count_as_collected_egg(self):
        spec = outcome_judge.spec_for_game('seasons')
        spec['milestones'] = [m for m in spec['milestones'] if m['id'] == 'spring_egg']
        root = Path(__file__).resolve().parents[1]
        bulletin = root / 'tests/fixtures/seasons-bulletin-egg.png'
        egg = root / 'tests/fixtures/seasons-spring-egg-other-run.png'
        with TemporaryDirectory() as directory:
            frames = Path(directory)
            copyfile(bulletin, frames / '0000-after.png')
            copyfile(egg, frames / '0001-after.png')
            # OCR can miss Harvey's name while still reading "egg".
            with patch.object(outcome_judge, 'label_text',
                              side_effect=['can i eat egg', 'uncooked egg']):
                result = outcome_judge.judge(frames, spec)
        self.assertEqual(result['milestones'],
                         {'spring_egg': {'status': 'achieved', 'first_step': 1}})

    def test_seasons_radio_piece_does_not_count_as_summer_lamp_piece(self):
        spec = outcome_judge.spec_for_game('seasons')
        spec['milestones'] = [m for m in spec['milestones']
                              if m['id'] == 'summer_lamp_fragment']
        root = Path(__file__).resolve().parents[1]
        radio = root / 'tests/fixtures/seasons-spring-radio-photo-piece.png'
        lamp = root / 'rubrics/core-five-v1-draft/templates/seasons-summer-lamp-photo-piece.png'
        with TemporaryDirectory() as directory:
            frames = Path(directory)
            copyfile(radio, frames / '0000-after.png')
            copyfile(lamp, frames / '0001-after.png')
            with patch.object(outcome_judge, 'label_text', return_value='photo piece'):
                result = outcome_judge.judge(frames, spec)
        self.assertEqual(result['milestones'],
                         {'summer_lamp_fragment': {'status': 'achieved', 'first_step': 1}})

    def test_theatre_title_and_recipe_do_not_count_as_rewards(self):
        self.check_hits('theatre', {'first_white_cube', 'screwdriver_reward', 'guest_blood'},
                        ['cube escape theatre', 'screwdriver cocktail vodka',
                         'bloody mary 1x 2x blood bld 1α', 'screwdriver',
                         'white cube', 'blood'],
                        {'first_white_cube': {'status': 'achieved', 'first_step': 4},
                         'screwdriver_reward': {'status': 'achieved', 'first_step': 3},
                         'guest_blood': {'status': 'achieved', 'first_step': 5}})


if __name__ == '__main__':
    unittest.main()
