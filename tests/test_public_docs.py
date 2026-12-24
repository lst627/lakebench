"""Keep the live documentation aligned with registered games and detectors."""

import json
from pathlib import Path
import re
import unittest

from lakebench import games


ROOT = Path(__file__).resolve().parents[1]
LIVE_DOCS = (
    'README.md', 'BROWSER_GAMES.md', 'CLUSTER.md', 'METRICS.md',
    'MILESTONES.md', 'PROTOCOL.md', 'PUBLISHING.md', 'RUBRICS.md',
    'docs/LIMITATIONS.md', 'docs/USAGE.md', 'reports/README.md',
)


class PublicDocumentationTests(unittest.TestCase):
    def test_current_game_table_matches_registry(self):
        browser = (ROOT / 'BROWSER_GAMES.md').read_text()
        rows = re.findall(r'^\| (Cube Escape: [^|]+) \| (https://[^|]+) \|$', browser, re.M)
        self.assertEqual({(title.strip(), url.strip()) for title, url in rows},
                         {(game.title, game.url) for game in games.GAMES.values()})

    def test_scored_counts_match_registered_specs(self):
        readme = (ROOT / 'README.md').read_text()
        row = re.search(r'^\| Scored milestones \|([^\n]+)$', readme, re.M)
        self.assertIsNotNone(row)
        published = [int(value) for value in re.findall(r'\d+', row.group(1))]
        actual = []
        for game in games.GAMES.values():
            spec = json.loads((ROOT / game.outcome_spec).read_text())
            actual.append(sum(milestone['kind'] != 'not_supported'
                              for milestone in spec['milestones']))
        self.assertEqual(published, actual)

    def test_milestone_status_matches_registered_specs(self):
        inventory = (ROOT / 'MILESTONES.md').read_text()
        for game in games.GAMES.values():
            title = game.title.removeprefix('Cube Escape: ')
            section = re.search(r'^## ' + re.escape(title) +
                                r' \(\d+ milestones\)\n(.*?)(?=^## |\Z)',
                                inventory, re.M | re.S)
            self.assertIsNotNone(section, game.key)
            rows = dict(re.findall(
                r'^\| \d+ \| `([^`]+)` \| .* \| (ready|not built|unsupported) \|$',
                section.group(1), re.M))
            spec = json.loads((ROOT / game.outcome_spec).read_text())
            self.assertEqual(set(rows), {m['id'] for m in spec['milestones']})
            for milestone in spec['milestones']:
                if milestone['kind'] == 'not_supported':
                    self.assertNotEqual(rows[milestone['id']], 'ready')
                else:
                    self.assertEqual(rows[milestone['id']], 'ready')

    def test_local_links_in_live_docs_resolve(self):
        for name in LIVE_DOCS:
            path = ROOT / name
            for target in re.findall(r'\]\(([^\s)]+)\)', path.read_text()):
                if target.startswith(('#', 'http://', 'https://', 'mailto:')):
                    continue
                local = target.split('#', 1)[0]
                self.assertTrue((path.parent / local).exists(), (name, target))


if __name__ == '__main__':
    unittest.main()
