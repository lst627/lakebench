import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx2
from openai import APIStatusError

from lakebench.__main__ import run
from lakebench.config import create_client
from lakebench.core import EFFICIENCY_INSTRUCTION
from lakebench.retrying import RequestAccounting
from lakebench.spending import BudgetExceeded, SpendLedger, money_units


ROOT = Path(__file__).resolve().parent.parent


class AccountedEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.ledger = SpendLedger.create(self.root / 'spend.sqlite', 'a' * 64, 1, {'trial': 1})
        self.sleep = Mock()
        self.accounting = RequestAccounting(self.ledger, 'trial', '.2', sleep=self.sleep)
        self.args = SimpleNamespace(mode='model', url=(ROOT / 'tests/fixture.html').as_uri(), model='fixture-model',
            crop=[100, 80, 600, 400], headless=True, skip_setup=True, output=str(self.root / 'runs'),
            width=900, height=600, steps=2, minutes=1, token_budget=1000, max_output_tokens=100,
            history=12, settle_ms=0, condition='notes', effort='low', efficient=True,
            invalid_action_policy='feedback', provider_only='fixture-provider', explicit_action_schema=True)

    def response(self, *, cost=.03, status='completed', invalid=False, error_code=None, retry_after=None, refusal=False):
        action = {'kind': 'click' if invalid else 'wait', 'x': None, 'y': None, 'end_x': None,
                  'end_y': None, 'key': None, 'milliseconds': 0, 'note': 'fixture', 'memory': ''}
        usage = {'input_tokens': 5, 'output_tokens': 2, 'total_tokens': 7}
        if cost is not None:
            usage['cost'] = cost
        body = {'id': 'resp_fixture', 'object': 'response', 'created_at': 0,
            'status': status, 'model': self.args.model, 'usage': usage,
            'output': [{'id': 'msg_fixture', 'type': 'message', 'role': 'assistant', 'status': 'completed',
                        'content': [{'type': 'output_text', 'text': json.dumps(action), 'annotations': []}]}]}
        if error_code:
            body['error'] = {'code': error_code, 'message': 'fixture failure'}
        if refusal:
            body['output'][0]['content'] = [{'type': 'refusal', 'refusal': 'fixture refusal'}]
        return httpx2.Response(200, headers={} if retry_after is None else {'Retry-After': str(retry_after)}, json=body)

    def invoke(self, handler):
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client):
                    run(self.args, accounting=self.accounting)

    def artifacts(self):
        folder = next((self.root / 'runs').iterdir())
        return folder, json.loads((folder / 'summary.json').read_text())

    def test_retry_preserves_wire_and_invalid_and_wait_consume_decisions(self):
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            if len(captured) == 1:
                return httpx2.Response(502, json={'error': {'message': 'offline outage', 'code': 502}})
            return self.response(invalid=len(captured) == 2)

        self.invoke(handler)
        folder, summary = self.artifacts()
        self.assertEqual((summary['decisions_received'], summary['actions_executed'], summary['invalid_actions']), (2, 1, 1))
        self.assertEqual(summary['total_tokens'], 14)
        self.assertAlmostEqual(summary['estimated_cost_usd'], .06)
        self.assertEqual(len(captured), 3)
        self.assertEqual(captured[0], captured[1])
        for index, body in enumerate(captured):
            state = json.loads(body['input'][1]['content'][0]['text'])
            self.assertEqual((state['actions_used'], state['actions_remaining']), (int(index == 2), 2 - int(index == 2)))
            self.assertIn(EFFICIENCY_INSTRUCTION, body['input'][0]['content'])
            self.assertEqual(body['provider'], {'only': ['fixture-provider'], 'allow_fallbacks': False, 'require_parameters': True})
        self.sleep.assert_called_once_with(5)
        ledger = json.loads((folder / 'request-accounting-final.json').read_text())
        self.assertEqual(ledger['held_nano_usd'], money_units('.2'))
        self.assertEqual(ledger['settled_nano_usd'], money_units('.06'))
        self.assertEqual(len(ledger['attempts']), 3)

    def test_unpriced_response_is_recorded_once_without_executing_input(self):
        handler = Mock(side_effect=lambda request: self.response(cost=None))
        self.invoke(handler)
        folder, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual(summary['status'], 'accounting_unresolved')
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertIsNone(summary['estimated_cost_usd'])
        record = json.loads((folder / 'responses.jsonl').read_text())
        self.assertEqual(record['accounting_error_kind'], 'UnpricedReturnedResponse')
        entry = json.loads((folder / 'steps.jsonl').read_text())
        self.assertTrue(entry['decision_recorded'])
        self.assertFalse(entry['executed'])
        self.assertEqual(self.ledger.snapshot()['attempts'][0]['state'], 'returned_unpriced')

    def test_reservation_overrun_preserves_charge_and_returned_decision(self):
        handler = Mock(side_effect=lambda request: self.response(cost=.5))
        self.invoke(handler)
        folder, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual(summary['estimated_cost_usd'], .5)
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertEqual(summary['status'], 'accounting_unresolved')
        self.assertTrue(self.ledger.snapshot()['halted'])
        self.assertIn('ReservationExceeded', (folder / 'responses.jsonl').read_text())

    def test_settled_response_is_counted_when_harness_callback_fails(self):
        handler = Mock(side_effect=lambda request: self.response())
        page = Mock(url=self.args.url)
        page.goto.return_value = SimpleNamespace(status=200)
        page.screenshot.side_effect = lambda **kwargs: (Path(kwargs['path']).write_bytes(b'offline-png'), b'offline-png')[1]
        context = Mock()
        context.new_page.return_value = page
        context.storage_state.side_effect = lambda **kwargs: Path(kwargs['path']).write_text('{}')
        browser = Mock(version='offline')
        browser.new_context.return_value = context
        playwright = Mock()
        playwright.chromium.launch.return_value = browser
        sync = Mock()
        sync.__enter__ = Mock(return_value=playwright)
        sync.__exit__ = Mock(return_value=False)
        with patch('lakebench.harness.StatelessHarness.postprocess',
                   side_effect=RuntimeError('injected harness failure')), \
             patch('playwright.sync_api.sync_playwright', return_value=sync), \
             patch('lakebench.__main__.replay'):
            with self.assertRaisesRegex(RuntimeError, 'injected harness failure'):
                self.invoke(handler)
        folder, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual(summary['status'], 'error')
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertEqual((summary['input_tokens'], summary['output_tokens'], summary['total_tokens']), (5, 2, 7))
        self.assertAlmostEqual(summary['estimated_cost_usd'], .03)
        self.assertEqual(json.loads((folder / 'request-accounting-final.json').read_text())['settled_nano_usd'],
                         money_units('.03'))

    def test_returned_failed_response_counts_without_hidden_transport_retry(self):
        handler = Mock(side_effect=lambda request: self.response(status='failed'))
        self.invoke(handler)
        _, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertEqual(summary['estimated_cost_usd'], .03)
        self.sleep.assert_not_called()

    def test_insufficient_funds_prevents_dispatch(self):
        self.accounting.maximum_usd = '1.01'
        handler = Mock(side_effect=lambda request: self.response())
        with self.assertRaises(BudgetExceeded):
            self.invoke(handler)
        handler.assert_not_called()
        _, summary = self.artifacts()
        self.assertEqual(summary['decisions_received'], 0)

    def test_three_unreturned_errors_do_not_consume_game_decisions(self):
        handler = Mock(side_effect=lambda request: httpx2.Response(502, json={'error': {'message': 'offline outage', 'code': 502}}))
        with self.assertRaises(APIStatusError):
            self.invoke(handler)
        self.assertEqual(handler.call_count, 3)
        _, summary = self.artifacts()
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (0, 0))
        self.assertEqual(self.ledger.snapshot()['held_nano_usd'], money_units('.6'))

    def test_unverified_accounted_resume_cannot_reset_budgets(self):
        self.args.resume_run = '/nonexistent/ancestor'
        handler = Mock(side_effect=lambda request: self.response())
        with self.assertRaisesRegex(ValueError, 'cumulative recovery accounting'):
            self.invoke(handler)
        handler.assert_not_called()

    def test_returned_transient_failure_advances_counter_and_respects_header(self):
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            if len(captured) == 1:
                return self.response(status='failed', error_code='server_error', retry_after=9)
            return self.response()

        self.invoke(handler)
        folder, summary = self.artifacts()
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (2, 1))
        self.assertEqual(summary['invalid_actions'], 0)
        self.assertAlmostEqual(summary['estimated_cost_usd'], .06)
        self.sleep.assert_called_once_with(9)
        state = json.loads(captured[1]['input'][1]['content'][0]['text'])
        self.assertEqual((state['actions_used'], state['actions_remaining']), (1, 1))
        self.assertEqual(state['last_action_error']['code'], 'returned_infrastructure_failure')
        records = [json.loads(line) for line in (folder / 'responses.jsonl').read_text().splitlines()]
        self.assertTrue(records[0]['returned_failure_disposition']['consumed_decision'])
        self.assertTrue(all(attempt['retry_number'] == 0 for attempt in self.ledger.snapshot()['attempts']))

    def test_repeated_returned_failures_stop_after_two_continuations(self):
        self.args.steps = 8
        handler = Mock(side_effect=lambda request: self.response(status='failed', error_code='rate_limit_exceeded'))
        self.invoke(handler)
        _, summary = self.artifacts()
        self.assertEqual(handler.call_count, 3)
        self.assertEqual(summary['decisions_received'], 3)
        self.assertEqual(summary['actions_executed'], 0)
        self.assertEqual(summary['status'], 'returned_failure_retry_budget')
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [5, 15])

    def test_returned_retry_after_beyond_deadline_stops_without_sleep(self):
        handler = Mock(side_effect=lambda request: self.response(status='failed', error_code='server_error', retry_after=300))
        self.invoke(handler)
        _, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual(summary['decisions_received'], 1)
        self.assertEqual(summary['status'], 'time_budget')
        self.sleep.assert_not_called()

    def test_returned_refusal_overrides_transient_error_code(self):
        handler = Mock(side_effect=lambda request: self.response(status='failed', error_code='server_error', refusal=True))
        self.invoke(handler)
        _, summary = self.artifacts()
        self.assertEqual(handler.call_count, 1)
        self.assertEqual(summary['status'], 'model_refused')
        self.sleep.assert_not_called()

    def invoke_unaccounted(self, handler, args=None):
        """CLI rollout path: no spending ledger is supplied."""
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client):
                    run(args or self.args, accounting=None)

    def test_unaccounted_returned_overload_continues_instead_of_stopping(self):
        # A returned provider overload must not terminate an unaccounted CLI
        # rollout as a false model stop; it consumes one decision, backs off, and
        # re-issues the request.
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            if len(captured) == 1:
                return self.response(status='failed', error_code='server_error')
            return self.response()

        with patch('lakebench.__main__.time.sleep') as sleep:
            self.invoke_unaccounted(handler)
        folder, summary = self.artifacts()
        self.assertEqual(len(captured), 2)
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (2, 1))
        self.assertNotEqual(summary['status'], 'model_no_action')
        self.assertTrue(all(attempt['continue'] for attempt in
                            [json.loads(line)['returned_failure_disposition']
                             for line in (folder / 'responses.jsonl').read_text().splitlines()
                             if 'returned_failure_disposition' in line]))
        sleep.assert_called_once_with(5)

    def test_unaccounted_repeated_overload_stops_after_two_continuations(self):
        args = SimpleNamespace(**{**vars(self.args), 'steps': 8})
        handler = Mock(side_effect=lambda request: self.response(status='failed', error_code='server_error'))
        with patch('lakebench.__main__.time.sleep'):
            self.invoke_unaccounted(handler, args)
        _, summary = self.artifacts()
        self.assertEqual(handler.call_count, 3)
        self.assertEqual(summary['status'], 'returned_failure_retry_budget')
