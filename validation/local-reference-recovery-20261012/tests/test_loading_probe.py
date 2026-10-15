import unittest
from unittest.mock import Mock

from scripts.probe_game_loading import CAVE_SWF, CAVE_SWF_PATTERN, CAVE_TRANSLATIONS, diagnostic_text, public_url, relay_asset


class LoadingProbeTests(unittest.TestCase):
    def test_urls_omit_credentials_queries_and_fragments(self):
        self.assertEqual(public_url('https://user:password@example.org/game.xml?secret=value#private'),
                         'https://example.org/game.xml')

    def test_console_url_secrets_are_redacted_and_length_is_bounded(self):
        result = diagnostic_text('failed https://example.org/file?token=private and https://example.org/next#secret')
        self.assertEqual(result, 'failed https://example.org/file and https://example.org/next')
        self.assertEqual(len(diagnostic_text('x' * 4000)), 3000)

    def test_translation_relay_preserves_body_and_limits_origin(self):
        route = Mock()
        route.request.url = CAVE_TRANSLATIONS
        response = route.fetch.return_value
        response.status = 200
        response.headers = {'content-type':'text/xml'}
        response.body.return_value = b'<translations><en>fixture</en></translations>'
        records = []
        relay_asset(route, records, translation=True)
        route.fetch.assert_called_once_with(max_redirects=0, timeout=60000)
        route.fulfill.assert_called_once_with(response=response,
            headers={'content-type':'text/xml', 'access-control-allow-origin':'https://uploads.ungrounded.net'})
        self.assertFalse(records[0]['body_modified'])
        self.assertEqual(records[0]['xml_root'], 'translations')

    def test_capture_hashes_without_changing_swf_headers(self):
        route = Mock()
        route.request.url = CAVE_SWF
        response = route.fetch.return_value
        response.status = 200
        response.headers = {'content-type':'application/x-shockwave-flash'}
        response.body.return_value = b'fixture'
        records = []
        relay_asset(route, records)
        route.fulfill.assert_called_once_with(response=response, headers=response.headers)
        self.assertEqual(records[0]['size_bytes'], 7)

    def test_swf_capture_matches_cache_queries_without_broadening_host_or_path(self):
        self.assertIsNotNone(CAVE_SWF_PATTERN.fullmatch(CAVE_SWF + '?cache=fixture'))
        self.assertIsNone(CAVE_SWF_PATTERN.fullmatch(CAVE_SWF + '/other'))
        self.assertIsNone(CAVE_SWF_PATTERN.fullmatch(CAVE_SWF.replace('uploads.ungrounded.net', 'example.org')))
        self.assertIsNone(CAVE_SWF_PATTERN.search('https://example.org/embed?url=' + CAVE_SWF))
        route = Mock()
        route.request.url = CAVE_SWF + '?cache=fixture'
        response = route.fetch.return_value
        response.status = 200
        response.headers = {}
        response.body.return_value = b'fixture'
        records = []
        relay_asset(route, records)
        self.assertEqual(records[0]['url'], CAVE_SWF)
        route.fulfill.assert_called_once_with(response=response, headers={})

    def test_other_urls_and_access_errors_are_not_relayed(self):
        route = Mock()
        route.request.url = 'https://example.org/private'
        with self.assertRaises(ValueError):
            relay_asset(route, [], translation=True)
        route.fetch.assert_not_called()
        route.request.url = CAVE_TRANSLATIONS
        route.fetch.return_value.status = 403
        with self.assertRaisesRegex(ValueError, 'access challenges'):
            relay_asset(route, [], translation=True)
        route.fulfill.assert_not_called()

    def test_html_is_not_treated_as_a_translation_file(self):
        route = Mock()
        route.request.url = CAVE_TRANSLATIONS
        response = route.fetch.return_value
        response.status = 200
        response.headers = {'content-type':'text/html'}
        response.body.return_value = b'<html>fixture</html>'
        with self.assertRaises(ValueError):
            relay_asset(route, [], translation=True)
        route.fulfill.assert_not_called()
