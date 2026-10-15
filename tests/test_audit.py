import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from lakebench.audit import audit_run
from lakebench.core import request_messages
from lakebench.metrics import terminal_run_status


class AuditTests(unittest.TestCase):
    def test_terminal_feedback_trace_and_corruption(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            config={'mode':'model','width':800,'height':480,'crop':[0,0,800,480],'steps':1,
                    'condition':'notes','history':12,'invalid_action_policy':'feedback'}
            (root/'config.json').write_text(json.dumps(config))
            usage={'input_tokens':1,'output_tokens':2,'total_tokens':3,'cost':.01}
            (root/'summary.json').write_text(json.dumps({'status':'action_budget','actions_executed':0,
                'decisions_received':1,'invalid_actions':1,'estimated_cost_usd':.01,**{key:usage[key] for key in ('input_tokens','output_tokens','total_tokens')}}))
            (root/'checkpoint.json').write_text('{"actions_executed":0,"decisions_received":1}')
            entry={'step':0,'executed':False,'decision_recorded':True,'action_error':{'message':'invalid'},'action':{'kind':'invalid'}}
            for phase in ('before','after'):
                name='0000-'+phase+'.png'
                (root/name).write_bytes(b'fixture image')
                entry[phase]=name
                entry[phase+'_sha256']=hashlib.sha256(b'fixture image').hexdigest()
            (root/'steps.jsonl').write_text(json.dumps(entry)+'\n')
            (root/'responses.jsonl').write_text(json.dumps({'step':0,'usage':usage})+'\n')
            messages=request_messages(b'',{'width':800,'height':480},[],'','notes')
            (root/'0000-request.json').write_text(json.dumps({'system':messages[0]['content'],
                'state':json.loads(messages[1]['content'][0]['text']),'image':'0000-before.png'}))
            result=audit_run(root)
            self.assertTrue(result['integrity_verified'],result['issues'])
            (root/'summary.json').rename(root/'progress.json')
            observation = {'schema_version':1,'kind':'scheduler_interrupted','run':root.name,
                'trial':root.parent.name,'job_id':'123','scheduler_state':'FAILED','squeue_rows':[],
                'sacct_rows':[['123','FAILED','00:00:04','75:0']]}
            (root/'interruption.json').write_text(json.dumps(observation))
            (root/'checkpoint.json').write_text('{"actions_executed":0,"decisions_received":0}')
            result = audit_run(root)
            self.assertTrue(result['integrity_verified'], result['issues'])
            self.assertEqual(result['stop_reason'], 'scheduler_interrupted')
            self.assertEqual(terminal_run_status(root), 'scheduler_interrupted')
            self.assertIn('stale_checkpoint:decisions_received', result['warnings'])
            (root/'checkpoint.json').write_text('{"actions_executed":0,"decisions_received":2}')
            self.assertFalse(audit_run(root)['integrity_verified'])
            with self.assertRaisesRegex(ValueError, 'evidence audit'):
                terminal_run_status(root)
            (root/'checkpoint.json').write_text('{"actions_executed":0,"decisions_received":0}')
            observation['scheduler_state'] = 'RUNNING'
            (root/'interruption.json').write_text(json.dumps(observation))
            with self.assertRaisesRegex(ValueError, 'interruption evidence'):
                audit_run(root)
            observation['scheduler_state'] = 'FAILED'
            (root/'interruption.json').write_text(json.dumps(observation))
            (root/'0000-after.png').write_bytes(b'changed')
            result=audit_run(root)
            self.assertFalse(result['integrity_verified'])
            self.assertIn('image_hash_mismatch:0:after',result['issues'])

    def test_reject_live_run(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError,'terminal summary'):
                audit_run(Path(directory))


if __name__ == '__main__':
    unittest.main()
