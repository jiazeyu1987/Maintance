"""Benchmark private SQLite copies; emit metrics, never release history."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import time


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--destination', required=True)
    parser.add_argument('--implementation')
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    source = Path(args.source).resolve()
    destination = Path(args.destination).resolve()
    destination.mkdir(exist_ok=False)
    database = destination / 'state.sqlite3'
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as origin:
        with closing(sqlite3.connect(database)) as target:
            origin.backup(target)
    with closing(sqlite3.connect(database)) as connection:
        state = json.loads(connection.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
    report = dict(mode='incremental' if args.implementation else 'legacy',
                  jobs=len(state['jobs']), packages=len(state['packages']),
                  originalFingerprint=fingerprint(state), sourceBytes=source.stat().st_size)
    if args.implementation:
        sys.path.insert(0, args.implementation)
        from state_store import StateStore, migrate_sqlite
        started = time.perf_counter()
        migrate_sqlite(destination)
        report['migrationSeconds'] = time.perf_counter() - started
        store = StateStore(destination)
        loaded = store.load()
        report['migrationEqual'] = fingerprint(loaded) == report['originalFingerprint']
        if not report['migrationEqual']:
            raise ValueError('Migrated history differs')
        state = loaded
        save = store.save
    else:
        def save(value):
            payload = json.dumps(value, ensure_ascii=False)
            with closing(sqlite3.connect(database)) as connection:
                connection.execute('PRAGMA synchronous=FULL')
                connection.execute('UPDATE release_state SET payload=? WHERE id=1', (payload,))
                connection.commit()
    # Identical, realistic existing-job log and step mutations in both copies.
    job = next(j for j in state['jobs'] if isinstance(j.get('logs'), list))
    durations = []
    for iteration in range(3):
        job['currentStep'] = 'isolated-performance-probe-' + str(iteration)
        job['logs'].append({'at': 'isolated', 'message': '性能验证副本'})
        started = time.perf_counter()
        save(state)
        durations.append(time.perf_counter() - started)
    report.update(saveSeconds=durations, medianSaveSeconds=statistics.median(durations),
                  finalFingerprint=fingerprint(state))
    if args.implementation:
        report['reloadEqual'] = fingerprint(StateStore(destination).load()) == report['finalFingerprint']
    else:
        with closing(sqlite3.connect(database)) as connection:
            report['reloadEqual'] = fingerprint(json.loads(connection.execute(
                'SELECT payload FROM release_state WHERE id=1').fetchone()[0])) == report['finalFingerprint']
    if not report['reloadEqual']:
        raise ValueError('Saved history differs after reload')
    text = json.dumps(report, ensure_ascii=False, indent=2)
    Path(args.report).write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
