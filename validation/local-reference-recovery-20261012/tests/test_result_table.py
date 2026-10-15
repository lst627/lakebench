import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.result_table import RESULT_FIELDS, main, reportable_model_result, result_row


class ResultTableTests(unittest.TestCase):
    def test_valid_row_is_exported_while_pending_row_is_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'manifest.json'
            output = root / 'results.json'
            manifest.write_text(json.dumps({'runs':[
                {'trial':'pending', 'run':'missing', 'evaluation_validity':'pending_recovery'},
                {'trial':'valid', 'run':'reviewed', 'evaluation_validity':'valid_model_trial'}]}))
            row = dict.fromkeys(RESULT_FIELDS)
            row.update(trial='valid', comparison_scope='full_budget')
            with patch('sys.argv', ['result_table', '--manifest', str(manifest), '--output', str(output)]), \
                    patch('scripts.result_table.result_row', return_value=row) as reader, patch('builtins.print'):
                main()
            reader.assert_called_once_with('valid', Path('reviewed'), None)
            self.assertEqual([entry['trial'] for entry in json.loads(output.read_text())['rows']], ['valid'])
            self.assertEqual(len(output.with_suffix('.csv').read_text().splitlines()), 2)

    def test_pending_recovery_needs_no_scored_artifacts_for_main_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'manifest.json'
            output = root / 'results.json'
            entries = [{'trial':validity, 'run':str(root / validity), 'evaluation_validity':validity}
                       for validity in ('operator_error', 'infrastructure_failure', 'pending_recovery', 'review_required')]
            manifest.write_text(json.dumps({'runs':entries}))
            with patch('sys.argv', ['result_table', '--manifest', str(manifest), '--output', str(output)]), \
                    patch('scripts.result_table.result_row') as reader, patch('builtins.print'):
                main()
            reader.assert_not_called()
            self.assertEqual(json.loads(output.read_text())['rows'], [])
            self.assertEqual(output.with_suffix('.csv').read_text().strip(), ','.join(RESULT_FIELDS))

    def test_unknown_disposition_and_missing_valid_artifacts_are_not_silently_hidden(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'manifest.json'
            output = root / 'results.json'
            for validity, error in [('typo', ValueError), ('valid_model_trial', FileNotFoundError)]:
                manifest.write_text(json.dumps({'runs':[{'trial':'trial', 'run':str(root / 'missing'),
                                                        'evaluation_validity':validity}]}))
                with patch('sys.argv', ['result_table', '--manifest', str(manifest), '--output', str(output)]), \
                        self.subTest(validity=validity), self.assertRaises(error):
                    main()
                self.assertFalse(output.exists())

    def test_development_export_still_reads_excluded_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'manifest.json'
            manifest.write_text(json.dumps({'runs':[{'trial':'pending', 'run':str(root / 'missing'),
                                                   'evaluation_validity':'pending_recovery'}]}))
            with patch('sys.argv', ['result_table', '--manifest', str(manifest), '--output', str(root / 'out.json'),
                                   '--include-development-records']), self.assertRaises(FileNotFoundError):
                main()

    def test_main_report_excludes_operational_failures_and_unreviewed_trials(self):
        full = {'comparison_scope': 'full_budget'}
        self.assertTrue(reportable_model_result(full, 'valid_model_trial'))
        for validity in ('operator_error', 'infrastructure_failure', 'pending_recovery', 'review_required'):
            self.assertFalse(reportable_model_result(full, validity))
        for scope in ('infrastructure_interrupted_prefix', 'recovered_infrastructure_interrupted_prefix'):
            self.assertFalse(reportable_model_result({'comparison_scope': scope}, 'valid_model_trial'))
        with self.assertRaises(ValueError):
            reportable_model_result(full, 'typo')

    def test_recovered_results_and_genuine_reviewed_model_stops_remain_visible(self):
        for scope in ('recovered_full_budget', 'verified_completion', 'early_stop'):
            self.assertTrue(reportable_model_result({'comparison_scope': scope}, 'valid_model_trial'))

    def test_recovery_aggregates_ancestry_and_labels_it_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root/'source/20261011-parent'
            child = root/'recovery/20261011-child'
            parent.mkdir(parents=True)
            child.mkdir(parents=True)
            config = {'model':'deepseek/test','steps':1000,'effort':'low'}
            metrics = {'review_complete':True,'budget_unit':'decision_turns','completion':{'verified':False},
                'action_budget':1000,'decision_turns':1000,
                'progress_at_review':{'lower_percent':5,'upper_percent':5},'progress_auc':{'lower_percent':1,'upper_percent':5},
                'review_coverage_percent':100,'rubric_id':'fixture','rubric_version':'1','rubric_sha256':'abc','annotations_sha256':'def'}
            (parent/'config.json').write_text(json.dumps(config))
            (child/'config.json').write_text(json.dumps(config | {'steps':501,'resume_run':'/remote/source/20261011-parent'}))
            for folder, count, status, cost, seconds in [(parent,499,'error',.3,60),(child,501,'action_budget',.2,40)]:
                (folder/'summary.json').write_text(json.dumps({'status':status,'decisions_received':count,
                    'actions_executed':count,'invalid_actions':0,'estimated_cost_usd':cost,'play_seconds':seconds}))
                (folder/'audit.json').write_text('{"integrity_verified":true}')
            (child/'responses.jsonl').write_text('{"status":"completed"}\n')
            (child/'metrics-v1.json').write_text(json.dumps(metrics))
            result = result_row('recovery', child, root)
            self.assertEqual(result['comparison_scope'], 'recovered_full_budget')
            self.assertEqual(result['returned_decisions'], 1000)
            self.assertEqual(result['executed_actions'], 1000)
            self.assertEqual(result['declared_budget'], 1000)
            self.assertEqual(result['recovery_segments'], 1)
            self.assertAlmostEqual(result['recorded_cost_usd'], .5)
            self.assertEqual(result['play_seconds'], 100)
            (child/'metrics-v1.json').write_text(json.dumps(metrics | {'decision_turns':501}))
            with self.assertRaisesRegex(ValueError, 'Cumulative'):
                result_row('recovery', child, root)
            (child/'metrics-v1.json').write_text(json.dumps(metrics))
            (parent/'config.json').write_text(json.dumps(config | {'effort':'high'}))
            with self.assertRaisesRegex(ValueError, 'mixes'):
                result_row('recovery', child, root)

    def test_interrupted_prefix_is_not_full_budget_and_private_fields_are_omitted(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            files={
                'config.json':{'model':'deepseek/test','mode':'model','steps':1000,'env_file':'/private/key.env'},
                'summary.json':{'status':'model_no_action','decisions_received':42,'actions_executed':41,'invalid_actions':0,
                                'estimated_cost_usd':.03,'error':'private-account-id'},
                'audit.json':{'integrity_verified':True},
                'metrics-v1.json':{'review_complete':True,'budget_unit':'decision_turns','completion':{'verified':False},
                    'progress_at_review':{'lower_percent':0,'upper_percent':0},'progress_auc':{'lower_percent':0,'upper_percent':0},
                    'review_coverage_percent':100,'rubric_id':'fixture','rubric_version':'1','rubric_sha256':'abc','annotations_sha256':'def'}
            }
            for name,value in files.items(): (folder/name).write_text(json.dumps(value))
            (folder/'responses.jsonl').write_text('{"status":"failed"}\n')
            result=result_row('trial',folder)
            self.assertEqual(set(result) | {'evaluation_validity'}, set(RESULT_FIELDS))
            self.assertEqual(result['comparison_scope'],'infrastructure_interrupted_prefix')
            self.assertNotIn('private-account-id',json.dumps(result))
            self.assertNotIn('/private/key.env',json.dumps(result))
            self.assertNotIn(str(folder.resolve()),json.dumps(result))
            (folder/'summary.json').rename(folder/'progress.json')
            (folder/'audit.json').write_text('{"integrity_verified":true,"outcome_source":"interruption.json"}')
            result = result_row('trial', folder)
            self.assertEqual(result['comparison_scope'], 'infrastructure_interrupted_prefix')
            self.assertEqual(result['stop_reason'], 'scheduler_interrupted')
            (folder/'audit.json').write_text('{"integrity_verified":false}')
            with self.assertRaises(ValueError): result_row('trial',folder)


if __name__ == '__main__':
    unittest.main()
