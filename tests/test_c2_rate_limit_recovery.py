import copy
import importlib
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'validation/c2-rate-limit-recovery-20261015/lakebench'
NAME = 'lakebench_c2_rate_limit_test_runtime'
spec = importlib.util.spec_from_file_location(NAME, PACKAGE / '__init__.py', submodule_search_locations=[str(PACKAGE)])
runtime = importlib.util.module_from_spec(spec)
sys.modules[NAME] = runtime
spec.loader.exec_module(runtime)
recovery = importlib.import_module(NAME + '.episode_recovery')


class RetainedRateLimitTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'unresolved_attempts': [{'state': 'unknown', 'actual': None,
            'failure_kind': 'RateLimitError', 'status_code': 429, 'reserved': 200_000_000}]}

    def test_known_rejections_are_eligible_without_mutating_holds(self):
        original = copy.deepcopy(self.plan)
        self.assertTrue(recovery.retained_rate_limit_rejections(self.plan))
        self.assertEqual(self.plan, original)

    def test_timeouts_pending_calls_and_unpriced_returns_are_not_eligible(self):
        for changes in ({'failure_kind': 'APITimeoutError'}, {'state': 'reserved'},
                {'state': 'returned_unpriced'}, {'status_code': 500}, {'reserved': 0}, {'actual': 0}):
            modified = copy.deepcopy(self.plan)
            modified['unresolved_attempts'][0].update(changes)
            self.assertFalse(recovery.retained_rate_limit_rejections(modified), changes)

    def test_all_unresolved_attempts_must_be_known_rejections(self):
        self.plan['unresolved_attempts'].append({'state': 'unknown', 'actual': None,
            'failure_kind': 'APIConnectionError', 'status_code': None, 'reserved': 200_000_000})
        self.assertFalse(recovery.retained_rate_limit_rejections(self.plan))

    def test_empty_or_missing_evidence_is_not_eligible(self):
        self.assertFalse(recovery.retained_rate_limit_rejections({}))
        self.assertFalse(recovery.retained_rate_limit_rejections({'unresolved_attempts': []}))

    def checked_plan(self, kind, extra_blockers=()):
        plan = copy.deepcopy(self.plan)
        plan.update(blockers=['unreturned_or_unpriced_requests_require_reconciliation', *extra_blockers],
            source_evidence=[{'run': 'fixture'}])
        receipt = SimpleNamespace(source='fixture', evidence_kind=kind)
        accounting = SimpleNamespace(ledger=SimpleNamespace(snapshot=lambda: {'recovery_claims': []}))
        with patch.object(recovery, '_validate_receipt'), patch.object(recovery, 'recovery_plan', return_value=plan):
            return recovery._checked_plan(receipt, accounting)

    def test_checked_permit_keeps_the_unknown_costs_reserved(self):
        plan = self.checked_plan('live_systemd_terminal_query_and_original_stdout')
        self.assertEqual(plan['unresolved_attempts'], self.plan['unresolved_attempts'])

    def test_other_terminal_evidence_cannot_use_the_exception(self):
        with self.assertRaises(ValueError):
            self.checked_plan('saved_status_file')

    def test_budget_and_exclusive_claim_blockers_remain_effective(self):
        for blocker in ('insufficient_unreserved_funds_for_next_request', 'funding_pool_has_active_recovery_claim'):
            with self.assertRaises(ValueError):
                self.checked_plan('live_systemd_terminal_query_and_original_stdout', [blocker])


if __name__ == '__main__':
    unittest.main()
