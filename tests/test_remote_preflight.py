import unittest

from scripts.remote_preflight import infrastructure_ready


class RemotePreflightTests(unittest.TestCase):
    def test_one_bad_game_does_not_hide_other_accessible_pages(self):
        report = {"network": {"openrouter": {"reachable": True}, "game_page": {"reachable": False}},
                  "games": [{"http_status": 403, "screenshot": "blocked.png"},
                            {"http_status": 200, "screenshot": "accessible.png"}]}
        self.assertTrue(infrastructure_ready(report))
        report["games"] = report["games"][:1]
        self.assertFalse(infrastructure_ready(report))

    def test_browser_and_api_must_both_work(self):
        report = {"network": {"openrouter": {"reachable": False}},
                  "games": [{"http_status": 200, "screenshot": "page.png"}]}
        self.assertFalse(infrastructure_ready(report))
        report["network"]["openrouter"]["reachable"] = True
        report["browser_error"] = "launch failed"
        self.assertFalse(infrastructure_ready(report))


if __name__ == "__main__":
    unittest.main()
