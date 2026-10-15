import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.cluster_control import control_command
from scripts.cluster_control_endpoint import endpoint_path, prepare, send


class NodeLocalControlTests(unittest.TestCase):
    def test_writer_dispatches_to_existing_allocation_without_shared_fifo(self):
        command = control_command('/tmp/project', '123', 'trial', 'ready', node_local=True)
        self.assertEqual(command[:3], ['srun', '--jobid=123', '--overlap'])
        self.assertEqual(command[-5:], ['/tmp/project/scripts/cluster_control_endpoint.py', 'send', '123', 'trial', 'ready'])

    def test_separate_process_delivery_and_no_silent_reinitialization(self):
        with tempfile.TemporaryDirectory() as root:
            path = prepare('123', 'trial', root)
            reader = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            try:
                subprocess.run([sys.executable, '-c',
                    'from scripts.cluster_control_endpoint import send; import sys; send("123","trial","ready",sys.argv[1])',
                    root], check=True)
                self.assertEqual(os.read(reader, 4096), b'ready\n')
                with self.assertRaises(FileExistsError):
                    prepare('123', 'trial', root)
            finally:
                os.close(reader)

    def test_missing_reader_fails_without_blocking_or_writing(self):
        with tempfile.TemporaryDirectory() as root:
            prepare('123', 'trial', root)
            with self.assertRaises(OSError) as raised:
                send('123', 'trial', 'ready', root)
            self.assertEqual(raised.exception.errno, errno.ENXIO)

    def test_reject_insecure_directory_and_symlink_endpoint(self):
        with tempfile.TemporaryDirectory() as root:
            path = prepare('123', 'trial', root)
            path.parent.chmod(0o755)
            with self.assertRaises(ValueError):
                send('123', 'trial', 'ready', root)
            path.parent.chmod(0o700)
            path.unlink()
            target = Path(root) / 'target'
            target.write_text('unchanged')
            path.symlink_to(target)
            with self.assertRaises(OSError):
                send('123', 'trial', 'ready', root)
            self.assertEqual(target.read_text(), 'unchanged')

    def test_reject_unsafe_identity_or_multiple_lines(self):
        for job, trial in [('x', 'trial'), ('123', '../trial')]:
            with self.assertRaises(ValueError):
                endpoint_path(job, trial)
        with tempfile.TemporaryDirectory() as root:
            prepare('123', 'trial', root)
            for message in ['ready\nready', 'ready\rready', 'x' * 4096]:
                with self.assertRaises(ValueError):
                    send('123', 'trial', message, root)

    def test_cli_requires_matching_allocation(self):
        result = subprocess.run([sys.executable, 'scripts/cluster_control_endpoint.py', 'prepare', '123', 'trial'],
            env={**os.environ, 'SLURM_JOB_ID': '456'}, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('matching Slurm allocation', result.stderr)
