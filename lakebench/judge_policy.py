"""Audit an implementation-only revision without resetting judge accounting."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from .judge_evidence import canonical, digest, read_json, write_json
from .spending import money_units


def revise_implementation_approval(bundle, previous_path, replacement_path, terminal_path):
    from .judge_api import validate_approval

    bundle = Path(bundle).resolve()
    previous, replacement = read_json(previous_path), read_json(replacement_path)
    previous_hash = digest(canonical(previous))
    replacement_hash = validate_approval(replacement, bundle)
    ignored = {'implementation_sha256', 'supersedes_policy_sha256', 'previous_approval_path',
               'max_calls', 'max_verdict_repairs', 'explicit_validator_contract'}
    if ({key: value for key, value in previous.items() if key not in ignored}
            != {key: value for key, value in replacement.items() if key not in ignored}
            or replacement.get('supersedes_policy_sha256') != previous_hash):
        raise PermissionError('An implementation revision cannot change the evidence, model, scope or any spending limit')
    if (replacement['max_calls'] < previous['max_calls']
            or replacement['max_calls'] > len(previous['packet_ids']) + 20
            or not 0 <= replacement.get('max_verdict_repairs', 0) <= 2
            or (previous.get('explicit_validator_contract') and not replacement.get('explicit_validator_contract'))):
        raise PermissionError('Corrections must stay within the approved limited-retry scope and unchanged cap')
    terminal = read_json(terminal_path)
    if terminal.get('state') not in {'FAILED', 'COMPLETED', 'CANCELLED', 'TIMEOUT', 'PREEMPTED'} or terminal.get('active_rows'):
        raise PermissionError('The previous job must be verified terminal before revision')
    old_policy = {'policy_sha256': previous_hash, 'approval': previous}
    current_policy = read_json(bundle / 'api-policy.json')
    if current_policy not in [old_policy, {'policy_sha256': replacement_hash, 'approval': replacement}]:
        raise PermissionError('Current policy is not an audited revision ancestor')
    write_json(bundle / ('api-policy-' + previous_hash + '.json'), old_policy)
    connection = sqlite3.connect(bundle / 'judge-ledger.sqlite')
    try:
        connection.execute('BEGIN IMMEDIATE')
        policy = connection.execute('SELECT digest,cap,extra_limit,halted FROM policy').fetchone()
        if policy[0] not in {previous_hash, replacement_hash} or policy[3]:
            raise PermissionError('Unexpected or halted ledger policy')
        if (policy[1] != money_units(previous['cap_usd'])
                or dict(connection.execute('SELECT name,cap FROM pools')) != {'judge': policy[1]}):
            raise PermissionError('The ledger allocation differs from the original approved cap')
        attempts = connection.execute('SELECT * FROM attempts ORDER BY pool,request_id,retry_number').fetchall()
        if connection.execute("SELECT count(*) FROM attempts WHERE state != 'settled' OR actual IS NULL").fetchone()[0]:
            raise PermissionError('Unresolved requests require reconciliation, not an implementation revision')
        connection.execute('CREATE TABLE IF NOT EXISTS implementation_revisions (previous_digest TEXT PRIMARY KEY, replacement_digest TEXT NOT NULL, attempts_sha256 TEXT NOT NULL, terminal_evidence_sha256 TEXT NOT NULL, recorded_at TEXT NOT NULL)')
        record = (previous_hash, replacement_hash, digest(canonical(attempts)),
                  digest(Path(terminal_path).read_bytes()), datetime.now(timezone.utc).isoformat())
        existing = connection.execute('SELECT replacement_digest FROM implementation_revisions WHERE previous_digest=?', (previous_hash,)).fetchone()
        if existing and existing[0] != replacement_hash:
            raise PermissionError('This policy already has a different implementation successor')
        if not existing:
            connection.execute('INSERT INTO implementation_revisions VALUES (?,?,?,?,?)', record)
        connection.execute('UPDATE policy SET digest=?', (replacement_hash,))
        if connection.execute('SELECT * FROM attempts ORDER BY pool,request_id,retry_number').fetchall() != attempts:
            raise ValueError('Accounting rows changed during implementation revision')
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
    temporary = bundle / 'api-policy.json.tmp'
    temporary.write_text(json.dumps({'policy_sha256': replacement_hash, 'approval': replacement}, indent=2) + '\n')
    temporary.replace(bundle / 'api-policy.json')
    return {'previous_policy_sha256': previous_hash, 'replacement_policy_sha256': replacement_hash,
            'attempts_and_costs_preserved': True, 'cap_and_retry_allowances_unchanged': True}
