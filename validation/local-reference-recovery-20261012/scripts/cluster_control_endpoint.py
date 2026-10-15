import argparse
import os
from pathlib import Path
import re
import stat


def endpoint_path(job, trial, root=Path('/tmp')):
    if not str(job).isdigit() or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', trial):
        raise ValueError('Use a numeric job ID and a safe trial identifier')
    return Path(root) / f'lakebench-control-{os.getuid()}-{job}-{trial}' / 'input.fifo'


def private_directory(path):
    metadata = path.lstat()
    if (not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700):
        raise ValueError('Control directory must be owned, private, and not a symlink')


def prepare(job, trial, root=Path('/tmp')):
    path = endpoint_path(job, trial, root)
    path.parent.mkdir(mode=0o700)
    private_directory(path.parent)
    os.mkfifo(path, mode=0o600)
    return path


def send(job, trial, message, root=Path('/tmp')):
    path = endpoint_path(job, trial, root)
    private_directory(path.parent)
    payload = (message + '\n').encode()
    if '\n' in message or '\r' in message or len(payload) > 4096:
        raise ValueError('Control input must be one atomic line of at most 4096 bytes')
    descriptor = os.open(path, os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISFIFO(metadata.st_mode) or metadata.st_uid != os.getuid():
            raise ValueError('Control endpoint must be an owned FIFO')
        if len(payload) > os.fpathconf(descriptor, 'PC_PIPE_BUF'):
            raise ValueError('Control input exceeds endpoint atomic write size')
        if os.write(descriptor, payload) != len(payload):
            raise RuntimeError('Partial control write; inspect acknowledgement before retrying')
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser(description='Node-local manual control endpoint; run on the allocated node')
    parser.add_argument('operation', choices=['prepare', 'send'])
    parser.add_argument('job')
    parser.add_argument('trial')
    parser.add_argument('message', nargs='?')
    args = parser.parse_args()
    if os.environ.get('SLURM_JOB_ID') != args.job:
        parser.error('Endpoint must run inside the matching Slurm allocation')
    if args.operation == 'prepare':
        print(prepare(args.job, args.trial))
    elif args.message is None:
        parser.error('send requires a message')
    else:
        send(args.job, args.trial, args.message)


if __name__ == '__main__':
    main()
