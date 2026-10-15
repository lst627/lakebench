import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.cluster_collect import observed_frame


class ObservationTests(unittest.TestCase):
    def test_initial_frame_is_never_an_acknowledged_action(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            self.assertEqual(observed_frame(folder,'latest'),(0,'initial.png'))
            with self.assertRaisesRegex(TimeoutError,'not a job-liveness'):
                observed_frame(folder,'latest',minimum=1)
            (folder/'steps.jsonl').write_text(json.dumps({'after':'0000-after.png'})+'\n')
            self.assertEqual(observed_frame(folder,'latest',minimum=1),(1,'0000-after.png'))

    def test_setup_waits_for_complete_log_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            log = folder/'setup.jsonl'
            log.write_text('{"after":')
            def finish_write(seconds):
                log.write_text('{"after":"setup-0001.png"}\n')
            with patch('scripts.cluster_collect.time.sleep',side_effect=finish_write):
                self.assertEqual(observed_frame(folder,'setup',minimum=1,wait_seconds=1),(1,'setup-0001.png'))

    def test_invalid_minimum_or_wait_is_rejected(self):
        for minimum, wait in [(-1,0),(True,0),(0,121),(0,float('nan'))]:
            with self.assertRaises(ValueError):
                observed_frame(Path('/unused'),'setup',minimum,wait)


if __name__ == '__main__':
    unittest.main()
