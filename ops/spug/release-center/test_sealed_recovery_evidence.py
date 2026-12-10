import os
import tempfile
import unittest
from pathlib import Path

from intruoyi_recovery_agent import sealed_file_identity, sealed_tree_identity


class SealedRecoveryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)

    def tearDown(self):self.temp.cleanup()

    def test_file_identity_rejects_same_size_rewrite(self):
        path=self.root/'artifact.bin';path.write_bytes(b'original')
        sealed=sealed_file_identity(path)
        if os.name=='nt':
            replacement=self.root/'replacement.bin';replacement.write_bytes(b'changed!');os.replace(replacement,path)
        else:
            path.write_bytes(b'changed!')
        self.assertNotEqual(sealed_file_identity(path),sealed)

    def test_linux_ctime_detects_same_size_rewrite_with_restored_mtime(self):
        if os.name=='nt':self.skipTest('Linux ctime semantics are required for this filesystem check')
        path=self.root/'artifact.bin';path.write_bytes(b'original')
        before=path.stat();sealed=sealed_file_identity(path)
        path.write_bytes(b'changed!')
        os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
        after=path.stat()
        self.assertEqual(after.st_mtime_ns,before.st_mtime_ns)
        self.assertNotEqual(after.st_ctime_ns,before.st_ctime_ns)
        self.assertNotEqual(sealed_file_identity(path),sealed)

    def test_tree_identity_rejects_content_and_member_changes(self):
        volume=self.root/'volume';volume.mkdir();item=volume/'data';item.write_bytes(b'original')
        sealed=sealed_tree_identity(volume)
        if os.name=='nt':
            replacement=self.root/'replacement.bin';replacement.write_bytes(b'changed!');os.replace(replacement,item)
        else:
            item.write_bytes(b'changed!')
        self.assertNotEqual(sealed_tree_identity(volume),sealed)
        (volume/'new-file').write_bytes(b'new')
        self.assertNotEqual(sealed_tree_identity(volume),sealed)


if __name__=='__main__':unittest.main()
