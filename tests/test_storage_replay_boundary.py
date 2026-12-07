import unittest

from lakebench.__main__ import storage_replay_boundary


class StorageReplayBoundaryTests(unittest.TestCase):
    def test_saved_mill_state_can_replay_recorded_tooth_tail(self):
        self.assertEqual(storage_replay_boundary(150, 150, 10), 140)
        self.assertEqual(storage_replay_boundary(150, 150), 150)
        self.assertEqual(storage_replay_boundary(140, 150), 140)

    def test_rejects_unbounded_or_impossible_replay(self):
        for saved, logged, tail in ((150, 150, 11), (150, 149, 0),
                                     (5, 150, 10), (150, 150, -1)):
            with self.subTest(saved=saved, logged=logged, tail=tail), self.assertRaises(ValueError):
                storage_replay_boundary(saved, logged, tail)


if __name__ == "__main__":
    unittest.main()
