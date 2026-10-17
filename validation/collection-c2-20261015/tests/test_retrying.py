from pathlib import Path
import tempfile
import unittest
import json
import os
from unittest.mock import Mock, patch

import httpx2
from openai import APIStatusError

from lakebench.retrying import RequestAccounting, ReturnedResponseError, bounded_request, retry_delay, retryable
from lakebench.spending import BudgetExceeded, SpendLedger, money_units
from lakebench.config import create_client
from lakebench.core import request_messages


def status_error(status, retry_after=None):
    headers = {} if retry_after is None else {'retry-after':retry_after}
    response = httpx2.Response(status, headers=headers, request=httpx2.Request('POST','https://example.invalid/responses'))
    return APIStatusError('fixture', response=response, body=None)


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.ledger = SpendLedger.create(Path(self.directory.name)/'ledger.sqlite', 'a'*64, 1, {'trial':1})
        self.payload = {'model':'fixed-model','provider':{'only':['fixed-provider'],'allow_fallbacks':False},'input':'unchanged'}
        self.sleep = Mock()

    def invoke(self, operation, **kwargs):
        options = {'deadline':1000, 'sleep':self.sleep,'monotonic':lambda:0,'wall_clock':lambda:0,
                   'usage':lambda response:(response.get('cost'), response.get('id'))}
        options.update(kwargs)
        return bounded_request(operation,self.payload,self.ledger,'trial','decision-0','.2',**options)

    def test_transient_retries_preserve_request_and_reserve_every_attempt(self):
        success = {'id':'response','cost':'.03'}
        operation = Mock(side_effect=[status_error(502),status_error(429,'30'),success])
        self.assertEqual(self.invoke(operation), success)
        self.assertEqual([call.args[0] for call in operation.call_args_list], [self.payload]*3)
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [5,30])
        snapshot = self.ledger.snapshot()
        self.assertEqual(snapshot['held_nano_usd'], money_units('.4'))
        self.assertEqual(snapshot['settled_nano_usd'], money_units('.03'))
        self.assertEqual(len(snapshot['attempts']), 3)
        self.assertEqual([row['status_code'] for row in snapshot['attempts']], [502,429,None])
        self.assertTrue(all(row['created_at'] for row in snapshot['attempts']))

    def test_returned_response_is_journaled_before_settlement(self):
        response = {'id':'response', 'cost':'.03'}
        observed = []

        def record(returned):
            self.assertEqual(returned, response)
            self.assertIsNone(self.ledger.snapshot()['attempts'][0]['actual'])
            observed.append(True)

        self.assertEqual(self.invoke(Mock(return_value=response), on_response=record), response)
        self.assertEqual(observed, [True])
        self.assertEqual(self.ledger.snapshot()['settled_nano_usd'], money_units('.03'))

    def test_journal_failure_never_retries_an_already_returned_response(self):
        response = {'id':'response', 'cost':'.03'}
        operation = Mock(return_value=response)
        with self.assertRaises(ReturnedResponseError) as caught:
            self.invoke(operation, on_response=Mock(side_effect=OSError('fixture write failure')))
        self.assertEqual(caught.exception.response, response)
        operation.assert_called_once()
        self.sleep.assert_not_called()
        self.assertEqual(self.ledger.snapshot()['attempts'][0]['state'], 'returned_unpriced')

    def test_retries_stop_at_two_and_unsafe_errors_do_not_retry(self):
        operation = Mock(side_effect=status_error(503))
        with self.assertRaises(APIStatusError):
            self.invoke(operation)
        self.assertEqual(operation.call_count, 3)
        self.assertEqual(self.ledger.snapshot()['held_nano_usd'], money_units('.6'))
        with self.assertRaises(ValueError):
            self.invoke(operation)
        self.assertEqual(operation.call_count, 3)
        for index, error in enumerate([status_error(400),status_error(401),status_error(403),ValueError('bad action')]):
            operation = Mock(side_effect=error)
            with self.assertRaises(type(error)):
                bounded_request(operation,self.payload,self.ledger,'trial','unsafe-'+str(index),'.01',lambda response:(0,'unused'),1000,sleep=self.sleep,monotonic=lambda:0)
            self.assertEqual(operation.call_count, 1)

    def test_budget_and_deadline_stop_before_another_call(self):
        self.ledger.reserve('trial','other',0,'b'*64,'.9')
        operation = Mock()
        with self.assertRaises(BudgetExceeded):
            self.invoke(operation)
        operation.assert_not_called()
        with self.assertRaises(TimeoutError):
            self.invoke(operation, deadline=0)
        operation.assert_not_called()

    def test_retry_after_longer_than_remaining_time_is_not_ignored(self):
        operation = Mock(side_effect=status_error(429,'5000'))
        with self.assertRaises(TimeoutError):
            self.invoke(operation)
        self.assertEqual(operation.call_count, 1)
        self.sleep.assert_not_called()
        self.assertEqual(retry_delay(status_error(429,'Thu, 01 Jan 1970 00:01:00 GMT'),5,0),60)

    def test_returned_refusal_or_failed_response_is_not_transport_retried(self):
        for index, status in enumerate(('refused','failed','incomplete')):
            response = {'status':status,'id':'returned-'+status,'cost':None}
            operation = Mock(return_value=response)
            result = bounded_request(operation,self.payload,self.ledger,'trial','returned-'+str(index),'.1',lambda value:(None,value['id']),1000,sleep=self.sleep,monotonic=lambda:0)
            self.assertEqual(result,response)
            self.assertEqual(operation.call_count,1)
        self.assertTrue(all(row['state']=='returned_unpriced' for row in self.ledger.snapshot()['attempts']))

    def test_returned_response_is_retained_when_accounting_fails(self):
        response = {'id':'overrun','cost':'.5'}
        operation = Mock(return_value=response)
        with self.assertRaises(ReturnedResponseError) as caught:
            self.invoke(operation)
        self.assertIs(caught.exception.response,response)
        self.assertEqual(operation.call_count,1)
        self.assertTrue(self.ledger.snapshot()['halted'])

    def test_deadline_after_reservation_releases_only_unsent_charge(self):
        clock = Mock(side_effect=[0, 11])
        operation = Mock()
        with self.assertRaises(TimeoutError):
            self.invoke(operation, deadline=10, monotonic=clock)
        operation.assert_not_called()
        self.assertEqual(self.ledger.snapshot()['held_nano_usd'],0)
        self.assertEqual(self.ledger.snapshot()['settled_nano_usd'],0)

    def test_accounting_snapshot_failure_cannot_discard_returned_response(self):
        response = {'id': 'returned', 'cost': '.03'}
        operation = Mock(return_value=response)
        with patch.object(self.ledger, 'settle', side_effect=OSError('fixture disk failure')), \
                patch.object(self.ledger, 'snapshot', side_effect=OSError('fixture disk failure')):
            with self.assertRaises(ReturnedResponseError) as caught:
                self.invoke(operation)
        self.assertIs(caught.exception.response, response)
        self.assertEqual(operation.call_count, 1)
        self.sleep.assert_not_called()

    def test_returned_failure_limit_survives_successful_decisions_in_same_episode(self):
        accounting = RequestAccounting(self.ledger, 'trial', '.1')
        failure = {'status': 'failed', 'response_error': {'code': 'server_error', 'message': 'fixture'}}
        for _ in range(20):
            plan = accounting.returned_failure_plan(failure, 1000, 100, monotonic=lambda: 0)
            self.assertTrue(plan['continue'])
            self.assertIsNone(accounting.returned_failure_plan({'status': 'completed'}, 1000, 100))
        plan = accounting.returned_failure_plan(failure, 1000, 100, monotonic=lambda: 0)
        self.assertFalse(plan['continue'])
        self.assertEqual(plan['stop_reason'], 'returned_failure_retry_budget')
        self.assertEqual(plan['continuations_used'], 20)

    def test_returned_unknown_or_policy_error_never_qualifies(self):
        accounting = RequestAccounting(self.ledger, 'trial', '.1')
        for error in [{'code': 'future_unknown'}, {'code': 'invalid_image'},
                      {'code': 'server_error', 'misalignment': {'error_type': 'other'}}]:
            self.assertIsNone(accounting.returned_failure_plan({'status': 'failed', 'response_error': error}, 5, 100))
        failure = {'status': 'failed', 'response_error': {'code': 'server_error'}}
        for overrides in [{'refusal': ['fixture']}, {'accounting_error_kind': 'UnpricedReturnedResponse'}, {'status': 'incomplete'}]:
            self.assertIsNone(accounting.returned_failure_plan(failure | overrides, 5, 100))
        plan = accounting.returned_failure_plan(failure, 0, 100, monotonic=lambda: 0)
        self.assertFalse(plan['continue'])
        self.assertEqual(plan['stop_reason'], 'action_budget')

    def test_actual_sdk_wire_retry_does_not_mutate_prompt_or_provider(self):
        captured = []
        def handler(request):
            body = json.loads(request.content)
            captured.append(body)
            if len(captured) == 1:
                return httpx2.Response(502,json={'error':{'message':'mock temporary outage','code':502}})
            return httpx2.Response(200,json={'id':'resp_test','object':'response','created_at':0,
                'status':'completed','model':body['model'],'output':[],
                'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2,'cost':.03}})

        payload = {'model':'deepseek/deepseek-v4.1-flash','input':request_messages(b'fixture',{'width':800,'height':480},[], '', 'notes',{'actions_used':0,'actions_remaining':1000}),
                   'max_output_tokens':16384,'store':False,'reasoning':{'effort':'low'},
                   'extra_body':{'provider':{'only':['deepinfra/fp8'],'allow_fallbacks':False,'require_parameters':True}}}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'offline-key'}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                response = bounded_request(lambda body, timeout:client.responses.create(**body,timeout=timeout),
                    payload,self.ledger,'trial','sdk','.2',lambda value:(value.usage.model_dump().get('cost'),value.id),
                    1000,sleep=self.sleep,monotonic=lambda:0)
        self.assertEqual(response.id,'resp_test')
        self.assertEqual(len(captured),2)
        self.assertEqual(captured[0],captured[1])
        self.assertEqual(captured[0]['input'],payload['input'])
        self.assertEqual(self.ledger.snapshot()['held_nano_usd'],money_units('.2'))
        self.assertEqual(self.ledger.snapshot()['settled_nano_usd'],money_units('.03'))

    def test_typed_refusals_and_unknown_errors_override_retryable_http_status(self):
        for category in ('refusal','content_policy_violation','invalid_image','future_unknown_type'):
            response = httpx2.Response(502,json={'error':{'message':'opaque'},'error_type':category},
                                       request=httpx2.Request('POST','https://example.invalid/responses'))
            error = APIStatusError('fixture',response=response,body={'message':'opaque'})
            self.assertFalse(retryable(error))
        for code in (408,429,500,502,503,504,524,529):
            self.assertTrue(retryable(status_error(code)))
        self.assertFalse(retryable(httpx2.LocalProtocolError('invalid headers')))
        self.assertFalse(retryable(httpx2.UnsupportedProtocol('invalid URL')))
        native = status_error(502)
        native.body = {'code':'content_filter'}
        self.assertFalse(retryable(native))

    def test_402_only_retries_explicit_temporary_in_flight_budget_with_header(self):
        self.assertFalse(retryable(status_error(402,'5')))
        for header, allowed in [('10',True),('bad',False),(None,False)]:
            error = status_error(402,header)
            error.body = {'error_type':'payment_required','metadata':{'limit_source':'openrouter_in_flight_budget'}}
            self.assertEqual(retryable(error,0),allowed)
        error.body['error_type'] = 'refusal'
        self.assertFalse(retryable(error,0))


if __name__ == '__main__':
    unittest.main()
