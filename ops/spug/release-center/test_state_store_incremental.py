"""Partitioned state contracts against real local SQLite files."""
import copy
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import state_store


class IncrementalStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='state-partitions-')
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def sample(self):
        return dict(jobs=[dict(id='old', logs=[dict(message='old')], output='x' * 100000)],
                    packages=[dict(releaseTag='r1')], environments={}, extension={'keep': [1, True, None]})

    def old_database(self, value):
        path = self.root / 'state.sqlite3'
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute('CREATE TABLE release_state(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
            connection.execute('INSERT INTO release_state VALUES(1, ?)', (json.dumps(value),))
        return path

    def test_log_append_does_not_rewrite_documents_or_old_logs(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        store.save(value)
        with closing(store.connect()) as connection, connection:
            connection.executescript("""
                CREATE TRIGGER immutable_document BEFORE UPDATE ON state_documents BEGIN SELECT RAISE(ABORT, 'document rewritten'); END;
                CREATE TRIGGER immutable_log BEFORE UPDATE ON state_job_logs BEGIN SELECT RAISE(ABORT, 'log rewritten'); END;
            """)
        value['jobs'][0]['logs'].append(dict(message='new'))
        store.save(value)
        self.assertEqual(state_store.read_state(store.path), value)

    def test_prepend_reorder_delete_and_unusual_records_roundtrip(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        value['jobs'] += [dict(id='old'), dict(logs=None), 3, dict(logs=[])]
        value['packages'] += [dict(releaseTag='r1'), dict(extra='anonymous')]
        store.save(value)
        value['jobs'].insert(0, dict(id='new', logs=[]))
        value['jobs'] = list(reversed(value['jobs']))
        value['packages'].pop(0)
        value['environments'] = {'test': {'tag': 'new'}}
        store.save(value)
        self.assertEqual(state_store.read_state(store.path), value)
        self.assertNotIn('logs', state_store.read_state(store.path)['jobs'][-3])

    def test_shared_objects_remain_shared_and_nested_changes_persist(self):
        store = state_store.StateStore(self.root)
        evidence = {'nested': {'status': 'before'}}
        value = self.sample()
        value['jobs'][0]['technical'] = evidence
        value['packages'][0].update(history=[evidence], outcome=evidence)
        store.save(value)
        evidence['nested']['status'] = 'after'
        store.save(value)
        self.assertIs(value['jobs'][0]['technical'], evidence)
        self.assertIs(value['packages'][0]['history'][0], evidence)
        self.assertEqual(state_store.read_state(store.path), value)

    def test_equal_numeric_values_with_changed_types_are_saved(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        value['jobs'][0]['number'] = 1
        store.save(value)
        value['jobs'][0]['number'] = True
        store.save(value)
        self.assertIs(state_store.read_state(store.path)['jobs'][0]['number'], True)

    def test_environment_keys_keep_legacy_json_object_semantics(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        value['environments'] = {None: {'key': 'null'}, True: {'key': 'boolean'}, 2.5: {}, '2.5': {'last': True}}
        store.save(value)
        self.assertEqual(state_store.read_state(store.path), json.loads(json.dumps(value)))

    def test_log_edit_truncate_and_remove_roundtrip(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        store.save(value)
        for logs in ([{'message': 'edited'}, {'message': 'extra'}], [], None):
            value['jobs'][0]['logs'] = logs
            store.save(value)
            self.assertEqual(state_store.read_state(store.path), value)
        del value['jobs'][0]['logs']
        store.save(value)
        self.assertEqual(state_store.read_state(store.path), value)

    def test_stale_writer_refuses_to_overwrite(self):
        first = state_store.StateStore(self.root)
        second = state_store.StateStore(self.root)
        before = first.load()
        stale = second.load()
        before['jobs'].append({'id': 'new'})
        first.save(before)
        stale['packages'].append({'releaseTag': 'stale'})
        with self.assertRaisesRegex(RuntimeError, 'changed|stale|generation'):
            second.save(stale)
        self.assertEqual(state_store.read_state(first.path), before)

    def test_transaction_failure_rolls_back_and_does_not_advance_baseline(self):
        store = state_store.StateStore(self.root)
        value = self.sample()
        store.save(value)
        before = copy.deepcopy(value)
        with closing(store.connect()) as connection, connection:
            connection.execute("CREATE TRIGGER fail_log BEFORE INSERT ON state_job_logs BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
        value['jobs'][0]['status'] = 'changed'
        value['jobs'][0]['logs'].append({'message': 'new'})
        with self.assertRaises(sqlite3.IntegrityError):
            store.save(value)
        self.assertEqual(state_store.read_state(store.path), before)
        with closing(store.connect()) as connection, connection:
            connection.execute('DROP TRIGGER fail_log')
        store.save(value)
        self.assertEqual(state_store.read_state(store.path), value)

    def test_readonly_missing_path_does_not_create_file(self):
        path = self.root / 'missing.sqlite3'
        with self.assertRaises(sqlite3.OperationalError):
            state_store.read_state(path)
        self.assertFalse(path.exists())

    def test_legacy_load_and_explicit_migration_keep_original(self):
        value = self.sample()
        path = self.old_database(value)
        self.assertEqual(state_store.read_state(path), value)
        store = state_store.StateStore(self.root)
        self.assertEqual(store.load(), value)
        with self.assertRaisesRegex(ValueError, 'migrat'):
            store.save(value)
        result = state_store.migrate_sqlite(self.root)
        self.assertEqual(state_store.read_state(path), value)
        self.assertEqual(state_store.read_state(Path(result['backup'])), value)
        with closing(sqlite3.connect(path)) as connection, connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 2)
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='release_state'").fetchone())

    def test_migration_refuses_active_executor_lock(self):
        self.old_database(self.sample())
        with state_store.process_lock(self.root):
            script = 'import sys;from state_store import migrate_sqlite;migrate_sqlite(sys.argv[1])'
            result = subprocess.run([sys.executable, '-B', '-c', script, str(self.root)],
                                    cwd=Path(__file__).parent, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(state_store.read_state(self.root / 'state.sqlite3'), self.sample())

    def test_unsupported_schema_is_not_treated_as_empty(self):
        path = self.old_database(self.sample())
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute('PRAGMA user_version=99')
        with self.assertRaisesRegex(ValueError, 'schema|version'):
            state_store.read_state(path)

    def test_schema_change_after_load_refuses_save(self):
        store = state_store.StateStore(self.root)
        value = store.load()
        with closing(sqlite3.connect(store.path)) as connection, connection:
            connection.execute('PRAGMA user_version=99')
        value['jobs'].append({'id': 'new'})
        with self.assertRaisesRegex(ValueError, 'schema|version'):
            store.save(value)

    def test_wal_reader_keeps_one_consistent_snapshot(self):
        store = state_store.StateStore(self.root)
        before = self.sample()
        store.save(before)
        with closing(sqlite3.connect(store.path)) as reader:
            reader.execute('BEGIN')
            self.assertEqual(state_store._load(reader)[0], before)
            after = copy.deepcopy(before)
            after['jobs'][0]['logs'].append({'message': 'after'})
            after['packages'][0]['status'] = 'after'
            store.save(after)
            self.assertEqual(state_store._load(reader)[0], before)
        self.assertEqual(state_store.read_state(store.path), after)

    def test_process_crash_before_commit_keeps_previous_history(self):
        store = state_store.StateStore(self.root)
        before = self.sample()
        store.save(before)
        script = "import os,sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute('BEGIN IMMEDIATE');c.execute(\"UPDATE state_documents SET payload='{}'\");c.execute('DELETE FROM state_job_logs');os._exit(7)"
        result = subprocess.run([sys.executable, '-B', '-c', script, str(store.path)], capture_output=True)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(state_store.read_state(store.path), before)

    def test_migration_sql_failure_keeps_legacy_and_backup(self):
        before = self.sample()
        path = self.old_database(before)
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute('CREATE TABLE state_job_logs(conflicting_column TEXT)')
        with self.assertRaises(sqlite3.OperationalError):
            state_store.migrate_sqlite(self.root)
        self.assertEqual(state_store.read_state(path), before)
        self.assertEqual(state_store.read_state(self.root / 'state.pre-v2.sqlite3'), before)
        with closing(sqlite3.connect(path)) as connection:
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 0)
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='state_meta'").fetchone())

    def test_migration_never_overwrites_existing_backup(self):
        before = self.sample()
        path = self.old_database(before)
        backup = self.root / 'state.pre-v2.sqlite3'
        backup.write_bytes(b'existing evidence')
        with self.assertRaises(FileExistsError):
            state_store.migrate_sqlite(self.root)
        self.assertEqual(backup.read_bytes(), b'existing evidence')
        self.assertEqual(state_store.read_state(path), before)

    def test_executor_legacy_startup_failure_releases_process_lock(self):
        from executor import Executor
        self.old_database(dict(jobs=[], packages=[], environments={}))
        config = dict(applicationId='state-legacy-test', mysqlImage='mysql:8.0.39', stateDir=str(self.root))
        try:
            Executor(config)
        except ValueError as failure:
            self.assertIn('migrat', str(failure))
            # Keep the exception traceback alive so GC cannot conceal a leaked handle.
            with state_store.process_lock(self.root):
                pass
        else:
            self.fail('Legacy executor startup must require migration')

    def test_fenbeitong_legacy_startup_failure_releases_process_lock(self):
        from fenbeitong_executor import FenbeitongExecutor
        self.old_database(dict(jobs=[], packages=[], environments={}))
        target = dict(host='127.0.0.1', python='python3', container='fenbeitong-assistant', port=18734,
                      integrationNetwork='local-test', intRuoyiBackend='backend',
                      ticketValidateUrl='http://backend:48081/admin-api/system/auth/fenbeitong-assistant-ticket/validate')
        config = dict(applicationId='fenbeitong', stateDir=str(self.root),
                      targets={env: dict(target) for env in ('test', 'prod', 'backup')})
        try:
            FenbeitongExecutor(config)
        except ValueError as failure:
            self.assertIn('migrat', str(failure))
            with state_store.process_lock(self.root):
                pass
        else:
            self.fail('Legacy executor startup must require migration')


if __name__ == '__main__':
    unittest.main()
