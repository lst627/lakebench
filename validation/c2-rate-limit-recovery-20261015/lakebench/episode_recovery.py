"""Verified recovery permits; creating a permit does not unlock paid transport."""
import argparse
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import secrets

from .recovery_accounting import (FIXED_FIELDS, episode_artifact_digest, episode_artifact_hashes,
                                  recovery_plan, recovery_source_digest)


_AUTHORITY = object()


@dataclass(frozen=True)
class _TerminalReceipt:
    source: str
    artifacts_sha256: str
    evidence_sha256: str
    authority: object = field(repr=False)
    evidence_kind: str = 'in_process_run_return_after_browser_close'


def _issue_terminal_receipt(folder):
    digest = episode_artifact_digest(folder)
    event = {'kind': 'in_process_run_return_after_browser_close', 'source': str(folder.resolve()),
             'artifacts_sha256': digest, 'event_id': secrets.token_hex(32)}
    evidence = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
    return _TerminalReceipt(str(folder.resolve()), digest, evidence, _AUTHORITY)


def _validate_receipt(receipt):
    if not isinstance(receipt, _TerminalReceipt) or receipt.authority is not _AUTHORITY:
        raise ValueError('A verified terminal receipt is required; a saved status file is not sufficient')
    if episode_artifact_digest(Path(receipt.source)) != receipt.artifacts_sha256:
        raise ValueError('Source artifacts changed after the episode returned')


def retained_rate_limit_rejections(plan):
    attempts = plan.get('unresolved_attempts', [])
    return bool(attempts) and all(
        attempt.get('state') == 'unknown' and attempt.get('actual') is None
        and attempt.get('failure_kind') == 'RateLimitError' and attempt.get('status_code') == 429
        and attempt.get('reserved') == 200_000_000
        for attempt in attempts)


def _checked_plan(receipt, accounting):
    _validate_receipt(receipt)
    plan = recovery_plan(Path(receipt.source), accounting)
    pending = set(plan['blockers']) - {'exclusive_recovery_claim_and_terminal_state_verification_required',
                                     'visual_state_restoration_required'}
    if (receipt.evidence_kind == 'live_systemd_terminal_query_and_original_stdout'
            and retained_rate_limit_rejections(plan)):
        pending.discard('unreturned_or_unpriced_requests_require_reconciliation')
    if pending:
        raise ValueError('Recovery remains blocked: ' + ', '.join(sorted(pending)))
    claims = accounting.ledger.snapshot()['recovery_claims']
    for index, source in enumerate(plan['source_evidence'][1:], 1):
        folder = Path(source['run'])
        authorization = json.loads((folder / 'recovery-authorization.json').read_text())
        prefix = plan | {'source_evidence': plan['source_evidence'][:index]}
        source_digest = recovery_source_digest(prefix)
        matched = [claim for claim in claims if claim['claim_id'] == authorization['claim_id']
                   and claim['pool'] == accounting.pool and claim['target_run'] == folder.name]
        if (len(matched) != 1 or matched[0]['state'] != 'completed'
                or matched[0]['source_sha256'] != source_digest
                or matched[0]['completed_artifacts_sha256'] != episode_artifact_digest(folder)):
            raise ValueError('Recovery ancestry lacks a completed matching claim and artifact seal')
    return plan


@dataclass(frozen=True)
class RecoveryPermit:
    receipt: _TerminalReceipt
    plan_json: str

    def args(self, output):
        plan = json.loads(self.plan_json)
        values = json.loads((Path(self.receipt.source) / 'config.json').read_text())
        values.update(steps=plan['remaining']['decisions'], token_budget=plan['remaining']['tokens'],
                      minutes=plan['remaining']['play_seconds'] / 60, output=str(output),
                      resume_run=self.receipt.source, resume_storage_from=None)
        if values.get('estimated_cost_budget') is not None:
            values['estimated_cost_budget'] = plan['remaining']['estimated_cost_nano_usd'] / 1_000_000_000
        return argparse.Namespace(**values)


def prepare_recovery(receipt, accounting):
    return RecoveryPermit(receipt, json.dumps(_checked_plan(receipt, accounting), sort_keys=True, allow_nan=False))


def prepare_slurm_recovery(source, accounting, job_id, project):
    from .slurm_recovery import scheduler_terminal_evidence

    source = Path(source).resolve()
    before = episode_artifact_digest(source)
    evidence = scheduler_terminal_evidence(source, job_id, project)
    if episode_artifact_digest(source) != before:
        raise ValueError('Source artifacts changed during scheduler verification')
    digest = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    receipt = _TerminalReceipt(str(source), before, digest, _AUTHORITY, evidence['kind'])
    return prepare_recovery(receipt, accounting), evidence


def validate_recovery_arguments(permit, args, accounting):
    if not isinstance(permit, RecoveryPermit):
        raise ValueError('Accounted resume requires verified cumulative recovery accounting and a terminal receipt')
    plan = _checked_plan(permit.receipt, accounting)
    recorded = json.loads(permit.plan_json)
    invariant_fields = ('source_manifest_sha256', 'source_evidence', 'cumulative', 'protocol_sha256', 'pool',
                        'returned_failure_continuations', 'returned_failure_streak',
                        'conservative_delay_before_continuation_seconds')
    budget_fields = ('decisions', 'tokens', 'play_seconds', 'estimated_cost_nano_usd')
    if (any(plan[key] != recorded.get(key) for key in invariant_fields)
            or any(plan['remaining'].get(key) != recorded.get('remaining', {}).get(key) for key in budget_fields)):
        raise ValueError('Recovery source changed after preparation')
    expected = vars(permit.args(args.output))
    keys = FIXED_FIELDS + ('steps', 'minutes', 'token_budget', 'estimated_cost_budget', 'resume_run', 'resume_storage_from')
    if any(getattr(args, key, None) != expected.get(key) for key in keys):
        raise ValueError('Recovery arguments changed a frozen setting or remaining budget')
    return plan


def claim_recovery(permit, args, accounting, target):
    plan = validate_recovery_arguments(permit, args, accounting)
    claim_id = secrets.token_hex(32)
    result = accounting.ledger.claim_recovery(accounting.pool, plan['source_manifest_sha256'], target.name,
                                             claim_id, permit.receipt.evidence_sha256)
    if not result['created']:
        raise ValueError('Recovery claim already exists; do not launch twice')
    accounting.returned_failure_continuations = plan['returned_failure_continuations']
    accounting.returned_failure_streak = plan['returned_failure_streak']
    return plan, {'claim_id': claim_id, 'source_manifest_sha256': plan['source_manifest_sha256'],
                  'terminal_evidence_sha256': permit.receipt.evidence_sha256,
                  'terminal_evidence_kind': permit.receipt.evidence_kind,
                  'source': permit.receipt.source, 'target_run': target.name,
                  'paid_execution_authorized': False}


def verify_source_unchanged(permit):
    _validate_receipt(permit.receipt)
    for source in json.loads(permit.plan_json)['source_evidence']:
        if episode_artifact_hashes(Path(source['run'])) != source['sha256']:
            raise ValueError('An ancestor changed during state restoration')
