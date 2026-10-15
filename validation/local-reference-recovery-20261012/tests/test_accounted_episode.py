import json
import os
import signal
from pathlib import Path
import tempfile
import subprocess
import sys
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
from lakebench.recovery_accounting import recovery_plan
from lakebench.episode_recovery import RecoveryPermit, prepare_recovery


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

    def response(self, *, cost=.03, status='completed', invalid=False, error_code=None, retry_after=None, refusal=False, action_fields=None):
        action = {'kind': 'click' if invalid else 'wait', 'x': None, 'y': None, 'end_x': None,
                  'end_y': None, 'key': None, 'milliseconds': 0, 'note': 'fixture', 'memory': ''}
        action.update(action_fields or {})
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

    def invoke(self, handler, recovery_permit=None):
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client):
                    return run(self.args, accounting=self.accounting, recovery_permit=recovery_permit)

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

    def test_sigterm_finishes_the_inflight_decision_without_dispatching_another(self):
        def handler(request):
            os.kill(os.getpid(), signal.SIGTERM)
            return self.response()

        operation = Mock(side_effect=handler)
        self.invoke(operation)
        folder, summary = self.artifacts()
        operation.assert_called_once()
        self.assertEqual(summary['status'], 'interrupted')
        self.assertEqual(summary['termination_signal'], 'SIGTERM')
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 1))
        self.assertEqual(summary['total_tokens'], 7)
        self.assertAlmostEqual(summary['estimated_cost_usd'], .03)
        plan = recovery_plan(folder, self.accounting)
        self.assertEqual(plan['remaining']['decisions'], 1)
        self.assertNotIn('unreturned_or_unpriced_requests_require_reconciliation', plan['blockers'])

    def test_sigterm_during_a_genuine_model_stop_does_not_relabel_it_as_infrastructure(self):
        def handler(request):
            os.kill(os.getpid(), signal.SIGTERM)
            return self.response(action_fields={'kind':'blocked'})

        operation = Mock(side_effect=handler)
        self.invoke(operation)
        folder, summary = self.artifacts()
        operation.assert_called_once()
        self.assertEqual(summary['status'], 'blocked')
        self.assertEqual(summary['termination_signal'], 'SIGTERM')
        self.assertEqual(summary['decisions_received'], 1)
        with self.assertRaisesRegex(ValueError, 'model stop'):
            recovery_plan(folder, self.accounting)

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

    def interrupted_source(self, **response_options):
        existing = set((self.root / 'runs').glob('*'))
        calls = []

        def handler(request):
            calls.append(request)
            if len(calls) == 2:
                raise KeyboardInterrupt
            return self.response(**response_options)

        self.invoke(handler)
        return (set((self.root / 'runs').glob('*')) - existing).pop()

    def test_recovery_plan_retains_counters_time_and_unknown_liability(self):
        self.args.steps = 4
        source = self.interrupted_source()
        plan = recovery_plan(source, self.accounting)
        summary = json.loads((source / 'summary.json').read_text())
        self.assertEqual(plan['cumulative']['decisions_received'], 1)
        self.assertEqual(plan['cumulative']['total_tokens'], 7)
        self.assertEqual(plan['remaining']['decisions'], 3)
        self.assertEqual(plan['remaining']['tokens'], 993)
        self.assertAlmostEqual(plan['remaining']['play_seconds'], 60 - summary['play_seconds'])
        self.assertEqual(plan['remaining']['unreserved_nano_usd'], money_units('.77'))
        self.assertEqual(plan['pool_liability']['held_nano_usd'], money_units('.2'))
        self.assertTrue(plan['read_only_not_execution_authorization'])
        self.assertIn('unreturned_or_unpriced_requests_require_reconciliation', plan['blockers'])
        self.ledger.reserve('trial', 'unrelated-run:0', 0, 'b' * 64, '.1')
        plan = recovery_plan(source, self.accounting)
        self.assertIn('funding_pool_contains_attempts_outside_this_ancestry', plan['blockers'])
        digest = plan['source_manifest_sha256']
        self.ledger.claim_recovery('trial', digest, 'offline-recovery-fixture', 'c' * 64, 'e' * 64)
        claimed_plan = recovery_plan(source, self.accounting)
        self.assertEqual(claimed_plan['source_manifest_sha256'], digest)
        self.assertIn('funding_pool_has_active_recovery_claim', claimed_plan['blockers'])

    def test_recovery_plan_rejects_mutated_saved_prompt_against_ledger(self):
        source = self.interrupted_source()
        path = source / '0000-request.json'
        value = json.loads(path.read_text())
        value['state']['persistent_notes'] = 'not the original prompt'
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'integrity audit'):
            recovery_plan(source, self.accounting)

    def unlogged_settlement(self, cost, evidence):
        receipt = self.stopped_before_request()
        source = Path(receipt.source)
        identifier = f'{source.name}:1'
        self.ledger.reserve('trial', identifier, 0, 'b' * 64, '.2')
        self.ledger.settle('trial', identifier, 0, cost, evidence)
        return receipt, recovery_plan(source, self.accounting)

    def test_settled_but_unlogged_response_cannot_silently_reset_decision_budget(self):
        receipt, plan = self.unlogged_settlement('.03', 'lost-returned-response')
        self.assertIn('settled_attempts_without_response_records_require_reconciliation', plan['blockers'])
        self.assertEqual(len(plan['unmatched_settled_attempts']), 1)
        self.assertEqual(plan['pool_liability']['settled_nano_usd'], money_units('.06'))
        self.assertEqual(plan['cumulative']['decisions_received'], 1)
        with self.assertRaisesRegex(ValueError, 'settled_attempts_without_response_records'):
            prepare_recovery(receipt, self.accounting)

    def test_actual_settlement_to_response_log_interruption_is_blocked(self):
        original_request = self.accounting.request

        def interrupt_after_settlement(*args, **kwargs):
            original_request(*args, **kwargs)
            raise KeyboardInterrupt

        operation = Mock(side_effect=lambda request: self.response())
        with patch.object(self.accounting, 'request', side_effect=interrupt_after_settlement):
            receipt = self.invoke(operation)
        operation.assert_called_once()
        source = Path(receipt.source)
        summary = json.loads((source / 'summary.json').read_text())
        self.assertEqual(summary['decisions_received'], 0)
        self.assertEqual(summary['actions_executed'], 0)
        journal = json.loads((source / '0000-returned-response.json').read_text())
        self.assertEqual(journal['response']['id'], 'resp_fixture')
        self.assertEqual(journal['response']['usage']['total_tokens'], 7)
        self.assertEqual(journal['request_id'], f'{source.name}:0')
        from lakebench.audit import audit_run

        self.assertIn('unnormalized_returned_response:0000-returned-response.json', audit_run(source)['issues'])
        self.assertEqual(self.ledger.snapshot()['settled_nano_usd'], money_units('.03'))
        with self.assertRaisesRegex(ValueError, 'integrity audit'):
            recovery_plan(source, self.accounting)
        with self.assertRaisesRegex(ValueError, 'integrity audit'):
            prepare_recovery(receipt, self.accounting)

    def test_zero_cost_does_not_prove_a_response_was_not_returned(self):
        _, plan = self.unlogged_settlement(0, 'zero-cost-response-with-missing-record')
        self.assertIn('settled_attempts_without_response_records_require_reconciliation', plan['blockers'])

    def test_journal_write_failure_records_response_without_executing_input(self):
        operation = Mock(side_effect=lambda request: self.response())
        with patch('lakebench.__main__.record_returned_response', side_effect=OSError('fixture disk failure')):
            self.invoke(operation)
        operation.assert_called_once()
        _, summary = self.artifacts()
        self.assertEqual(summary['status'], 'accounting_unresolved')
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertEqual(summary['total_tokens'], 7)

    def test_explicit_local_nondispatch_does_not_consume_a_model_decision(self):
        receipt, plan = self.unlogged_settlement(0, 'local:not-dispatched-deadline')
        self.assertEqual(plan['unmatched_settled_attempts'], [])
        self.assertNotIn('settled_attempts_without_response_records_require_reconciliation', plan['blockers'])
        self.assertEqual(plan['remaining']['decisions'], 1)
        prepare_recovery(receipt, self.accounting)

    def test_recovery_plan_rejects_empty_replacement_ledger(self):
        source = self.interrupted_source()
        replacement = SpendLedger.create(self.root / 'replacement.sqlite', 'a' * 64, 1, {'trial': 1})
        accounting = RequestAccounting(replacement, 'trial', '.2')
        with self.assertRaisesRegex(ValueError, 'authoritative ledger settlement'):
            recovery_plan(source, accounting)

    def test_recovery_plan_rejects_model_stop_and_invalid_elapsed_time(self):
        source = self.interrupted_source()
        path = source / 'summary.json'
        original = json.loads(path.read_text())
        for changes in [{'status': 'blocked'}, {'play_seconds': float('nan')}]:
            path.write_text(json.dumps(original | changes))
            with self.assertRaises(ValueError):
                recovery_plan(source, self.accounting)

    def test_recovery_plan_rejects_changed_accounting_metadata(self):
        source = self.interrupted_source()
        path = source / 'request-accounting.json'
        value = json.loads(path.read_text())
        value['maximum_request_usd'] = '9'
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'accounting settings'):
            recovery_plan(source, self.accounting)

    def test_multi_segment_recovery_plan_checks_remaining_budgets(self):
        from lakebench.core import request_messages

        self.args.steps = 4
        first = self.interrupted_source()
        first_plan = recovery_plan(first, self.accounting)
        self.args.steps = first_plan['remaining']['decisions']
        self.args.token_budget = first_plan['remaining']['tokens']
        self.args.minutes = first_plan['remaining']['play_seconds'] / 60

        def restored_messages(png, crop, history, memory, condition, action_budget, *args, **kwargs):
            action_budget = action_budget | {'actions_used': action_budget['actions_used'] + 1}
            return request_messages(png, crop, history, memory, condition, action_budget, *args, **kwargs)

        with patch('lakebench.__main__.request_messages', side_effect=restored_messages):
            second = self.interrupted_source()
        config_path = second / 'config.json'
        config = json.loads(config_path.read_text())
        config['resume_run'] = str(first)
        config_path.write_text(json.dumps(config))
        summary_path = second / 'summary.json'
        summary = json.loads(summary_path.read_text())
        summary.update(prior_decisions=1, prior_actions=1)
        summary_path.write_text(json.dumps(summary))
        journal_path = second / '0000-returned-response.json'
        journal = json.loads(journal_path.read_text())
        journal['request_id'] = f'{second.name}:1'
        journal_path.write_text(json.dumps(journal))
        with self.ledger._transaction() as (connection, _policy):
            for index in (1, 0):
                connection.execute('UPDATE attempts SET request_id=? WHERE pool=? AND request_id=?',
                                   (f'{second.name}:{index + 1}', 'trial', f'{second.name}:{index}'))
        plan = recovery_plan(second, self.accounting)
        self.assertEqual(len(plan['source_evidence']), 2)
        self.assertEqual(plan['cumulative']['decisions_received'], 2)
        self.assertEqual(plan['cumulative']['total_tokens'], 14)
        self.assertEqual(plan['remaining']['decisions'], 2)
        self.assertEqual(plan['remaining']['tokens'], 986)
        self.assertEqual(plan['remaining']['unreserved_nano_usd'], money_units('.54'))
        config['token_budget'] = 1000
        config_path.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, 'reset or changed'):
            recovery_plan(second, self.accounting)

    def test_recovery_plan_preserves_returned_failure_allowance_and_delay(self):
        self.args.steps = 4
        source = self.interrupted_source(status='failed', error_code='server_error', retry_after=9)
        plan = recovery_plan(source, self.accounting)
        self.assertEqual(plan['returned_failure_continuations'], 1)
        self.assertEqual(plan['returned_failure_streak'], 1)
        self.assertEqual(plan['conservative_delay_before_continuation_seconds'], 9)
        self.assertEqual(plan['cumulative']['actions_executed'], 0)
        path = source / 'responses.jsonl'
        record = json.loads(path.read_text())
        record['returned_failure_disposition']['continuations_used'] = 0
        path.write_text(json.dumps(record) + '\n')
        with self.assertRaisesRegex(ValueError, 'counters were reset'):
            recovery_plan(source, self.accounting)

    def test_recovery_cli_is_read_only_and_cannot_overwrite_evidence(self):
        source = self.interrupted_source()
        destination = self.root / 'review.json'
        before = self.ledger.snapshot()
        command = [sys.executable, '-m', 'lakebench.recovery_accounting', '--source', str(source),
                   '--ledger', str(self.ledger.path), '--output', str(destination)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(destination.read_text())['read_only_not_execution_authorization'])
        self.assertEqual(self.ledger.snapshot(), before)
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FileExistsError', result.stderr)

    def stopped_before_request(self, recovery_permit=None, action_fields=None, **response_options):
        from lakebench.core import request_messages

        requested = []

        def messages(*args, **kwargs):
            requested.append(True)
            if len(requested) == 2:
                raise KeyboardInterrupt
            return request_messages(*args, **kwargs)

        with patch('lakebench.__main__.request_messages', side_effect=messages):
            return self.invoke(lambda request: self.response(action_fields=action_fields, **response_options), recovery_permit)

    def test_scheduler_verified_permit_preserves_budgets_and_visual_gate(self):
        import getpass
        from lakebench.episode_recovery import prepare_slurm_recovery

        self.args.steps = 3
        receipt = self.stopped_before_request(action_fields={'kind': 'click', 'x': 250, 'y': 180})
        source = Path(receipt.source)
        log = self.root / 'logs/fixture-123.log'
        log.parent.mkdir()
        log.write_text(f'Run: {source}\n')
        row = f'123|{getpass.getuser()}|TIMEOUT|{self.root}|{log}\n'
        with patch('lakebench.slurm_recovery.subprocess.run', side_effect=[
                SimpleNamespace(stdout=''), SimpleNamespace(stdout=row)]):
            permit, evidence = prepare_slurm_recovery(source, self.accounting, '123', self.root)
        self.assertEqual(evidence['scheduler_state'], 'TIMEOUT')
        self.args = permit.args(self.args.output)
        self.assertEqual((self.args.steps, self.args.token_budget), (2, 993))
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            return self.response()

        def review(prompt):
            self.assertIn('Inspect restored.png', prompt)
            self.assertFalse(captured)
            target = next(folder for folder in (self.root / 'runs').iterdir() if folder != source)
            self.assertEqual((target / 'restored.png').read_bytes(), (source / 'final.png').read_bytes())
            return 'continue'

        with patch('builtins.input', side_effect=review):
            resumed = self.invoke(handler, permit)
        target = Path(resumed.source)
        summary = json.loads((target / 'summary.json').read_text())
        self.assertEqual(summary['cumulative']['decisions_received'], 3)
        self.assertEqual(summary['cumulative']['total_tokens'], 21)
        self.assertAlmostEqual(summary['cumulative']['estimated_cost_usd'], .09)
        authorization = json.loads((target / 'recovery-authorization.json').read_text())
        self.assertEqual(authorization['terminal_evidence_kind'], 'live_slurm_terminal_query_and_original_stdout')
        self.assertFalse(authorization['paid_execution_authorized'])
        self.assertEqual(len(captured), 2)

    def test_actual_offline_resume_replays_state_and_preserves_cumulative_budgets(self):
        self.args.steps = 3
        receipt = self.stopped_before_request(action_fields={'kind': 'click', 'x': 250, 'y': 180})
        source = Path(receipt.source)
        source_summary = json.loads((source / 'summary.json').read_text())
        self.accounting = RequestAccounting(self.ledger, 'trial', '.2', sleep=self.sleep)
        permit = prepare_recovery(receipt, self.accounting)
        self.args = permit.args(self.args.output)
        self.assertEqual((self.args.steps, self.args.token_budget), (2, 993))
        self.assertAlmostEqual(self.args.minutes * 60, 60 - source_summary['play_seconds'])
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            return self.response()

        def review(prompt):
            self.assertIn('Inspect restored.png', prompt)
            self.assertFalse(captured)
            target = next(folder for folder in (self.root / 'runs').iterdir() if folder != source)
            self.assertEqual((target / 'restored.png').read_bytes(), (source / 'final.png').read_bytes())
            self.assertNotEqual((source / 'initial.png').read_bytes(), (source / 'final.png').read_bytes())
            return 'continue'

        with patch('builtins.input', side_effect=review):
            resumed_receipt = self.invoke(handler, permit)
        target = Path(resumed_receipt.source)
        summary = json.loads((target / 'summary.json').read_text())
        self.assertEqual(summary['cumulative']['decisions_received'], 3)
        self.assertEqual(summary['cumulative']['total_tokens'], 21)
        self.assertEqual(summary['cumulative']['actions_executed'], 3)
        self.assertAlmostEqual(summary['cumulative']['estimated_cost_usd'], .09)
        self.assertEqual(summary['prior_decisions'], 1)
        self.assertEqual(len(captured), 2)
        for index, body in enumerate(captured):
            state = json.loads(body['input'][1]['content'][0]['text'])
            self.assertEqual((state['actions_used'], state['actions_remaining']), (index + 1, 2 - index))
        self.assertEqual(self.ledger.snapshot()['settled_nano_usd'], money_units('.09'))
        self.assertEqual(self.ledger.snapshot()['recovery_claims'][0]['state'], 'completed')
        self.assertTrue(json.loads((target / 'restoration-review.json').read_text())['operator_confirmed'])

    def test_offline_resume_requires_visual_confirmation_before_dispatch(self):
        self.args.steps = 3
        receipt = self.stopped_before_request()
        permit = prepare_recovery(receipt, self.accounting)
        self.args = permit.args(self.args.output)
        handler = Mock(side_effect=lambda request: self.response())
        with patch('builtins.input', return_value='no'), self.assertRaisesRegex(ValueError, 'not confirmed'):
            self.invoke(handler, permit)
        handler.assert_not_called()
        self.assertEqual(self.ledger.snapshot()['recovery_claims'][0]['state'], 'claimed')

    def test_offline_resume_rejects_changed_remaining_budget(self):
        self.args.steps = 3
        receipt = self.stopped_before_request()
        permit = prepare_recovery(receipt, self.accounting)
        self.args = permit.args(self.args.output)
        self.args.token_budget += 1
        handler = Mock(side_effect=lambda request: self.response())
        with self.assertRaisesRegex(ValueError, 'remaining budget'):
            self.invoke(handler, permit)
        handler.assert_not_called()
        self.assertEqual(self.ledger.snapshot()['recovery_claims'], [])

    def test_offline_receipt_cannot_be_replaced_by_a_status_file(self):
        with self.assertRaisesRegex(ValueError, 'saved status file'):
            prepare_recovery({'status': 'interrupted'}, self.accounting)

    def test_offline_receipt_rejects_later_source_mutation(self):
        self.args.steps = 3
        receipt = self.stopped_before_request()
        path = Path(receipt.source) / 'summary.json'
        path.write_text(path.read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'changed after'):
            prepare_recovery(receipt, self.accounting)

    def test_actual_offline_resume_can_continue_a_second_interrupted_segment(self):
        self.args.steps = 3
        first = self.stopped_before_request()
        first_permit = prepare_recovery(first, self.accounting)
        self.args = first_permit.args(self.args.output)
        with patch('builtins.input', return_value='continue'):
            second = self.stopped_before_request(first_permit)
        second_permit = prepare_recovery(second, self.accounting)
        self.args = second_permit.args(self.args.output)
        self.assertEqual((self.args.steps, self.args.token_budget), (1, 986))
        with patch('builtins.input', return_value='continue'):
            third = self.invoke(lambda request: self.response(), second_permit)
        summary = json.loads((Path(third.source) / 'summary.json').read_text())
        self.assertEqual(summary['cumulative']['decisions_received'], 3)
        self.assertEqual(summary['cumulative']['total_tokens'], 21)
        claims = self.ledger.snapshot()['recovery_claims']
        self.assertEqual(len(claims), 2)
        self.assertTrue(all(claim['state'] == 'completed' for claim in claims))

    def test_offline_resume_rejects_tampered_permit_budget(self):
        self.args.steps = 3
        receipt = self.stopped_before_request()
        permit = prepare_recovery(receipt, self.accounting)
        modified = json.loads(permit.plan_json)
        modified['remaining']['tokens'] += 100
        forged = RecoveryPermit(receipt, json.dumps(modified))
        self.args = forged.args(self.args.output)
        handler = Mock(side_effect=lambda request: self.response())
        with self.assertRaisesRegex(ValueError, 'changed after preparation'):
            self.invoke(handler, forged)
        handler.assert_not_called()
        self.assertEqual(self.ledger.snapshot()['recovery_claims'], [])

    def test_offline_resume_preserves_returned_failure_streak_and_feedback(self):
        self.args.steps = 4
        receipt = self.stopped_before_request(status='failed', error_code='server_error', retry_after=9)
        self.sleep.reset_mock()
        self.accounting = RequestAccounting(self.ledger, 'trial', '.2', sleep=self.sleep)
        permit = prepare_recovery(receipt, self.accounting)
        self.args = permit.args(self.args.output)
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            return self.response(status='failed', error_code='server_error') if len(captured) == 1 else self.response()

        with patch('builtins.input', return_value='continue'):
            resumed = self.invoke(handler, permit)
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [9, 15])
        state = json.loads(captured[0]['input'][1]['content'][0]['text'])
        self.assertEqual((state['actions_used'], state['actions_remaining']), (1, 3))
        self.assertEqual(state['last_action_error']['code'], 'returned_infrastructure_failure')
        summary = json.loads((Path(resumed.source) / 'summary.json').read_text())
        self.assertEqual(summary['returned_failure_continuations'], 2)
        self.assertEqual(summary['cumulative']['decisions_received'], 4)
        self.assertAlmostEqual(summary['cumulative']['estimated_cost_usd'], .12)
