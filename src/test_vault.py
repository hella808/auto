from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
import accounts, vault, checked_cache
import os

class Protected(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/'access.dpapi'
        path=patch.object(vault,'FILE',self.file)
        path.start()
        self.addCleanup(path.stop)
        if os.name!='nt':
            # Exercise persistence logic only. This is not a test of Windows DPAPI.
            blobs={}
            def fake(raw,decode=False):
                if decode:
                    if raw not in blobs:raise OSError()
                    return blobs[raw]
                marker=os.urandom(16)
                blobs[marker]=raw
                return marker
            mock=patch.object(vault,'transform',side_effect=fake)
            mock.start()
            self.addCleanup(mock.stop)

    def test_roundtrip(self):
        vault.save_user('@First','sample-A','Bearer example-token')
        vault.save_user('Second','sample-B','')
        self.assertEqual(accounts.resolve('FIRST'),'sample-A')
        self.assertEqual(accounts.resolve('@second'),'sample-B')
        self.assertEqual(vault.settings()['token'],'example-token')
        self.assertNotIn(b'sample-A',self.file.read_bytes())
        self.assertRaises(ValueError,vault.save_user,'Third','sample-A','')
        self.assertRaises(ValueError,accounts.resolve,'Third')

    def test_unavailable(self):
        self.file.write_bytes(b'broken')
        self.assertRaises(ValueError,vault.save_user,'First','value','token')
        self.assertEqual(self.file.read_bytes(),b'broken')

    def test_mismatch(self):
        with patch.object(vault,'transform',side_effect=[b'input',b'wrong']):
            self.assertRaises(OSError,vault.save_user,'First','secret','token')
        self.assertFalse(self.file.exists())

    def test_id_history(self):
        path=self.file.with_name('checked.dpapi')
        checked_cache.CheckedCache(path).remember('id12345678')
        self.assertNotIn(b'id12345678',path.read_bytes())
        self.assertTrue(checked_cache.CheckedCache(path).seen('id12345678'))
