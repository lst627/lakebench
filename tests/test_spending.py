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


if __name__ == '__main__':
    unittest.main()
