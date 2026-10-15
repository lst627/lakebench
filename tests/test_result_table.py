import json
from pathlib import Path
import tempfile
import unittest

from scripts.result_table import result_row


class ResultTableTests(unittest.TestCase):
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
