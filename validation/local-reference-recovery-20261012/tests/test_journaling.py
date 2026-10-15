import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from lakebench.journaling import record_returned_response
from lakebench.recovery_accounting import episode_artifact_digest


class JournalingTests(unittest.TestCase):
    def test_response_and_request_identity_are_synced_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            payload = {'model':'fixture', 'input':'unchanged'}
            response = Mock()
            response.model_dump.return_value = {'id':'response-fixture', 'usage':{'total_tokens':7}}
            with patch('lakebench.journaling.os.fsync') as sync:
                record_returned_response(folder, 0, 'run:0', payload, response)
            self.assertEqual(sync.call_count, 2)
            record = json.loads((folder/'0000-returned-response.json').read_text())
            self.assertEqual(record['response'], response.model_dump.return_value)
            self.assertEqual(record['request_id'], 'run:0')
            canonical = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
            self.assertEqual(record['request_sha256'], hashlib.sha256(canonical).hexdigest())
            response.model_dump.assert_called_once_with(mode='json')
            with self.assertRaises(FileExistsError):
                record_returned_response(folder, 0, 'run:0', payload, response)

    def test_response_journal_is_part_of_the_recovery_artifact_seal(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder/'0000-returned-response.json'
            path.write_text('{"fixture":1}')
            original = episode_artifact_digest(folder)
            path.write_text('{"fixture":2}')
            self.assertNotEqual(episode_artifact_digest(folder), original)

    def test_invalid_step_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            for step in (-1, True, '../outside'):
                with self.subTest(step=step), self.assertRaises(ValueError):
                    record_returned_response(Path(directory), step, 'run:0', {}, Mock())
