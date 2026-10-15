from pathlib import Path
import tarfile
import tempfile
import unittest

from scripts.package_source import audit_source, package_source


class PackageSourceTests(unittest.TestCase):
    def test_excludes_credentials_runtime_and_game_binaries_and_is_reproducible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'README.md').write_text('Source package test')
            (root/'lakebench').mkdir()
            (root/'lakebench/core.py').write_text('VALUE = 1\n')
            (root/'lakebench/game.swf').write_bytes(b'game binary')
            (root/'.env').write_text('API_KEY=private-value-not-to-publish\n')
            (root/'runs').mkdir()
            (root/'runs/private.json').write_text('{"private":true}')
            (root/'reports/development-audit').mkdir(parents=True)
            (root/'reports/development-audit/failed-attempts.md').write_text('Private development diagnostics')
            first, second = root/'first.tar.gz', root/'second.tar.gz'
            report = package_source(root, first)
            package_source(root, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertFalse(report['publication_authorized'])
            with tarfile.open(first) as archive:
                self.assertEqual(set(archive.getnames()), {'lakebench/README.md','lakebench/lakebench/core.py'})
                self.assertTrue(all(member.uid == 0 and member.gid == 0 for member in archive.getmembers()))
            with self.assertRaises(ValueError):
                package_source(root, first)

    def test_rejects_embedded_env_values_and_symlinks_without_printing_secret(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            secret = 'private-value-not-to-publish'
            (root/'.env').write_text('API_KEY='+secret+'\n')
            (root/'README.md').write_text(secret)
            with self.assertRaises(ValueError) as caught:
                audit_source(root)
            self.assertNotIn(secret, str(caught.exception))
            (root/'README.md').write_text('safe')
            (root/'scripts').mkdir()
            (root/'scripts/link.py').symlink_to(root/'README.md')
            with self.assertRaisesRegex(ValueError, 'symlink'):
                audit_source(root)


if __name__ == '__main__':
    unittest.main()
