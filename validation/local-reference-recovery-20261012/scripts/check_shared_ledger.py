"""Model-free two-node contention check for the existing campaign ledger code."""
import argparse
import json
from pathlib import Path
import socket
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.spending import BudgetExceeded, SpendLedger

ROUNDS = 16


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['init','worker','review'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rank', type=int, choices=[0,1])
    args = parser.parse_args()
    if args.mode == 'init':
        args.output.mkdir(parents=True, exist_ok=False)
        for index in range(ROUNDS):
            SpendLedger.create(args.output/f'round-{index}.sqlite', 'a'*64, 1, {'fixture':1})
    elif args.mode == 'worker':
        if args.rank is None:
            parser.error('Worker rank is required')
        results = []
        for index in range(ROUNDS):
            (args.output/f'ready-{index}-{args.rank}').touch(exist_ok=False)
            peer = args.output/f'ready-{index}-{1-args.rank}'
            deadline = time.monotonic()+60
            while not peer.exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError('Peer did not reach contention barrier')
                time.sleep(.02)
            ledger = SpendLedger(args.output/f'round-{index}.sqlite', 'a'*64)
            try:
                ledger.reserve('fixture', f'worker-{args.rank}', 0, 'b'*64, '.6')
                accepted = True
            except BudgetExceeded:
                accepted = False
            results.append({'round':index,'accepted':accepted})
        (args.output/f'worker-{args.rank}.json').write_text(json.dumps({'host':socket.gethostname(),'results':results})+'\n')
    else:
        workers = [json.loads((args.output/f'worker-{rank}.json').read_text()) for rank in (0,1)]
        if len({worker['host'] for worker in workers}) != 2:
            raise ValueError('This check requires two distinct compute nodes')
        for index in range(ROUNDS):
            if sum(worker['results'][index]['accepted'] for worker in workers) != 1:
                raise ValueError('Contending workers did not respect the shared cap')
            snapshot = SpendLedger(args.output/f'round-{index}.sqlite', 'a'*64).snapshot()
            if len(snapshot['attempts']) != 1 or snapshot['held_nano_usd'] != 600000000:
                raise ValueError('Shared ledger lost or duplicated a reservation')
        report = {'passed':True,'live_model_calls':0,'distinct_hosts':[worker['host'] for worker in workers],
                  'contention_rounds':ROUNDS,'scope':'Observed two-node reservation serialization; not power-loss durability'}
        (args.output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report))


if __name__ == '__main__':
    main()
