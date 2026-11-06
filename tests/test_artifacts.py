from pathlib import Path
import tempfile
import unittest

from toolhub.artifacts import ArtifactStore, ArtifactUnavailable


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.now = 100
        root = Path(self.folder.name)
        self.source = root / 'source.pdf'
        self.source.write_bytes(b'result')
        self.store = ArtifactStore(root / 'artifacts', ttl=10, clock=lambda: self.now)
        self.result = self.store.register(self.source, 'document.pdf', 'job-1')

    def test_snapshot_survives_original_removal(self):
        self.source.unlink()
        with self.store.lease(self.result['id']) as (path, metadata):
            self.assertEqual(path.read_bytes(), b'result')
            self.assertEqual(metadata['extension'], 'pdf')

    def test_working_copy_does_not_delete_result(self):
        with self.store.working_copy(self.result['id'], {'pdf'}) as (path, _):
            path.write_bytes(b'changed')
            path.unlink()
        with self.store.lease(self.result['id']) as (path, _):
            self.assertEqual(path.read_bytes(), b'result')

    def test_incompatible_format(self):
        with self.assertRaises(ValueError):
            with self.store.working_copy(self.result['id'], {'png'}):
                self.fail('Formato incompatível aceito')

    def test_expired_reference(self):
        self.now = 110
        with self.assertRaises(ArtifactUnavailable):
            self.store.describe(self.result['id'])
        self.store.cleanup()
        self.assertEqual(list(self.store.root.iterdir()), [])

    def test_active_lease_prevents_cleanup(self):
        with self.store.lease(self.result['id']) as (path, _):
            self.now = 111
            self.store.cleanup()
            self.assertTrue(path.exists())
        self.store.cleanup()
        self.assertFalse(path.exists())

    def test_untrusted_reference_never_becomes_path(self):
        for token in ('../source.pdf', str(self.source), None, 'x' * 129):
            with self.subTest(token=token), self.assertRaises(ArtifactUnavailable):
                self.store.describe(token)
        self.assertTrue(self.source.exists())

    def test_metadata_is_a_copy(self):
        info = self.store.describe(self.result['id'])
        info['extension'] = 'png'
        self.assertEqual(self.store.describe(self.result['id'])['extension'], 'pdf')

    def test_working_copy_is_removed(self):
        with self.store.working_copy(self.result['id'], {'pdf'}) as (path, _):
            self.assertTrue(path.exists())
        self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()
