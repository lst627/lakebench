import base64
import hashlib
import json
import unittest
from unittest.mock import Mock

from lakebench.core import decide_retained
from lakebench.reasoning import (RetainedConversation, request_manifest,
                                 verify_request_manifest_images)


def observation(png):
    return {'role': 'user', 'content': [
        {'type': 'input_text', 'text': '{"view":"room"}'},
        {'type': 'input_image', 'image_url': 'data:image/png;base64,' + base64.b64encode(png).decode(),
         'detail': 'high'}]}


class RequestManifestTests(unittest.TestCase):
    def test_ordered_manifest_verifies_images_without_exposing_payload(self):
        old, new = b'old-png', b'new-png'
        old_ref = {'run': 'ancestor', 'file': '0000-before.png'}
        new_ref = {'run': 'child', 'file': '0001-before.png'}
        conv = RetainedConversation('system secret')
        conv.commit(observation(old), [{'id': 'reason-1', 'type': 'reasoning',
                                         'encrypted_content': 'private-cipher'}], ref=old_ref)
        sent = conv.turn_input(observation(new))
        manifest = request_manifest(conv, sent, new_ref, lambda ref: {old_ref['run']: old,
                                                                       new_ref['run']: new}[ref['run']])
        self.assertEqual(manifest['input_items'], 4)
        self.assertEqual([row['role'] for row in manifest['items']], ['system', 'user', None, 'user'])
        self.assertEqual(manifest['items'][1]['parts'][1]['image'], old_ref)
        self.assertEqual(manifest['items'][3]['parts'][1]['image_sha256'], hashlib.sha256(new).hexdigest())
        load = lambda ref: {old_ref['run']: old, new_ref['run']: new}[ref['run']]
        verify_request_manifest_images(manifest, load)
        with self.assertRaisesRegex(ValueError, 'differs from its manifest'):
            verify_request_manifest_images(manifest, lambda ref: b'changed' if ref == old_ref else new)
        encoded = json.dumps(manifest)
        for secret in ('system secret', 'private-cipher', base64.b64encode(old).decode()):
            self.assertNotIn(secret, encoded)

    def test_changed_reference_or_sent_input_fails_closed(self):
        png = b'image'
        conv = RetainedConversation('system')
        ref = {'run': 'run', 'file': '0000-before.png'}
        sent = conv.turn_input(observation(png))
        with self.assertRaisesRegex(ValueError, 'differs'):
            request_manifest(conv, sent, ref, lambda _ref: b'other')
        client = Mock()
        with self.assertRaisesRegex(ValueError, 'changed after its manifest'):
            decide_retained(client, 'model', conv, observation(png), 100,
                            expected_input_sha256='wrong')
        client.responses.create.assert_not_called()


if __name__ == '__main__':
    unittest.main()
