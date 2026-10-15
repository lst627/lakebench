import argparse
from datetime import datetime, timezone
import getpass
import json
from pathlib import Path
import re
import subprocess
import time


TERMINAL = {'COMPLETED','FAILED','CANCELLED','TIMEOUT','PREEMPTED','NODE_FAIL','OUT_OF_MEMORY','BOOT_FAIL','DEADLINE'}


def scheduler_query(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return {}, 'query_timeout'
    except OSError:
        return {}, 'query_unavailable'
    if result.returncode != 0:
        return {}, 'query_failed'
    rows = {}
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.strip().split('|')
        if len(parts) != 4 or not re.fullmatch(r'[0-9][0-9_+%\[\],:-]*', parts[0]) or not parts[1].strip() or parts[0] in rows:
            return {}, 'ambiguous_or_malformed_response'
        rows[parts[0]] = parts
    return rows, None


def read_json(path):
    last_error = None
    for attempt in range(3):
        try:
            return json.loads(path.read_text()), None
        except (OSError, json.JSONDecodeError) as error:
            last_error = type(error).__name__
            if attempt < 2:
                time.sleep(.1)
    return None, last_error


def main():
    parser=argparse.ArgumentParser(description='Read Slurm and run evidence together; never restart work')
    parser.add_argument('--manifest', type=Path, action='append', required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    jobs=[]
    for path in args.manifest:
        data=json.loads(path.read_text())
        jobs.extend(data.get('jobs',[data]))
    identifiers=[str(job['job_id']) for job in jobs]
    if not identifiers or not all(identifier.isdigit() for identifier in identifiers):
        raise ValueError('Manifest requires at least one valid job identifier')
    joined=','.join(identifiers)
    live_rows, live_error=scheduler_query(['squeue','-h','-u',getpass.getuser(),'-o','%i|%T|%M|%R'])
    account_rows, account_error=scheduler_query(['sacct','-n','-X','-j',joined,'--format=JobIDRaw,State,Elapsed,ExitCode','-P'])
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'jobs':[]}
    for job in jobs:
        identifier=str(job['job_id'])
        observed=live_rows.get(identifier) or account_rows.get(identifier)
        state=observed[1].split()[0].rstrip('+') if observed else 'UNKNOWN'
        row={'trial':job['id'],'job_id':identifier,'scheduler_state':state,
             'scheduler_terminal':live_error is None and account_error is None and identifier not in live_rows and state in TERMINAL,
             'elapsed':observed[2] if observed else None}
        warnings = {name:error for name,error in (('squeue',live_error),('sacct',account_error)) if error}
        if warnings:
            row['scheduler_observation_warnings'] = warnings
        folders=list((root/'runs'/job['id']).glob('20*'))
        if len(folders)==1:
            folder=folders[0]
            path=folder/('summary.json' if (folder/'summary.json').exists() else 'progress.json')
            if path.exists():
                data, error=read_json(path)
                row['observation']=path.name
                if error:
                    row['read_warning']=error
                else:
                    row.update({key:data.get(key) for key in ['status','decisions_received','actions_executed','invalid_actions','estimated_cost_usd']})
            else:
                row['observation']='launch gate or awaiting first response'
        else:
            row['observation']='startup or ambiguous run directory'
        report['jobs'].append(row)
    report['all_scheduler_terminal']=all(row['scheduler_terminal'] for row in report['jobs'])
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
