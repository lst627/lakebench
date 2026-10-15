from pathlib import Path
import unittest

from scripts.cluster_control import control_command


class ClusterControlTests(unittest.TestCase):
    def test_control_uses_existing_allocation_and_nonblocking_write(self):
        command = control_command(Path('/tmp/project'), '123', 'trial-1', 'ready')
        self.assertEqual(command[:3], ['srun', '--jobid=123', '--overlap'])
        self.assertIn('os.O_NONBLOCK', command[-3])
        self.assertEqual(command[-2:], ['/tmp/project/runs/controls/trial-1/input.fifo', 'ready'])
        self.assertEqual(control_command(Path('/tmp/project'), '123', 'trial-1', 'continue')[-1], 'continue')

    def test_reject_unsafe_names_and_non_action_messages(self):
        for job, trial, message in [('bad', 'trial', 'ready'), ('123', '../trial', 'ready'),
                                    ('123', 'trial', '[]'), ('123', 'trial', '{"note":"' + 'x'*4096 + '"}')]:
            with self.assertRaises(ValueError):
                control_command(Path('/tmp/project'), job, trial, message)


if __name__ == '__main__':
    unittest.main()
