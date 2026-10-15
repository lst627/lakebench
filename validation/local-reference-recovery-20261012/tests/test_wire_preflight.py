import base64
import json
import os
from pathlib import Path
import struct
import unittest
import zlib
from unittest.mock import patch

import httpx2

from lakebench.calibration import CalibrationContract, calibration_args
from lakebench.config import create_client
from lakebench.core import EFFICIENCY_INSTRUCTION, decide, feedback_request_payload, request_messages


class WirePreflightTests(unittest.TestCase):
    def test_network_requests_are_locked_without_approval(self):
        with patch.dict(os.environ, {'OPENROUTER_API_KEY':'offline-test-key'}), \
                patch.object(httpx2.HTTPTransport, 'handle_request', side_effect=AssertionError('Network transport reached')):
            with create_client() as client:
                with self.assertRaisesRegex(PermissionError, 'disabled'):
                    client.responses.create(model='must-not-run', input='test')

    def test_real_transport_cannot_be_injected_as_a_dry_run(self):
        with self.assertRaisesRegex(ValueError, 'offline MockTransport'):
            create_client(mock_transport=object())

    def test_actual_serialized_requests_include_efficiency_and_remaining_budget(self):
        draft = json.loads((Path(__file__).resolve().parents[1]/'experiments/efficiency-v4-draft.json').read_text())
        player = draft['player']
        self.assertTrue(player['efficient'])
        self.assertEqual(player['efficiency_instruction'], EFFICIENCY_INSTRUCTION)
        self.assertEqual(player['decision_ceiling'], 1000)
        self.assertEqual(player['crop'][2:], [800,480])
        self.assertFalse(draft['transport']['allow_fallbacks'])
        self.assertTrue(draft['transport']['require_parameters'])
        self.check_serialized_requests(player, draft['models'], draft['transport']['sdk_retries'])

    def test_calibration_and_smoke_serialize_their_declared_settings(self):
        path = Path(__file__).resolve().parents[1]/'experiments/calibration-c1-proposal.json'
        proposal = json.loads(path.read_text())
        player = proposal['settings']
        self.assertFalse(proposal['paid_execution_authorized'])
        self.assertTrue(player['efficient'])
        self.assertEqual(player['efficiency_instruction'], EFFICIENCY_INSTRUCTION)
        self.assertEqual(player['decision_ceiling'], 1000)
        self.assertEqual(player['image_detail'], 'high')
        self.assertFalse(player['provider_fallbacks'])
        self.assertTrue(player['require_parameters'])
        for candidate in proposal['models']:
            for game in proposal['games']:
                args = calibration_args(path, candidate['id'], game['id'], 'unused')
                contract = CalibrationContract.compile(path, candidate['id'], game['id'])
                self.check_compiled_calibration(args, player, candidate, contract)
        smoke = proposal['smoke']
        candidates = [candidate for candidate in proposal['models'] if candidate['id'] == smoke['model']]
        self.assertEqual(len(candidates), 1)
        self.assertEqual(smoke['decision_ceiling'], 25)
        args = calibration_args(path, smoke['model'], smoke['game'], 'unused', smoke=True)
        contract = CalibrationContract.compile(path, smoke['model'], smoke['game'], 'smoke')
        self.check_compiled_calibration(args, player, candidates[0], contract)

    def check_compiled_calibration(self, args, declared, candidate, contract):
        self.assertEqual(vars(args), vars(contract.args('unused')))
        player = declared | {'condition':args.condition, 'decision_ceiling':args.steps,
            'max_output_tokens':args.max_output_tokens, 'explicit_action_schema':args.explicit_action_schema,
            'invalid_action_policy':args.invalid_action_policy, 'token_limit_feedback':args.token_limit_feedback}
        self.assertEqual(args.crop, declared['crop'])
        self.assertEqual((args.width, args.height), tuple(declared['viewport']))
        self.assertTrue(args.efficient)
        compiled_candidate = {'id':args.model, 'provider_only':args.provider_only, 'effort':args.effort}
        self.assertEqual(compiled_candidate, {key:candidate[key] for key in compiled_candidate})
        self.check_serialized_requests(player, [compiled_candidate], declared['sdk_retries'], contract)

    def check_serialized_requests(self, player, candidates, sdk_retries, contract=None):
        ceiling = player['decision_ceiling']
        def png_chunk(kind, payload):
            return struct.pack('!I',len(payload)) + kind + payload + struct.pack('!I',zlib.crc32(kind+payload))

        image = (b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR',struct.pack('!IIBBBBB',800,480,8,0,0,0,0))
                 + png_chunk(b'IDAT',zlib.compress(bytes(801*480))) + png_chunk(b'IEND',b''))
        for candidate in candidates:
            model, provider = candidate['id'], candidate['provider_only']
            for used in (0, 1, ceiling - 1):
                captured = []

                def handler(request):
                    body = json.loads(request.content)
                    captured.append(body)
                    action = {'kind':'wait','x':None,'y':None,'end_x':None,'end_y':None,
                              'key':None,'milliseconds':50,'note':'fixture','memory':'fixture memory'}
                    return httpx2.Response(200, json={'id':'resp_fixture','object':'response',
                        'created_at':0,'status':'completed','model':model,
                        'output':[{'id':'msg_fixture','type':'message','role':'assistant','status':'completed',
                                   'content':[{'type':'output_text','text':json.dumps(action),'annotations':[]}]}],
                        'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2}})

                messages = request_messages(image, {'width':800,'height':480}, [], 'fixture memory', player['condition'],
                    {'actions_used':used,'actions_remaining':player['decision_ceiling']-used}, explicit_action_schema=player['explicit_action_schema'])
                if contract is not None:
                    payload = feedback_request_payload(model, messages, player['max_output_tokens'], candidate['effort'], provider)
                    contract.validate_request(payload, used, ceiling - used)
                    with self.assertRaises(ValueError):
                        contract.validate_request(payload | {'model':'undeclared-model'}, used, ceiling - used)
                    with self.assertRaises(ValueError):
                        contract.validate_request(payload, used, ceiling - used + 1)
                with self.subTest(model=model, used=used), patch.dict(os.environ, {'OPENROUTER_API_KEY':'offline-test-key'}):
                    with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                        self.assertEqual(client.max_retries, sdk_retries)
                        action, record = decide(client, model, messages, player['max_output_tokens'], candidate['effort'],
                                                player['invalid_action_policy'], player['token_limit_feedback'], provider)
                    self.assertEqual(action.kind, 'wait')
                    self.assertEqual(len(captured), 1)
                    body = captured[0]
                    self.assertEqual(body['input'], messages)
                    self.assertIn(EFFICIENCY_INSTRUCTION, body['input'][0]['content'])
                    state = json.loads(body['input'][1]['content'][0]['text'])
                    self.assertEqual((state['actions_used'], state['actions_remaining']), (used, ceiling-used))
                    self.assertEqual(state['screenshot_width'], 800)
                    self.assertEqual(state['screenshot_height'], 480)
                    encoded = body['input'][1]['content'][1]['image_url'].split(',',1)[1]
                    self.assertEqual(base64.b64decode(encoded), image)
                    self.assertEqual(body['input'][1]['content'][1]['detail'], 'high')
                    self.assertEqual(body['model'], model)
                    self.assertEqual(body['reasoning'], {'effort':candidate['effort']})
                    self.assertEqual(body['provider'], {'only':[provider],'allow_fallbacks':False,'require_parameters':True})
                    self.assertEqual(record['provider_preferences'], body['provider'])
                    self.assertEqual(body['max_output_tokens'], player['max_output_tokens'])
                    self.assertFalse(body['store'])
                    self.assertEqual(body['text']['format']['type'], 'json_schema')
                    self.assertTrue(body['text']['format']['strict'])


if __name__ == '__main__':
    unittest.main()
