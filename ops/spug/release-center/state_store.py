"""Partitioned transactional state; plain application dict/list objects stay intact.

Save scans structure, but serializes and writes only changed entities/log entries.
Legacy history requires an explicit offline migration before any write.
"""
import argparse
from contextlib import closing
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import sqlite3

SCHEMA_VERSION = 2


def process_lock(root):
    handle = open(Path(root) / 'executor.lock', 'a+b')
    try:
        handle.seek(0)
        handle.write(b'0')
        handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return handle
    except BaseException:
        handle.close()
        raise


def validate(value):
    if not (isinstance(value, dict) and isinstance(value.get('jobs'), list)
            and isinstance(value.get('packages'), list) and isinstance(value.get('environments'), dict)):
        raise ValueError('Invalid release state; refusing to initialize empty history')
    return value


def _same(left, right):
    """Unlike Python equality, distinguish JSON true, 1, and 1.0."""
    if left is right:
        return True
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same(item, right[key]) for key, item in left.items())
    if isinstance(left, (list, tuple)):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and math.isnan(left):
        return math.isnan(right)
    return left == right


def _encode(value):
    return json.dumps(value, ensure_ascii=False)


def _partition(value):
    validate(value)
    documents = {('root', ''): ({key: item for key, item in value.items()
                                if key not in ('jobs', 'packages', 'environments')}, None)}
    orders = {}
    for collection, field in (('jobs', 'id'), ('packages', 'releaseTag')):
        keys, occurrences = [], {}
        for position, item in enumerate(value[collection]):
            identity = item.get(field) if isinstance(item, dict) else None
            if isinstance(identity, str):
                occurrence = occurrences.get(identity, 0)
                occurrences[identity] = occurrence + 1
                key = _encode([identity, occurrence])
            else:
                key = '#' + str(position)
            keys.append(key)
            logs = item.get('logs') if collection == 'jobs' and isinstance(item, dict) else None
            if isinstance(logs, list):
                documents[(collection, key)] = ({name: entry for name, entry in item.items() if name != 'logs'}, logs)
            else:
                documents[(collection, key)] = (item, None)
        orders[collection] = keys
    for key, item in value['environments'].items():
        if not isinstance(key, str):
            # Retain json.dumps' supported non-string object keys and last-key wins.
            key = next(iter(json.loads(_encode({key: None}))))
        documents[('environments', key)] = (item, None)
    return documents, orders


def _schema(connection):
    connection.execute('CREATE TABLE state_meta(id INTEGER PRIMARY KEY CHECK(id=1), generation INTEGER NOT NULL)')
    connection.execute('INSERT INTO state_meta VALUES(1, 0)')
    connection.execute('CREATE TABLE state_documents(collection TEXT NOT NULL, entity_key TEXT NOT NULL, payload TEXT NOT NULL, split_logs INTEGER NOT NULL CHECK(split_logs IN (0,1)), PRIMARY KEY(collection,entity_key))')
    connection.execute('CREATE TABLE state_membership(collection TEXT NOT NULL, position INTEGER NOT NULL, entity_key TEXT NOT NULL, PRIMARY KEY(collection,position), UNIQUE(collection,entity_key))')
    connection.execute('CREATE TABLE state_job_logs(entity_key TEXT NOT NULL, position INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(entity_key,position))')


def _insert_all(connection, documents, orders):
    for (collection, key), (document, logs) in documents.items():
        connection.execute('INSERT INTO state_documents VALUES(?,?,?,?)', (collection, key, _encode(document), int(logs is not None)))
        if logs is not None:
            connection.executemany('INSERT INTO state_job_logs VALUES(?,?,?)',
                                   ((key, index, _encode(item)) for index, item in enumerate(logs)))
    for collection, keys in orders.items():
        connection.executemany('INSERT INTO state_membership VALUES(?,?,?)',
                               ((collection, index, key) for index, key in enumerate(keys)))


def _load_v2(connection):
    metadata = connection.execute('SELECT id,generation FROM state_meta').fetchall()
    if len(metadata) != 1 or metadata[0][0] != 1 or not isinstance(metadata[0][1], int) or metadata[0][1] < 0:
        raise ValueError('Release state generation is missing or invalid')
    documents = {}
    for collection, key, payload, split_logs in connection.execute('SELECT collection,entity_key,payload,split_logs FROM state_documents'):
        if collection not in ('root', 'jobs', 'packages', 'environments') or split_logs not in (0, 1):
            raise ValueError('Invalid release state document')
        document = json.loads(payload)
        if split_logs:
            if collection != 'jobs' or not isinstance(document, dict) or 'logs' in document:
                raise ValueError('Invalid split job logs')
            document['logs'] = []
        documents[(collection, key)] = (document, bool(split_logs))
    for key, position, payload in connection.execute('SELECT entity_key,position,payload FROM state_job_logs ORDER BY entity_key,position'):
        record = documents.get(('jobs', key))
        if record is None or not record[1] or position != len(record[0]['logs']):
            raise ValueError('Release job log sequence is incomplete or orphaned')
        record[0]['logs'].append(json.loads(payload))
    root = documents.pop(('root', ''), None)
    if root is None or not isinstance(root[0], dict) or root[1] or any(key in root[0] for key in ('jobs', 'packages', 'environments')):
        raise ValueError('Release root document is missing or invalid')
    value = root[0]
    value.update(jobs=[], packages=[], environments={})
    for collection, position, key in connection.execute('SELECT collection,position,entity_key FROM state_membership ORDER BY collection,position'):
        if collection not in ('jobs', 'packages') or position != len(value[collection]):
            raise ValueError('Release membership sequence is incomplete')
        record = documents.pop((collection, key), None)
        if record is None:
            raise ValueError('Release member document is missing')
        value[collection].append(record[0])
    for (collection, key), (document, split_logs) in documents.items():
        if collection != 'environments' or split_logs:
            raise ValueError('Release state contains orphaned documents')
        value['environments'][key] = document
    return validate(value), metadata[0][1]


def _load(connection):
    version = connection.execute('PRAGMA user_version').fetchone()[0]
    if version == SCHEMA_VERSION:
        value, generation = _load_v2(connection)
        return value, generation, version
    if version != 0:
        raise ValueError('Unsupported release state schema version: ' + str(version))
    rows = connection.execute('SELECT id,payload FROM release_state').fetchall()
    if len(rows) != 1 or rows[0][0] != 1:
        raise ValueError('Release state row is missing or ambiguous')
    return validate(json.loads(rows[0][1])), None, 0


def read_state(database_path):
    """Read a consistent snapshot without creating, migrating, or changing a DB."""
    uri = Path(database_path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as connection:
        connection.execute('BEGIN')
        return _load(connection)[0]


class StateStore:
    def __init__(self, root):
        self.path = Path(root) / 'state.sqlite3'
        self._baseline = None
        if not self.path.exists():
            if (Path(root) / 'state.json').exists():
                raise ValueError('Legacy state.json requires offline state_store.py --migrate --root before starting')
            self.create(dict(packages=[], jobs=[], environments={}))

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            connection.execute('PRAGMA synchronous=FULL')
        except BaseException:
            connection.close()
            raise
        return connection

    def create(self, value):
        documents, orders = _partition(value)
        _encode(value)
        with self.path.open('xb'):
            pass
        with closing(self.connect()) as connection:
            if connection.execute('PRAGMA journal_mode=WAL').fetchone()[0] != 'wal':
                raise RuntimeError('SQLite WAL is required for concurrent read-only observations')
            with connection:
                connection.execute('BEGIN IMMEDIATE')
                _schema(connection)
                _insert_all(connection, documents, orders)
                connection.execute('PRAGMA user_version=2')
        self._baseline = deepcopy(documents)
        self._orders = deepcopy(orders)
        self._generation = 0
        self._version = SCHEMA_VERSION

    def load(self):
        with closing(self.connect()) as connection:
            connection.execute('BEGIN')
            value, generation, version = _load(connection)
        documents, orders = _partition(value)
        self._baseline = deepcopy(documents)
        self._orders = orders
        self._generation = generation
        self._version = version
        return value

    def save(self, value):
        if getattr(self, '_baseline', None) is None:
            self.load()
        if self._version != SCHEMA_VERSION:
            raise ValueError('Legacy SQLite requires offline state_store.py --migrate-sqlite --root before saving')
        documents, orders = _partition(value)
        removed = self._baseline.keys() - documents.keys()
        changed, log_changes, copied = [], [], {}
        for identity, (document, logs) in documents.items():
            old = self._baseline.get(identity)
            if old is not None and _same(document, old[0]) and _same(logs, old[1]):
                continue
            copied[identity] = deepcopy((document, logs))
            if old is None or not _same(document, old[0]) or (logs is None) != (old[1] is None):
                changed.append((*identity, _encode(document), int(logs is not None)))
            if identity[0] == 'jobs':
                previous = old[1] if old is not None and old[1] is not None else []
                current = logs if logs is not None else []
                updates = [(identity[1], index, _encode(item)) for index, item in enumerate(current)
                           if index >= len(previous) or not _same(item, previous[index])]
                log_changes.append((identity[1], len(current), updates))
        order_changes = {collection: keys for collection, keys in orders.items() if keys != self._orders[collection]}
        # Allocate the replacement cache before committing; SQL failure leaves it untouched.
        baseline = self._baseline.copy()
        for identity in removed:
            del baseline[identity]
        baseline.update(copied)
        next_orders = deepcopy(orders)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            if connection.execute('PRAGMA user_version').fetchone()[0] != SCHEMA_VERSION:
                raise ValueError('Release state schema version changed; refusing to save')
            rows = connection.execute('SELECT id,generation FROM state_meta').fetchall()
            if rows != [(1, self._generation)]:
                raise RuntimeError('Release state generation changed; stale writer must reload')
            for collection, key in removed:
                connection.execute('DELETE FROM state_documents WHERE collection=? AND entity_key=?', (collection, key))
                if collection == 'jobs':
                    connection.execute('DELETE FROM state_job_logs WHERE entity_key=?', (key,))
            connection.executemany('INSERT INTO state_documents VALUES(?,?,?,?) ON CONFLICT(collection,entity_key) DO UPDATE SET payload=excluded.payload,split_logs=excluded.split_logs', changed)
            for key, length, updates in log_changes:
                connection.execute('DELETE FROM state_job_logs WHERE entity_key=? AND position>=?', (key, length))
                connection.executemany('INSERT INTO state_job_logs VALUES(?,?,?) ON CONFLICT(entity_key,position) DO UPDATE SET payload=excluded.payload', updates)
            for collection, keys in order_changes.items():
                connection.execute('DELETE FROM state_membership WHERE collection=?', (collection,))
                connection.executemany('INSERT INTO state_membership VALUES(?,?,?)', ((collection, index, key) for index, key in enumerate(keys)))
            connection.execute('UPDATE state_meta SET generation=generation+1 WHERE id=1')
        self._baseline, self._orders = baseline, next_orders
        self._generation += 1


def migrate(root):
    root = Path(root)
    with process_lock(root):
        value = validate(json.loads((root / 'state.json').read_text('utf-8')))
        store = StateStore.__new__(StateStore)
        store.path = root / 'state.sqlite3'
        store.create(value)
        if not _same(store.load(), value):
            raise RuntimeError('Imported state differs from original JSON')
        return {'migrated': True, 'jobs': len(value['jobs']), 'packages': len(value['packages'])}


def migrate_sqlite(root):
    """Offline v1 -> v2 transaction with a separately verified original backup."""
    root = Path(root)
    path = root / 'state.sqlite3'
    backup = root / 'state.pre-v2.sqlite3'
    with process_lock(root):
        original = read_state(path)
        with closing(sqlite3.connect(path, timeout=5)) as connection:
            if connection.execute('PRAGMA user_version').fetchone()[0] != 0:
                raise ValueError('SQLite migration requires the legacy schema version')
            with backup.open('xb'):
                pass
            with closing(sqlite3.connect(backup)) as destination:
                connection.backup(destination)
            if not _same(read_state(backup), original):
                raise RuntimeError('SQLite migration backup differs from original')
            connection.execute('PRAGMA synchronous=FULL')
            if connection.execute('PRAGMA journal_mode=WAL').fetchone()[0] != 'wal':
                raise RuntimeError('SQLite WAL is required')
            with connection:
                connection.execute('BEGIN IMMEDIATE')
                if not _same(_load(connection)[0], original):
                    raise RuntimeError('SQLite history changed during offline migration')
                _schema(connection)
                documents, orders = _partition(original)
                _insert_all(connection, documents, orders)
                if not _same(_load_v2(connection)[0], original):
                    raise RuntimeError('Migrated SQLite state differs from original')
                connection.execute('DROP TABLE release_state')
                connection.execute('PRAGMA user_version=2')
        return {'migrated': True, 'backup': str(backup), 'jobs': len(original['jobs']), 'packages': len(original['packages'])}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--migrate', action='store_true')
    mode.add_argument('--migrate-sqlite', action='store_true')
    args = parser.parse_args()
    print(json.dumps((migrate_sqlite if args.migrate_sqlite else migrate)(args.root)))
