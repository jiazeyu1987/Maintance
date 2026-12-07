"""Real files verify cleanup inspection preserves content and avoids metadata rereads."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_worktree_cleanup as cleanup


def blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


class CleanupScanBudgetTest(unittest.TestCase):
    def test_full_content_verification_without_per_file_metadata_rereads(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); tree={}
            for index in range(200):
                relative='source/part-'+str(index)+'.txt'
                path=root/relative;path.parent.mkdir(exist_ok=True)
                content=('source '+str(index)+'\n').encode()
                path.write_bytes(content);tree[relative]=blob(content)
            original_lstat=os.lstat
            with patch.object(os,'lstat',wraps=original_lstat) as rereads:
                count,links=cleanup._inspect(root,tree,False)
            self.assertEqual(count,200)
            self.assertEqual(links,[])
            self.assertLessEqual(rereads.call_count,4,
                                 'Directory entries already supply metadata; do not reread it for every file')
            (root/'source/part-199.txt').write_text('tampered',encoding='utf8')
            with self.assertRaisesRegex(ValueError,'modified tracked'):
                cleanup._inspect(root,tree,False)

    def test_unknown_file_and_embedded_repository_still_block(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'hidden.secret').write_bytes(b'unknown')
            with self.assertRaisesRegex(ValueError,'Unknown'):
                cleanup._inspect(root,{},False)
            (root/'hidden.secret').unlink();(root/'nested/.git').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'Embedded Git'):
                cleanup._inspect(root,{},False)

    def test_tracked_content_in_generated_directory_still_blocks(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'IntRuoyiFronted/node_modules').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'Tracked content'):
                cleanup._inspect(root,{'IntRuoyiFronted/node_modules/source':blob(b'kept')},False)


if __name__=='__main__':unittest.main()
