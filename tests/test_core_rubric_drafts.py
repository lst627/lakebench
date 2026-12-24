import json
from pathlib import Path
import re
import unittest

from lakebench.metrics import validate_rubric


class CoreRubricDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parent.parent
        cls.folder = cls.root / 'rubrics' / 'core-five-v1-draft'
        cls.manifest = json.loads((cls.folder / 'manifest.json').read_text())

    def test_scope_is_the_five_completed_games(self):
        identities = [game['id'] for game in self.manifest['games']]
        self.assertEqual(set(identities), {'the-lake', 'arles', 'the-mill', 'theatre', 'seasons'})
        self.assertEqual(len(identities), 5)

    def test_canonical_document_maps_current_dimensions_and_games(self):
        self.assertEqual(self.manifest['specification'], 'RUBRICS.md')
        document = (self.root / self.manifest['specification']).read_text()
        process = json.loads((self.root / self.manifest['process_rubric']).read_text())
        for dimension in process['dimensions']:
            self.assertIn('`' + dimension['id'] + '`', document)
        for game in self.manifest['games']:
            self.assertIn(game['rubric'], document)
            rubric = json.loads((self.root / game['rubric']).read_text())
            filename_label = '`' + Path(game['rubric']).name + '`'
            row = next(line for line in document.splitlines() if filename_label in line)
            self.assertEqual(int(row.split('|')[2].strip()), len(rubric['milestones']))
        self.assertIn('`completion.verified`', document)
        self.assertIn('`progress_at_review`', document)
        self.assertIn('not additional rubric', document)
        for path in ('README.md', 'PROTOCOL.md', 'reports/README.md'):
            self.assertIn('RUBRICS.md', (self.root / path).read_text())

    def test_canonical_document_code_links_resolve(self):
        document = (self.root / self.manifest['specification']).read_text()
        for target in re.findall(r'\]\(([^\s)]+)\)', document):
            if target.startswith('#'):
                continue
            filename, _, anchor = target.partition('#')
            path = self.root / filename
            self.assertTrue(path.exists(), target)
            if anchor.startswith('L'):
                line = path.read_text().splitlines()[int(anchor[1:]) - 1]
                if path.suffix == '.py':
                    self.assertTrue(line.startswith(('def ', 'class ', 'SYSTEM_PROMPT =')), target)

    def test_outcome_drafts_are_scorer_compatible_and_versioned_separately(self):
        identities = set()
        total = 0
        for game in self.manifest['games']:
            rubric = json.loads((self.root / game['rubric']).read_text())
            milestones = validate_rubric(rubric)
            identity = (rubric['id'], rubric['version'])
            self.assertNotIn(identity, identities)
            identities.add(identity)
            self.assertTrue(rubric['id'].startswith('lakebench-core-'))
            self.assertIn('draft', rubric['version'])
            self.assertIn('draft', rubric['status'])
            self.assertTrue(all(milestone['weight'] == 1 for milestone in milestones))
            self.assertIn('ending', {milestone['id'] for milestone in milestones})
            self.assertTrue((self.root / game['audit']).is_file())
            total += len(milestones)
        self.assertEqual(total, 94)

    def test_structural_validation_is_not_a_semantic_freeze(self):
        checks = self.manifest['validation']
        for name in ('per_milestone_frame_annotation_complete',
                     'positive_and_negative_examples_adjudicated',
                     'process_reviewer_agreement_checked',
                     'timing_and_audio_acceptance_complete',
                     'final_budgets_approved', 'frozen'):
            self.assertIs(checks[name], False)

    def test_theatre_uses_first_ending_not_post_ending_total(self):
        theatre = next(game for game in self.manifest['games'] if game['id'] == 'theatre')
        audit = json.loads((self.root / theatre['audit']).read_text())
        self.assertEqual(theatre['reference_inputs_through_ending'], audit['inputs_through_ending'])
        self.assertEqual(audit['executed_inputs'] - audit['inputs_through_ending'], 1)

    def test_process_dimensions_have_complete_behavioral_anchors(self):
        rubric = json.loads((self.root / self.manifest['process_rubric']).read_text())
        self.assertEqual(rubric['score_scale'], [0, 1, 2, 3, 4])
        self.assertEqual(len(rubric['dimensions']), 6)
        identities = [dimension['id'] for dimension in rubric['dimensions']]
        self.assertEqual(len(identities), len(set(identities)))
        for dimension in rubric['dimensions']:
            self.assertTrue(dimension['opportunity'])
            self.assertEqual(set(dimension['anchors']), {'0', '1', '2', '3', '4'})
            self.assertTrue(all(dimension['anchors'].values()))
            self.assertTrue(dimension['do_not_penalize'])

    def test_private_reasoning_and_self_report_are_not_required_evidence(self):
        rubric = json.loads((self.root / self.manifest['process_rubric']).read_text())
        self.assertIs(rubric['private_reasoning_required'], False)
        self.assertIs(rubric['self_report_is_sufficient'], False)
        self.assertIs(rubric['verbosity_rewarded'], False)
        self.assertIn('score null', rubric['no_opportunity'])
        self.assertIn('score null', rubric['missing_or_ambiguous_evidence'])

    def test_example_cannot_be_mistaken_for_real_evidence(self):
        example = json.loads((self.folder / 'process-annotation-example.json').read_text())
        self.assertIs(example['example_only'], True)
        self.assertIs(example['evidence_is_synthetic'], True)
        self.assertIs(example['private_chain_of_thought_included'], False)
        rubric = json.loads((self.folder / 'process.json').read_text())
        dimension_ids = {dimension['id'] for dimension in rubric['dimensions']}
        for opportunity in example['opportunities']:
            self.assertIn(opportunity['dimension'], dimension_ids)
            self.assertIn(opportunity['score'], rubric['score_scale'])
            self.assertLessEqual(opportunity['start_decision'], opportunity['end_decision'])
            self.assertTrue(all(reference['sha256'] is None for reference in opportunity['evidence_refs']))


if __name__ == '__main__':
    unittest.main()
