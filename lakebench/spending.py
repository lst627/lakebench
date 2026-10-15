"""Conservative single-ledger reservations; not a provider billing guarantee."""
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR
import os
from pathlib import Path
import re
import sqlite3


class BudgetExceeded(RuntimeError):
    pass


class ReservationExceeded(RuntimeError):
    pass


def money_units(value, *, round_up=True):
    if isinstance(value, bool):
        raise ValueError('Money must be a finite nonnegative decimal')
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError('Invalid decimal money value') from None
    if not amount.is_finite() or amount < 0:
        raise ValueError('Money must be a finite nonnegative decimal')
    units = int((amount * 1_000_000_000).to_integral_value(rounding=ROUND_CEILING if round_up else ROUND_FLOOR))
    if units > 2**63 - 1:
        raise ValueError('Money value exceeds ledger integer range')
    return units


class SpendLedger:
    def __init__(self, path, protocol_sha256):
        self.path = Path(path).resolve()
        if not re.fullmatch('[a-f0-9]{64}', protocol_sha256):
            raise ValueError('Expected protocol SHA-256')
        self.protocol_sha256 = protocol_sha256

    @classmethod
    def create(cls, path, protocol_sha256, cap_usd, pools, max_extra_attempts=20):
        ledger = cls(path, protocol_sha256)
        cap = money_units(cap_usd, round_up=False)
        allocations = {name: money_units(value, round_up=False) for name, value in pools.items()}
        if not cap or not allocations or any(not isinstance(name, str) or not name.strip() or not value for name, value in allocations.items()):
            raise ValueError('Nonempty positive allocations are required')
        if sum(allocations.values()) > cap:
            raise ValueError('Pool allocations exceed the total cap')
        if type(max_extra_attempts) is not int or max_extra_attempts < 0:
            raise ValueError('Invalid retry allowance')
        descriptor = os.open(ledger.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        connection = sqlite3.connect(ledger.path)
        try:
            connection.executescript('''
                PRAGMA journal_mode=DELETE;
                PRAGMA synchronous=FULL;
                CREATE TABLE policy (digest TEXT NOT NULL, cap INTEGER NOT NULL, extra_limit INTEGER NOT NULL, halted INTEGER NOT NULL);
                CREATE TABLE pools (name TEXT PRIMARY KEY, cap INTEGER NOT NULL);
                CREATE TABLE attempts (
                    pool TEXT NOT NULL, request_id TEXT NOT NULL, retry_number INTEGER NOT NULL,
                    request_sha256 TEXT NOT NULL, reserved INTEGER NOT NULL,
                    actual INTEGER, state TEXT NOT NULL, evidence TEXT,
                    failure_kind TEXT, status_code INTEGER,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY(pool, request_id, retry_number));
            ''')
            with connection:
                connection.execute('INSERT INTO policy VALUES (?,?,?,0)', (protocol_sha256, cap, max_extra_attempts))
                connection.executemany('INSERT INTO pools VALUES (?,?)', allocations.items())
        finally:
            connection.close()
        return ledger

    @contextmanager
    def _transaction(self):
        connection = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute('PRAGMA synchronous=FULL')
            connection.execute('BEGIN IMMEDIATE')
            policies = connection.execute('SELECT * FROM policy').fetchall()
            if len(policies) != 1 or policies[0]['digest'] != self.protocol_sha256:
                raise ValueError('Ledger does not match the frozen protocol')
            yield connection, policies[0]
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def reserve(self, pool, request_id, retry_number, request_sha256, maximum_usd):
        reserved = money_units(maximum_usd)
        if not reserved or not isinstance(request_id, str) or not request_id.strip() or type(retry_number) is not int or not 0 <= retry_number <= 2:
            raise ValueError('Invalid attempt reservation')
        if not re.fullmatch('[a-f0-9]{64}', request_sha256):
            raise ValueError('Expected request SHA-256')
        with self._transaction() as (connection, policy):
            if policy['halted']:
                raise BudgetExceeded('Ledger halted after an accounting violation')
            allocation = connection.execute('SELECT cap FROM pools WHERE name=?', (pool,)).fetchone()
            if allocation is None:
                raise ValueError('Unknown funding pool')
            rows = connection.execute('SELECT * FROM attempts').fetchall()
            prior = [row for row in rows if row['pool'] == pool and row['request_id'] == request_id]
            if any(row['retry_number'] == retry_number for row in prior):
                raise ValueError('Attempt already recorded; reconcile before any resend')
            if retry_number != len(prior) or any(row['request_sha256'] != request_sha256 for row in prior):
                raise ValueError('Retries must be sequential and preserve the exact request')
            if prior and max(prior, key=lambda row: row['retry_number'])['state'] != 'unknown':
                raise ValueError('Cannot retry a returned or unresolved in-flight attempt')
            if retry_number and sum(row['pool'] == pool and row['retry_number'] > 0 for row in rows) >= policy['extra_limit']:
                raise BudgetExceeded('Pool transport retry allowance exhausted')
            total = sum(row['actual'] if row['actual'] is not None else row['reserved'] for row in rows)
            used = sum(row['actual'] if row['actual'] is not None else row['reserved'] for row in rows if row['pool'] == pool)
            if total + reserved > policy['cap'] or used + reserved > allocation['cap']:
                raise BudgetExceeded('Insufficient unreserved funds')
            connection.execute('INSERT INTO attempts (pool,request_id,retry_number,request_sha256,reserved,actual,state,evidence) VALUES (?,?,?,?,?,NULL,?,NULL)',
                               (pool, request_id, retry_number, request_sha256, reserved, 'reserved'))

    def mark_unknown(self, pool, request_id, retry_number, failure_kind=None, status_code=None):
        if failure_kind is not None and not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,99}', failure_kind):
            raise ValueError('Use a bounded exception category, not raw error text')
        if status_code is not None and (type(status_code) is not int or not 100 <= status_code <= 599):
            raise ValueError('Invalid HTTP status')
        with self._transaction() as (connection, _policy):
            changed = connection.execute("UPDATE attempts SET state='unknown',failure_kind=COALESCE(failure_kind,?),status_code=COALESCE(status_code,?) WHERE pool=? AND request_id=? AND retry_number=? AND actual IS NULL AND state IN ('reserved','unknown')",
                                         (failure_kind, status_code, pool, request_id, retry_number)).rowcount
            if changed != 1:
                raise ValueError('No unsettled attempt to retain')

    def mark_returned_unpriced(self, pool, request_id, retry_number):
        with self._transaction() as (connection, _policy):
            changed = connection.execute("UPDATE attempts SET state='returned_unpriced' WHERE pool=? AND request_id=? AND retry_number=? AND actual IS NULL",
                                         (pool, request_id, retry_number)).rowcount
            if changed != 1:
                raise ValueError('No unsettled returned response to retain')

    def settle(self, pool, request_id, retry_number, actual_usd, evidence):
        actual = money_units(actual_usd)
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError('Settlement requires a usage/reconciliation evidence identifier')
        exceeded = False
        with self._transaction() as (connection, _policy):
            row = connection.execute('SELECT * FROM attempts WHERE pool=? AND request_id=? AND retry_number=?',
                                     (pool, request_id, retry_number)).fetchone()
            if row is None:
                raise ValueError('Attempt was not reserved')
            if row['actual'] is not None:
                if row['actual'] == actual and row['evidence'] == evidence:
                    return
                raise ValueError('Do not overwrite a settled charge')
            exceeded = actual > row['reserved']
            connection.execute("UPDATE attempts SET actual=?,state='settled',evidence=? WHERE pool=? AND request_id=? AND retry_number=?",
                               (actual, evidence, pool, request_id, retry_number))
            if exceeded:
                connection.execute('UPDATE policy SET halted=1')
        if exceeded:
            raise ReservationExceeded('Reported cost exceeded its reservation; actual cost retained and ledger halted')

    def snapshot(self):
        with self._transaction() as (connection, policy):
            rows = [dict(row) for row in connection.execute('SELECT * FROM attempts ORDER BY pool,request_id,retry_number')]
            return {'protocol_sha256':policy['digest'], 'cap_nano_usd':policy['cap'], 'halted':bool(policy['halted']),
                    'settled_nano_usd':sum(row['actual'] for row in rows if row['actual'] is not None),
                    'held_nano_usd':sum(row['reserved'] for row in rows if row['actual'] is None),
                    'attempts':rows}
