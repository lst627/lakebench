from pathlib import Path
import re
import unittest


class PublicDocumentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]

    def test_readme_is_a_five_game_landing_page(self):
        readme = (self.root / 'README.md').read_text()
        self.assertLessEqual(len(readme.splitlines()), 120)
        self.assertLessEqual(len(readme.split()), 700)
        for game in ('The Lake', 'Arles', 'The Mill', 'Theatre', 'Seasons'):
            self.assertIn(game, readme)
        self.assertNotIn('eight-game', readme.lower())
        self.assertIn('--mode probe', readme)
        # Paid execution is enabled by supplying a key; the quickstart must show
        # the unified rollout/grade/diagnose commands.
        for command in ('lakebench.cli rollout', 'lakebench.cli grade', 'lakebench.cli diagnose'):
            self.assertIn(command, readme)
        self.assertIn('OPENROUTER_API_KEY', readme)
        self.assertNotIn('currently locked', readme)
        for destination in ('RUBRICS.md', 'docs/USAGE.md', 'HANDOFF.md'):
            self.assertIn(destination, readme)

    def test_literature_review_is_not_published(self):
        self.assertFalse((self.root / 'docs/RELATED_WORK.md').exists())
        for name in ('README.md', 'RUBRICS.md', 'docs/USAGE.md', 'HANDOFF.md', 'reports/README.md'):
            self.assertNotIn('RELATED_WORK.md', (self.root / name).read_text())

    def test_current_docs_distinguish_outcome_targets_from_implementation(self):
        rubric = (self.root / 'RUBRICS.md').read_text()
        self.assertIn('rule-based outcomes, LLM-based process ratings', rubric)
        self.assertIn('outcome detectors are not implemented', rubric)
        self.assertEqual(rubric.count('**Rule-based target;'), 2)
        self.assertIn('does not retroactively create missing observations', rubric)

    def test_documentation_local_links_resolve(self):
        for name in ('README.md', 'RUBRICS.md', 'docs/USAGE.md', 'HANDOFF.md', 'reports/README.md'):
            path = self.root / name
            for target in re.findall(r'\]\(([^\s)]+)\)', path.read_text()):
                if target.startswith('#') or '://' in target:
                    continue
                self.assertTrue((path.parent / target.split('#')[0]).exists(), (name, target))


if __name__ == '__main__':
    unittest.main()
