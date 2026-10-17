import multiprocessing
import os
from pathlib import Path
import tempfile
import unittest

from lakebench.spending import BudgetExceeded, ReservationExceeded, SpendLedger, money_units


DIGEST = 'a' * 64
REQUEST = 'b' * 64


def reserve_in_worker(path, identity, output):
    try:
        SpendLedger(path, DIGEST).reserve('trial', identity, 0, REQUEST, '.6')
        output.put('reserved')
    except BudgetExceeded:
        output.put('denied')


def claim_in_worker(path, index, output):
    try:
        result = SpendLedger(path, DIGEST).claim_recovery('trial', REQUEST, f'recovery-{index}', f'{index:064x}', 'e' * 64)
        output.put('created' if result['created'] else 'existing')
    except ValueError:
        output.put('denied')


def claim_then_crash(path):
    SpendLedger(path, DIGEST).claim_recovery('trial', REQUEST, 'crashed-recovery', 'c' * 64, 'e' * 64)
    os._exit(23)


def crash_worker(path, commit_first):
    ledger = SpendLedger(path, DIGEST)
    if commit_first:
        ledger.reserve('trial','crash',0,REQUEST,'.6')
        os._exit(17)
    with ledger._transaction() as (connection, _policy):
        connection.execute('INSERT INTO attempts (pool,request_id,retry_number,request_sha256,reserved,state) VALUES (?,?,?,?,?,?)',
                           ('trial','crash',0,REQUEST,money_units('.6'),'reserved'))
        os._exit(17)


class SpendingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'spend.sqlite'
        self.ledger = SpendLedger.create(self.path, DIGEST, '1', {'trial':'.8', 'smoke':'.2'})

    def test_exact_rounding_and_bad_amounts(self):
        self.assertEqual(money_units('0.0000000001'), 1)
        self.assertEqual(money_units('0.0000000019', round_up=False), 1)
        self.assertEqual(money_units('.1') + money_units('.2'), money_units('.3'))
        for value in (True, None, '-1', 'nan', 'inf', '1e100'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                money_units(value)

    def test_unknown_reservations_survive_restart_and_are_not_free(self):
        self.ledger.reserve('trial', 'request', 0, REQUEST, '.6')
        self.ledger.mark_unknown('trial', 'request', 0)
        reopened = SpendLedger(self.path, DIGEST)
        self.assertEqual(reopened.snapshot()['held_nano_usd'], money_units('.6'))
        with self.assertRaises(BudgetExceeded):
            reopened.reserve('trial', 'next', 0, REQUEST, '.3')
        with self.assertRaises(ValueError):
            reopened.reserve('trial', 'request', 0, REQUEST, '.1')
        reopened.settle('trial', 'request', 0, '.1', 'confirmed-usage-id')
        reopened.settle('trial', 'request', 0, '.1', 'confirmed-usage-id')
        reopened.reserve('trial', 'next', 0, REQUEST, '.7')
        self.assertEqual(reopened.snapshot()['settled_nano_usd'], money_units('.1'))
        with self.assertRaises(ValueError):
            reopened.settle('trial', 'request', 0, 0, 'overwrite')

    def test_cap_identity_and_retry_limits(self):
        with self.assertRaises(FileExistsError):
            SpendLedger.create(self.path, DIGEST, 10, {'trial':10})
        with self.assertRaises(ValueError):
            SpendLedger(self.path, 'c'*64).snapshot()
        with self.assertRaises(ValueError):
            self.ledger.reserve('trial', 'request', 1, REQUEST, '.1')
        self.ledger.reserve('trial', 'request', 0, REQUEST, '.1')
        with self.assertRaises(ValueError):
            self.ledger.reserve('trial', 'request', 1, REQUEST, '.1')
        self.ledger.mark_unknown('trial', 'request', 0)
        with self.assertRaises(ValueError):
            self.ledger.reserve('trial', 'request', 1, 'c'*64, '.1')
        self.ledger.reserve('trial', 'request', 1, REQUEST, '.1')
        self.ledger.mark_returned_unpriced('trial', 'request', 1)
        with self.assertRaises(ValueError):
            self.ledger.reserve('trial', 'request', 2, REQUEST, '.1')
        limited = SpendLedger.create(Path(self.directory.name)/'limited.sqlite', DIGEST, 1, {'trial':1}, max_extra_attempts=0)
        limited.reserve('trial', 'request', 0, REQUEST, '.1')
        limited.mark_unknown('trial', 'request', 0)
        with self.assertRaises(BudgetExceeded):
            limited.reserve('trial', 'request', 1, REQUEST, '.1')

    def test_overrun_is_recorded_and_halts_new_requests(self):
        self.ledger.reserve('trial', 'request', 0, REQUEST, '.1')
        with self.assertRaises(ReservationExceeded):
            self.ledger.settle('trial', 'request', 0, '.9', 'provider-usage')
        snapshot = self.ledger.snapshot()
        self.assertTrue(snapshot['halted'])
        self.assertEqual(snapshot['settled_nano_usd'], money_units('.9'))
        with self.assertRaises(BudgetExceeded):
            self.ledger.reserve('smoke', 'another', 0, REQUEST, '.01')

    def test_concurrent_processes_cannot_double_reserve_pool(self):
        context = multiprocessing.get_context('spawn')
        output = context.Queue()
        workers = [context.Process(target=reserve_in_worker, args=(str(self.path), str(index), output)) for index in range(4)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(15)
            self.assertEqual(worker.exitcode, 0)
        results = [output.get(timeout=2) for worker in workers]
        self.assertEqual(results.count('reserved'), 1)
        self.assertEqual(results.count('denied'), 3)
        output.close()

    def test_process_crash_preserves_committed_reservation_and_rolls_back_uncommitted_one(self):
        context = multiprocessing.get_context('spawn')
        for commit_first in (False, True):
            path = Path(self.directory.name)/('crash-'+str(commit_first)+'.sqlite')
            ledger = SpendLedger.create(path,DIGEST,1,{'trial':1})
            worker = context.Process(target=crash_worker,args=(str(path),commit_first))
            worker.start()
            worker.join(15)
            self.assertEqual(worker.exitcode,17)
            self.assertEqual(ledger.snapshot()['held_nano_usd'],money_units('.6') if commit_first else 0)

    def test_recovery_claim_is_exclusive_and_retries_do_not_authorize_execution(self):
        self.ledger.reserve('trial', 'existing-request', 0, REQUEST, '.2')
        result = self.ledger.claim_recovery('trial', REQUEST, 'recovery-1', 'c' * 64, 'e' * 64)
        self.assertTrue(result['created'])
        self.assertFalse(result['execution_authorized'])
        retried = self.ledger.claim_recovery('trial', REQUEST, 'recovery-1', 'c' * 64, 'e' * 64)
        self.assertFalse(retried['created'])
        self.assertFalse(retried['execution_authorized'])
        self.assertEqual(self.ledger.snapshot()['held_nano_usd'], money_units('.2'))
        with self.assertRaises(ValueError):
            self.ledger.claim_recovery('trial', REQUEST, 'recovery-2', 'd' * 64, 'e' * 64)
        with self.assertRaisesRegex(ValueError, 'active recovery claim'):
            self.ledger.claim_recovery('trial', 'f' * 64, 'recovery-2', 'd' * 64, 'e' * 64)

    def test_concurrent_recovery_claims_have_one_winner(self):
        context = multiprocessing.get_context('spawn')
        output = context.Queue()
        workers = [context.Process(target=claim_in_worker, args=(str(self.path), index, output)) for index in range(4)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(15)
            self.assertEqual(worker.exitcode, 0)
        outcomes = [output.get(timeout=2) for worker in workers]
        self.assertEqual(outcomes.count('created'), 1)
        self.assertEqual(outcomes.count('denied'), 3)
        self.assertEqual(len(self.ledger.snapshot()['recovery_claims']), 1)
        output.close()

    def test_claim_survives_process_crash_and_cannot_be_stolen(self):
        context = multiprocessing.get_context('spawn')
        worker = context.Process(target=claim_then_crash, args=(str(self.path),))
        worker.start()
        worker.join(15)
        self.assertEqual(worker.exitcode, 23)
        reopened = SpendLedger(self.path, DIGEST)
        self.assertEqual(reopened.snapshot()['recovery_claims'][0]['state'], 'claimed')
        with self.assertRaises(ValueError):
            reopened.claim_recovery('trial', REQUEST, 'replacement', 'd' * 64, 'e' * 64)

    def test_completed_recovery_claim_is_immutable_and_source_cannot_be_replayed(self):
        self.ledger.claim_recovery('trial', REQUEST, 'recovery-1', 'c' * 64, 'e' * 64)
        self.ledger.complete_recovery_claim('c' * 64, 'f' * 64)
        self.ledger.complete_recovery_claim('c' * 64, 'f' * 64)
        with self.assertRaises(ValueError):
            self.ledger.complete_recovery_claim('c' * 64, 'd' * 64)
        with self.assertRaises(ValueError):
            self.ledger.claim_recovery('trial', REQUEST, 'recovery-2', 'd' * 64, 'e' * 64)
        self.assertTrue(self.ledger.claim_recovery('trial', 'd' * 64, 'recovery-2', 'a' * 64, 'e' * 64)['created'])

    def test_legacy_ledger_keeps_funds_but_cannot_silently_gain_claim_support(self):
        self.ledger.reserve('trial', 'legacy-request', 0, REQUEST, '.6')
        with self.ledger._transaction() as (connection, _policy):
            connection.execute('DROP TABLE recovery_claims')
        snapshot = self.ledger.snapshot()
        self.assertIsNone(snapshot['recovery_claims'])
        self.assertEqual(snapshot['held_nano_usd'], money_units('.6'))
        with self.assertRaisesRegex(ValueError, 'never reset funds'):
            self.ledger.claim_recovery('trial', REQUEST, 'recovery-1', 'c' * 64, 'e' * 64)


if __name__ == '__main__':
    unittest.main()
