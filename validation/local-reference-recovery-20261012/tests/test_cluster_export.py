from pathlib import Path
import json
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.cluster_export import selected_files, terminal_observation


class ClusterExportTests(unittest.TestCase):
    def test_only_terminal_allowlisted_artifacts_are_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            folder=root/'runs/trial/20261010T000000Z-abcd'
            folder.mkdir(parents=True)
            (folder/'0000-after.png').write_bytes(b'image')
            (folder/'0000-returned-response.json').write_text('{}')
            (folder/'recovery-dispatch-review.json').write_text('{}')
            (folder/'browser-storage.json').write_text('private')
            (folder/'.env').write_text('private')
            with self.assertRaises(ValueError):
                selected_files(root,'trial')
            (folder/'summary.json').write_text('{}')
            _, files=selected_files(root,'trial')
            self.assertEqual({path.name for path in files},{'0000-after.png','0000-returned-response.json','summary.json','recovery-dispatch-review.json'})
            with self.assertRaises(ValueError):
                selected_files(root,'../trial')

    def test_interrupted_export_requires_terminal_scheduler_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root/'runs/trial/20261011T000000Z-test'
            folder.mkdir(parents=True)
            (folder/'progress.json').write_text('{"status":"running"}')
            (folder/'browser-storage.json').write_text('private')
            manifest = root/'jobs.json'
            manifest.write_text(json.dumps({'id':'trial','job_id':123}))
            with patch('scripts.cluster_export.subprocess.run', side_effect=[
                    SimpleNamespace(stdout=''), SimpleNamespace(stdout='123|FAILED|00:00:04|75:0\n')]):
                observation = terminal_observation('trial', manifest)
            _, files = selected_files(root, 'trial', observation)
            self.assertEqual([path.name for path in files], ['progress.json'])
            self.assertEqual(observation['run'], folder.name)
            for live, accounting in [('123|RUNNING\n','123|FAILED|00:00:04|75:0\n'),
                                     ('','123|REQUEUED|00:00:04|0:0\n'), ('',''),
                                     ('unparseable queue output','123|COMPLETED|00:00:04|0:0\n')]:
                with patch('scripts.cluster_export.subprocess.run', side_effect=[
                        SimpleNamespace(stdout=live), SimpleNamespace(stdout=accounting)]):
                    with self.assertRaises(ValueError):
                        terminal_observation('trial', manifest)
            with patch('scripts.cluster_export.subprocess.run', side_effect=subprocess.CalledProcessError(1, 'squeue')):
                with self.assertRaises(subprocess.CalledProcessError):
                    terminal_observation('trial', manifest)
            with patch('scripts.cluster_export.subprocess.run', side_effect=subprocess.TimeoutExpired('squeue', 30)):
                with self.assertRaises(subprocess.TimeoutExpired):
                    terminal_observation('trial', manifest)
            with self.assertRaises(ValueError):
                terminal_observation('another-trial', manifest)


if __name__ == '__main__':
    unittest.main()
