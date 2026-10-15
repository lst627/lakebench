import copy
import hashlib
import json
import os
import getpass
from dataclasses import replace
from pathlib import Path
import signal
import struct
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import zlib

import httpx2
from openai import OpenAI

from lakebench.__main__ import run
from lakebench.calibration_smoke import SmokeTransport, approved_contract, check_endpoint
from lakebench.calibration_recovery import recovery_contract
from lakebench.episode_recovery import prepare_slurm_recovery
from lakebench.core import feedback_request_payload, request_messages
from lakebench.protocol import validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger

ROOT = Path(__file__).resolve().parents[1]


class CalibrationSmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.proposal = json.loads((ROOT/'experiments/calibration-c1-proposal.json').read_text())
        self.proposal['games'][0]['url'] = (ROOT/'tests/fixture.html').as_uri()
        self.protocol = self.root/'protocol.json'
        self.protocol.write_text(json.dumps(self.proposal))
        self.approval = self.root/'approval.json'
        self.approval.write_text(json.dumps({'approved':True, 'batch_id':'lakebench-calibration-c1',
            'protocol_sha256':hashlib.sha256(self.protocol.read_bytes()).hexdigest(), 'total_cap_usd':20, 'smoke_cap_usd':1,
            'ledger_path':str(self.root/'ledger.sqlite')}))
        self.contract = approved_contract(self.protocol, self.approval)
        pools = {name:value/1_000_000_000 for name,value in validate_manifest(self.contract.manifest()).items()}
        self.ledger = SpendLedger.create(self.root/'ledger.sqlite', self.contract.sha256, 20, pools)
        self.accounting = RequestAccounting(self.ledger, 'smoke', '.2')

    def payload(self):
        def chunk(kind, data):
            return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data))
        image = b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',800,480,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(bytes(801*480)))+chunk(b'IEND',b'')
        args = self.contract.args('unused')
        messages = request_messages(image, {'width':800,'height':480}, [], '', 'notes',
            {'actions_used':0,'actions_remaining':25}, explicit_action_schema=True)
        return feedback_request_payload(args.model, messages, args.max_output_tokens, args.effort, args.provider_only)

    def request(self, payload):
        wire = copy.deepcopy(payload)
        wire.update(wire.pop('extra_body'))
        return httpx2.Request('POST','https://openrouter.ai/api/v1/responses',json=wire)

    def test_approval_and_protocol_drift_are_rejected(self):
        self.assertTrue(self.contract.metadata()['paid_execution_authorized'])
        self.approval.write_text(self.approval.read_text()+'\n')
        with self.assertRaises(PermissionError):
            self.contract.check_approval()
        self.protocol.write_text(self.protocol.read_text()+'\n')
        with self.assertRaises(ValueError):
            self.contract.args('unused')

    def test_transport_requires_reservation_and_never_resends_an_attempt(self):
        handler = Mock(return_value=httpx2.Response(200,json={}))
        transport = SmokeTransport(self.contract,self.accounting,httpx2.MockTransport(handler))
        payload = self.payload()
        with self.assertRaises(PermissionError):
            transport.handle_request(self.request(payload))
        handler.assert_not_called()
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.ledger.reserve('smoke','fixture:0',0,digest,'.2')
        transport.handle_request(self.request(payload))
        with self.assertRaises(PermissionError):
            transport.handle_request(self.request(payload))
        handler.assert_called_once()
        with self.assertRaises(ValueError):
            transport.handle_request(self.request(payload | {'model':'unapproved-model'}))

    def test_endpoint_cost_and_capability_bounds(self):
        data={'data':{'id':self.contract.model_id,'architecture':{'input_modalities':['text','image']},
            'endpoints':[{'tag':'deepinfra/fp8','context_length':1048576,'max_completion_tokens':131072,
                'supported_parameters':['reasoning','structured_outputs'],
                'pricing':{'prompt':'0.00000014','completion':'0.00000042'}}]}}
        self.assertLess(float(check_endpoint(data,self.contract)['maximum_request_usd']),.2)
        changed=copy.deepcopy(data)
        next(row for row in changed['data']['endpoints'] if row['tag']=='deepinfra/fp8')['pricing']['prompt']='1'
        with self.assertRaises(ValueError):
            check_endpoint(changed,self.contract)

    def review(self):
        source=self.root/'smoke-evidence'
        source.mkdir()
        summary=source/'summary.json'
        summary.write_text(json.dumps({'decisions_received':25,'status':'action_budget'}))
        path=self.root/'review.json'
        path.write_text(json.dumps({'verdict':'pass','protocol_sha256':self.contract.sha256,
            'smoke_run_path':str(source),'summary_sha256':hashlib.sha256(summary.read_bytes()).hexdigest(),
            'decisions_received':25,'budget_settled_nano_usd':0,
            'checks':dict.fromkeys(('fresh_start','efficiency_prompt','decision_counters','provider_and_reasoning',
                'image_input_and_game_controls','usage_accounting','termination_at_smoke_cap','no_unresolved_costs'),True)}))
        return path

    def primary(self, review):
        return approved_contract(self.protocol,self.approval,phase='primary',model=self.proposal['models'][0]['id'],
                                 game=self.proposal['games'][0]['id'],review=review)

    def test_primary_requires_review_and_preserved_campaign_spending(self):
        with self.assertRaises(PermissionError):
            self.primary(None)
        contract=self.primary(self.review())
        accounting=RequestAccounting(self.ledger,contract.pool,'.2')
        args=contract.args('unused')
        self.assertEqual((args.steps,args.estimated_cost_budget),(1000,2))
        contract.validate_runtime(args,accounting)
        self.ledger.reserve('smoke','unexpected:0',0,'a'*64,'.2')
        with self.assertRaisesRegex(PermissionError,'preserve reviewed smoke'):
            contract.validate_runtime(args,accounting)

    def test_primary_rejects_changed_review_and_undeclared_model(self):
        review=self.review()
        contract=self.primary(review)
        with self.assertRaises(ValueError):
            approved_contract(self.protocol,self.approval,phase='primary',model='unapproved/model',game='the-lake',review=review)
        review.write_text(review.read_text()+'\n')
        with self.assertRaises(PermissionError):
            contract.check_approval()

    def test_primary_runs_through_scoped_transport_with_1000_visible_decisions(self):
        self.contract=self.primary(self.review())
        self.accounting=RequestAccounting(self.ledger,self.contract.pool,'.2')
        self.test_scoped_transport_runs_the_actual_smoke_episode_offline()

    def test_approved_primary_recovery_keeps_contract_pool_and_counters(self):
        base = self.primary(self.review())
        accounting = RequestAccounting(self.ledger, base.pool, '.2')
        source_args = base.args(self.root / 'runs')
        source_calls, resumed_calls = [], []

        def response(kind):
            action = {'kind': kind, 'x': None, 'y': None, 'end_x': None, 'end_y': None,
                      'key': None, 'milliseconds': 0, 'note': 'fixture', 'memory': ''}
            return httpx2.Response(200, json={'id': 'fixture-' + kind, 'object': 'response', 'created_at': 0,
                'status': 'completed', 'model': source_args.model, 'output': [{'id': 'message', 'type': 'message',
                'role': 'assistant', 'status': 'completed', 'content': [{'type': 'output_text',
                'text': json.dumps(action), 'annotations': []}]}],
                'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2, 'cost': .001}})

        def source_handler(request):
            source_calls.append(json.loads(request.content))
            os.kill(os.getpid(), signal.SIGTERM)
            return response('wait')

        def factory(contract, handler, timeout):
            return OpenAI(api_key='offline-only', base_url='https://openrouter.ai/api/v1', max_retries=0,
                http_client=httpx2.Client(transport=SmokeTransport(contract, accounting, httpx2.MockTransport(handler)),
                                         timeout=timeout, trust_env=False))

        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', return_value='ready'):
            receipt = run(source_args, accounting=accounting, contract=base,
                          client_factory=lambda timeout: factory(base, source_handler, timeout))
        source = Path(receipt.source)
        log = self.root / 'logs/source-123.log'
        log.parent.mkdir()
        log.write_text(f'Run: {source}\n')
        row = f'123|{getpass.getuser()}|COMPLETED|{self.root}|{log}\n'
        with patch('lakebench.slurm_recovery.subprocess.run', side_effect=[
                SimpleNamespace(stdout=''), SimpleNamespace(stdout=row)]):
            permit, _ = prepare_slurm_recovery(source, accounting, '123', self.root)
        contract = recovery_contract(base, permit)
        runtime = permit.args(self.root / 'recovery')
        self.assertEqual(runtime.steps, 999)
        self.assertIsNone(runtime.token_budget)
        self.assertEqual(contract.metadata(), base.metadata())
        contract.validate_runtime(runtime, accounting)
        with self.assertRaises(PermissionError):
            contract.validate_runtime(base.args('unused'), accounting)
        with self.assertRaises(PermissionError):
            contract.validate_dispatch(accounting)
        changed = copy.copy(runtime)
        changed.steps += 1
        with self.assertRaises(ValueError):
            contract.validate_runtime(changed, accounting)

        def resumed_handler(request):
            resumed_calls.append(json.loads(request.content))
            return response('done')

        def review(prompt):
            self.assertIn('Inspect restored.png', prompt)
            self.assertFalse(resumed_calls)
            return 'continue'

        def resumed_factory(timeout):
            target = next((self.root / 'recovery').glob('20*'))
            return factory(replace(contract, target=str(target)), resumed_handler, timeout)

        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', side_effect=review):
            resumed = run(runtime, accounting=accounting, contract=contract, recovery_permit=permit,
                          client_factory=resumed_factory)
        self.assertEqual((len(source_calls), len(resumed_calls)), (1, 1))
        state = json.loads(resumed_calls[0]['input'][1]['content'][0]['text'])
        self.assertEqual((state['actions_used'], state['actions_remaining']), (1, 999))
        summary = json.loads((Path(resumed.source) / 'summary.json').read_text())
        self.assertEqual(summary['cumulative']['decisions_received'], 2)
        self.assertAlmostEqual(summary['cumulative']['estimated_cost_usd'], .002)
        self.assertEqual(self.ledger.snapshot()['pools'][base.pool]['held_nano_usd'], 0)

    def test_scoped_transport_runs_the_actual_smoke_episode_offline(self):
        args=self.contract.args(self.root/'runs')
        action={'kind':'done','x':None,'y':None,'end_x':None,'end_y':None,'key':None,'milliseconds':0,'note':'fixture','memory':''}
        handler=Mock(return_value=httpx2.Response(200,json={'id':'fixture','object':'response','created_at':0,
            'status':'completed','model':args.model,'output':[{'id':'message','type':'message','role':'assistant',
            'status':'completed','content':[{'type':'output_text','text':json.dumps(action),'annotations':[]}]}],
            'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2,'cost':.001}}))
        def factory(timeout):
            return OpenAI(api_key='offline-only',base_url='https://openrouter.ai/api/v1',max_retries=0,
                http_client=httpx2.Client(transport=SmokeTransport(self.contract,self.accounting,httpx2.MockTransport(handler)),
                                         timeout=timeout,trust_env=False))
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'offline-only'}), patch('builtins.input',return_value='ready'):
            receipt=run(args,accounting=self.accounting,contract=self.contract,client_factory=factory)
        handler.assert_called_once()
        summary=json.loads((Path(receipt.source)/'summary.json').read_text())
        self.assertEqual(summary['decisions_received'],1)
        self.assertEqual(summary['status'],'completion_claim_unverified')
        wire=json.loads(handler.call_args.args[0].content)
        state=json.loads(wire['input'][1]['content'][0]['text'])
        self.assertEqual(state['actions_remaining'],args.steps)
