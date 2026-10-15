import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time


TERMINAL = {'COMPLETED','FAILED','CANCELLED','TIMEOUT','PREEMPTED','NODE_FAIL','OUT_OF_MEMORY','BOOT_FAIL','DEADLINE'}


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
    if not all(identifier.isdigit() for identifier in identifiers):
        raise ValueError('Invalid job identifier')
    joined=','.join(identifiers)
    live=subprocess.run(['squeue','-h','-j',joined,'-o','%i|%T|%M|%R'],capture_output=True,text=True)
    accounting=subprocess.run(['sacct','-n','-X','-j',joined,'--format=JobIDRaw,State,Elapsed,ExitCode','-P'],capture_output=True,text=True)
    live_rows={parts[0]:parts for line in live.stdout.splitlines() if len(parts:=line.split('|'))>=4}
    account_rows={parts[0]:parts for line in accounting.stdout.splitlines() if len(parts:=line.split('|'))>=4}
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'jobs':[]}
    for job in jobs:
        identifier=str(job['job_id'])
        observed=live_rows.get(identifier) or account_rows.get(identifier)
        state=observed[1].split()[0].rstrip('+') if observed else 'UNKNOWN'
        row={'trial':job['id'],'job_id':identifier,'scheduler_state':state,
             'scheduler_terminal':identifier not in live_rows and state in TERMINAL,
             'elapsed':observed[2] if observed else None}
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
