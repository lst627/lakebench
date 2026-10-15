import hashlib
import unittest
from unittest.mock import Mock

from lakebench.provenance import game_resource_record


class ProvenanceTests(unittest.TestCase):
    def test_hashes_game_resource_without_persisting_body_or_query(self):
        response = Mock(url="https://example.org/game.swf?token=private#fragment", status=200)
        response.body.return_value = b"game fixture"
        record = game_resource_record(response)
        self.assertEqual(record, {"url": "https://example.org/game.swf", "status": 200,
                                 "size_bytes": 12, "sha256": hashlib.sha256(b"game fixture").hexdigest()})

    def test_ignores_other_responses_and_records_hash_failure(self):
        response = Mock(url="https://example.org/private.json", status=200)
        self.assertIsNone(game_resource_record(response))
        response.body.assert_not_called()
        response.url = "https://example.org/game.swf"
        response.body.side_effect = RuntimeError("not available")
        self.assertEqual(game_resource_record(response)["hash_error"], "RuntimeError")


if __name__ == "__main__":
    unittest.main()
