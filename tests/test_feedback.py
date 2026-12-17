import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from lakebench.core import Action, decide, request_messages
from lakebench.__main__ import run
from lakebench.metrics import load_trajectory, compute_metrics


ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))


def payload(**fields):
    return dict(kind="wait", x=None, y=None, end_x=None, end_y=None, key=None,
                milliseconds=50, note="test", memory="kept memory") | fields


def usage_record(**fields):
    return {"usage": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7, "cost": .01}, **fields}


class FeedbackAdapterTests(unittest.TestCase):
    def test_explicit_contract_is_opt_in_and_contains_only_format_example(self):
        args = (b'png', {'width':800,'height':480}, [], '', 'notes')
        normal = request_messages(*args)
        explicit = request_messages(*args, explicit_action_schema=True)
        self.assertEqual(normal[1], explicit[1])
        self.assertNotIn('JSON example:', normal[0]['content'])
        example = json.loads(explicit[0]['content'].split('JSON example: ')[1])
        self.assertEqual(Action.model_validate(example).kind, 'wait')
        self.assertIn('not normalized', explicit[0]['content'])

    def response(self, text, status="completed", output=None):
        return SimpleNamespace(id="response-test", model="requested-model", status=status,
            output_text=text, output=output or [], usage=SimpleNamespace(model_dump=lambda: usage_record()["usage"]))

    def test_usage_and_raw_response_survive_semantic_validation_failure(self):
        client = Mock()
        client.responses.create.return_value = self.response(json.dumps(payload(kind="click")))
        action, record = decide(client, "requested-model", [], 4096, "low", "feedback")
        self.assertIsNone(action)
        self.assertIn("validation_error", record)
        self.assertEqual(record["usage"]["cost"], .01)
        self.assertIsNone(record["raw_action"]["x"])
        client.responses.parse.assert_not_called()

    def test_wire_schema_matches_legacy_sdk_schema(self):
        from openai.lib._parsing._responses import type_to_text_format_param

        client = Mock()
        client.responses.create.return_value = self.response(json.dumps(payload()))
        action, record = decide(client, "requested-model", [], 4096, "low", "feedback")
        self.assertEqual(client.responses.create.call_args.kwargs["text"]["format"], type_to_text_format_param(Action))
        self.assertEqual(action.kind, "wait")
        self.assertEqual(record["action"]["kind"], "wait")

    def test_refusal_and_incomplete_are_not_validation_retries(self):
        refusal = SimpleNamespace(type="message", content=[SimpleNamespace(type="refusal", refusal="Cannot comply")])
        for response, reason in [(self.response("", output=[refusal]), "model_refused"),
                                 (self.response('{"kind":', status="incomplete"), "model_incomplete"),
                                 (self.response(""), "model_no_action")]:
            client = Mock()
            client.responses.create.return_value = response
            action, record = decide(client, "requested-model", [], 4096, invalid_action_policy="feedback")
            self.assertIsNone(action)
            self.assertEqual(record["no_action_reason"], reason)
            self.assertNotIn("validation_error", record)
            self.assertEqual(record["usage"]["total_tokens"], 7)

    def test_failed_invalid_prompt_is_provider_refusal(self):
        client = Mock()
        response = self.response('', status='failed')
        response.error = SimpleNamespace(model_dump=lambda: {'code': 'invalid_prompt', 'message': 'flagged'})
        client.responses.create.return_value = response
        action, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback')
        self.assertIsNone(action)
        self.assertEqual(record['no_action_reason'], 'provider_refusal')
        self.assertEqual(record['response_error']['code'], 'invalid_prompt')

    def test_malformed_json_is_logged_without_guessing_a_fix(self):
        client = Mock()
        client.responses.create.return_value = self.response('not valid JSON')
        action, record = decide(client, "requested-model", [], 4096, invalid_action_policy="feedback")
        self.assertIsNone(action)
        self.assertEqual(record["raw_output"], 'not valid JSON')
        self.assertIn("validation_error", record)

    def test_incomplete_reason_is_preserved(self):
        client = Mock()
        response = self.response('', status='incomplete')
        response.incomplete_details = SimpleNamespace(model_dump=lambda: {'reason':'max_output_tokens'})
        client.responses.create.return_value = response
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback')
        self.assertEqual(record['incomplete_details']['reason'], 'max_output_tokens')

    def test_provider_pin_is_explicit_and_disables_fallbacks(self):
        client = Mock()
        client.responses.create.return_value = self.response(json.dumps(payload()))
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback', provider_only='deepinfra/fp8')
        expected = {'only':['deepinfra/fp8'],'allow_fallbacks':False,'require_parameters':True}
        self.assertEqual(client.responses.create.call_args.kwargs['extra_body'], {'provider':expected})
        self.assertEqual(record['provider_preferences'],expected)

    def test_default_routing_is_not_silently_changed(self):
        client = Mock()
        client.responses.create.return_value = self.response(json.dumps(payload()))
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback')
        self.assertNotIn('extra_body',client.responses.create.call_args.kwargs)
        self.assertIsNone(record['provider_preferences'])

    def test_token_feedback_is_opt_in_and_does_not_override_refusals_or_filters(self):
        client = Mock()
        response = self.response('{"kind":', status='incomplete')
        response.incomplete_details = {'reason':'max_output_tokens'}
        client.responses.create.return_value = response
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback', token_limit_feedback=True)
        self.assertEqual(record['validation_error_kind'], 'output_token_limit')
        self.assertNotIn('no_action_reason', record)
        response.incomplete_details = {'reason':'content_filter'}
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback', token_limit_feedback=True)
        self.assertEqual(record['no_action_reason'], 'model_incomplete')
        self.assertNotIn('validation_error', record)
        response.incomplete_details = {'reason':'max_output_tokens'}
        response.output = [SimpleNamespace(type='message', content=[SimpleNamespace(type='refusal', refusal='Cannot comply')])]
        _, record = decide(client, 'requested-model', [], 4096, invalid_action_policy='feedback', token_limit_feedback=True)
        self.assertEqual(record['no_action_reason'], 'model_refused')


class FeedbackRunTests(unittest.TestCase):
    def args(self, directory, steps=3):
        return SimpleNamespace(mode="model", url=(ROOT/'tests/fixture.html').as_uri(), model="test-model",
            crop=[100,80,600,400], headless=True, skip_setup=True, output=directory, width=900,height=600,
            steps=steps,minutes=1,token_budget=1000,max_output_tokens=100,history=12,settle_ms=50,
            condition="notes",effort="low",efficient=True,invalid_action_policy="feedback")

    def test_provider_refusal_preserves_prefix_and_fails_run(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory, steps=1)
            refused = usage_record(status='failed', response_error={'code': 'invalid_prompt'},
                                   no_action_reason='provider_refusal')
            with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'test-not-used'}), \
                    patch('lakebench.__main__.decide', return_value=(None, refused)):
                with self.assertRaisesRegex(RuntimeError, 'Provider refused'):
                    run(args)
            folder = next(Path(directory).iterdir())
            summary = json.loads((folder / 'summary.json').read_text())
            self.assertEqual(summary['status'], 'provider_refusal')
            self.assertEqual(summary['decisions_received'], 1)
            self.assertEqual(len((folder / 'steps.jsonl').read_text().splitlines()), 1)
            self.assertTrue((folder / 'final.png').exists())

    def test_rejections_consume_turns_preserve_cost_and_resume_axis(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory)
            responses = [(None, usage_record(validation_error="missing coordinates", raw_action=payload(kind="click"))),
                         (Action.model_validate(payload(kind="click", x=999, y=20, memory="discard invalid memory")), usage_record()),
                         (Action.model_validate(payload(kind="click", x=250, y=180)), usage_record())]
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", side_effect=responses) as mocked:
                run(args)
                self.assertEqual(mocked.call_count, 3)
            folder = next(Path(directory).iterdir())
            summary = json.loads((folder/'summary.json').read_text())
            self.assertEqual((summary['decisions_received'], summary['actions_executed'], summary['invalid_actions']), (3, 1, 2))
            self.assertAlmostEqual(summary['estimated_cost_usd'], .03)
            entries = [json.loads(line) for line in (folder/'steps.jsonl').read_text().splitlines()]
            self.assertEqual([entry['executed'] for entry in entries], [False, False, True])
            self.assertEqual(entries[1]['rejected_action']['x'], 999)
            self.assertEqual(entries[0]['before_sha256'], entries[0]['after_sha256'])
            self.assertEqual(entries[1]['before_sha256'], entries[1]['after_sha256'])
            for index in range(3):
                state = json.loads((folder/f'{index:04d}-request.json').read_text())['state']
                self.assertEqual((state['actions_used'], state['actions_remaining']), (index, 3-index))
                self.assertEqual('last_action_error' in state, index > 0)
                self.assertNotIn('discard invalid memory', state['persistent_notes'])
            self.assertEqual(json.loads((folder/'checkpoint.json').read_text()), {'actions_executed':1,'decisions_received':3})
            initial, records = load_trajectory(folder)
            self.assertEqual(len(records), 3)
            rubric = {'schema_version':1,'id':'fixture','version':'1','game':'fixture',
                      'milestones':[{'id':'open','weight':1,'criterion':'fixture opens'}]}
            annotations = {'rubric_id':'fixture','rubric_version':'1','reviewer':'fixture test','reviewed_through_action':3,
                           'milestones':{'open':{'status':'achieved','first_action_exact':True,
                                                'evidence':{'action':3,'image':'0002-after.png'}}}}
            metrics = compute_metrics(rubric, annotations, initial, records, 3)
            self.assertEqual(metrics['executed_actions'], 1)
            self.assertEqual(metrics['invalid_actions'], 2)
            self.assertAlmostEqual(metrics['progress_auc']['lower_percent'], 100/3)
            args.resume_run, args.steps = str(folder), 1
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(Action.model_validate(payload()), usage_record())), \
                    patch("builtins.input", side_effect=lambda prompt: prompt.split("'")[1]):
                run(args)
            resumed = next(path for path in Path(directory).iterdir() if path != folder)
            state = json.loads((resumed/'0000-request.json').read_text())['state']
            self.assertEqual((state['actions_used'], state['actions_remaining']), (3, 1))
            self.assertEqual(state['persistent_notes'], 'kept memory')
            self.assertNotIn('last_action_error', state)
            self.assertEqual((resumed/'initial.png').read_bytes(), (folder/'final.png').read_bytes())
            args.invalid_action_policy = 'stop'
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}):
                with self.assertRaisesRegex(ValueError, 'matching invalid-action policy'):
                    run(args)

    def test_all_invalid_is_bounded_and_final_rejection_survives_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory, steps=2)
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(None, usage_record(validation_error="bad"))) as mocked:
                run(args)
                self.assertEqual(mocked.call_count, 2)
            folder = next(Path(directory).iterdir())
            summary = json.loads((folder/'summary.json').read_text())
            self.assertEqual((summary['status'],summary['decisions_received'],summary['actions_executed']), ('action_budget',2,0))
            args.resume_run, args.steps = str(folder), 1
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(None, usage_record(no_action_reason="model_refused"))) as mocked, \
                    patch("builtins.input", side_effect=lambda prompt: prompt.split("'")[1]):
                run(args)
                self.assertEqual(mocked.call_count, 1)
            resumed = next(path for path in Path(directory).iterdir() if path != folder)
            request = json.loads((resumed/'0000-request.json').read_text())['state']
            self.assertIn('last_action_error', request)
            self.assertEqual(json.loads((resumed/'summary.json').read_text())['status'], 'model_refused')
            # A save that TRAILS the action log is normal (it is written every 10
            # decisions): resume loads the save and replays only the tail, instead
            # of refusing. A save AHEAD of the log is still refused.
            (folder/'checkpoint.json').write_text(json.dumps({'actions_executed':0,'decisions_received':1}))
            args.resume_storage_from = str(folder)
            # storage restore re-enters the setup console (needs 'ready') and then
            # the restored-state gate (needs 'continue').
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(None, usage_record(no_action_reason="model_refused"))), \
                    patch("builtins.input", side_effect=lambda prompt: prompt.split("'")[1] if "Compare restored.png" in prompt else "ready"):
                run(args)
            (folder/'checkpoint.json').write_text(json.dumps({'actions_executed':99,'decisions_received':99}))
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}):
                with self.assertRaisesRegex(ValueError, 'Saved storage is ahead'):
                    run(args)

    def test_cost_threshold_applies_to_rejected_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory, steps=10)
            args.estimated_cost_budget = .015
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(None, usage_record(validation_error="bad"))) as mocked:
                run(args)
                self.assertEqual(mocked.call_count, 2)
            folder = next(Path(directory).iterdir())
            summary = json.loads((folder/'summary.json').read_text())
            self.assertEqual(summary['status'], 'estimated_cost_budget')
            self.assertEqual((summary['decisions_received'],summary['invalid_actions']), (2,2))
            self.assertAlmostEqual(summary['estimated_cost_usd'], .02)
            self.assertEqual(json.loads((folder/'progress.json').read_text())['status'], 'estimated_cost_budget')

    def test_token_limit_rejection_is_a_counted_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory, steps=2)
            args.token_limit_feedback = True
            responses = [(None, usage_record(validation_error='truncated', validation_error_kind='output_token_limit')),
                         (Action.model_validate(payload()), usage_record())]
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch('lakebench.__main__.decide', side_effect=responses):
                run(args)
            folder = next(Path(directory).iterdir())
            summary = json.loads((folder/'summary.json').read_text())
            self.assertEqual((summary['decisions_received'], summary['invalid_actions'], summary['actions_executed']), (2,1,1))
            state = json.loads((folder/'0001-request.json').read_text())['state']
            self.assertEqual(state['last_action_error']['code'], 'output_token_limit')
            self.assertIn('compact, complete', state['last_action_error']['message'])

    def test_execution_failure_is_not_retried_as_invalid_model_action(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.args(directory)
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(Action.model_validate(payload()), usage_record())) as mocked, \
                    patch("lakebench.feedback.execute", side_effect=RuntimeError('browser disconnected')):
                with self.assertRaises(RuntimeError):
                    run(args)
                self.assertEqual(mocked.call_count, 1)
            folder = next(Path(directory).iterdir())
            with self.assertRaisesRegex(ValueError, 'uncertain execution'):
                load_trajectory(folder)


if __name__ == '__main__':
    unittest.main()
