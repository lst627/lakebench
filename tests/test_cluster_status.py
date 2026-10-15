from pathlib import Path
import tempfile
import unittest

from scripts.cluster_status import read_json


class ClusterStatusTests(unittest.TestCase):
    def test_partial_metadata_is_an_observation_warning_not_a_job_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'progress.json'
            path.write_text('{')
            data, warning=read_json(path)
            self.assertIsNone(data)
            self.assertEqual(warning,'JSONDecodeError')
            path.write_text('{"status":"running"}')
            self.assertEqual(read_json(path),({'status':'running'},None))


if __name__=='__main__':
    unittest.main()
