"""Real SQLite state handoffs must survive both supported storage formats."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'release-center'))
from state_store import StateStore
from state_access import load_history, rebase_history


class StateHandoffTests(unittest.TestCase):
    def test_incremental_history_rebases_only_copied_database(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = dict(jobs=[dict(id='j', status='succeeded', note='中文证据')],
                            packages=[dict(releaseTag='kept', directory='C:/old/packages/kept'),
                                      dict(releaseTag='omitted', directory='C:/old/packages/omitted')],
                            environments={'test': {'releaseTag': 'kept'}})
            store = StateStore(root)
            store.save(original)
            before = load_history(store.path)
            rebase_history(root, [('C:/old', 'E:/new')], {'kept'})
            after = load_history(store.path)
            self.assertEqual(before, original)
            self.assertEqual(after['jobs'], original['jobs'])
            self.assertEqual(after['environments'], original['environments'])
            self.assertEqual(after['packages'][0]['directory'], 'E:/new/packages/kept')
            self.assertFalse(after['packages'][0]['portableLocalOmission'])
            self.assertTrue(after['packages'][1]['portableLocalOmission'])

    def test_legacy_snapshot_is_read_only_until_explicit_import_rebase(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            database = root / 'state.sqlite3'
            original = dict(jobs=[], packages=[], environments={}, extra={'v': '历史'})
            with closing(sqlite3.connect(database)) as connection:
                connection.execute('CREATE TABLE release_state(id INTEGER PRIMARY KEY, payload TEXT)')
                connection.execute('INSERT INTO release_state VALUES(1,?)', (json.dumps(original),))
                connection.commit()
            before = database.read_bytes()
            self.assertEqual(load_history(database), original)
            self.assertEqual(database.read_bytes(), before)
            rebase_history(root, [], set())
            self.assertEqual(load_history(database), original)


if __name__ == '__main__':
    unittest.main()
