"""Use the shipped state API for repository and exported portable layouts."""
from pathlib import Path
from contextlib import closing
import sqlite3
import sys

_parent = Path(__file__).resolve().parent.parent
_sources = [p for p in (_parent / 'release-center',
                       _parent / 'source/ops/spug/release-center')
            if (p / 'state_store.py').is_file()]
if len(_sources) != 1:
    raise RuntimeError('Exactly one shipped release state implementation is required')
sys.path.insert(0, str(_sources[0]))
from state_store import StateStore, migrate_sqlite, process_lock, read_state


def load_history(database):
    return read_state(Path(database))


def replace_paths(value, pairs):
    if isinstance(value, dict):
        return {k: replace_paths(v, pairs) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_paths(v, pairs) for v in value]
    if isinstance(value, str):
        for old, new in pairs:
            for variant in (old, old.replace('\\', '/'), old.replace('/', '\\')):
                if value == variant or value.startswith(variant + '/') or value.startswith(variant + '\\'):
                    return new + value[len(variant):].replace('\\', '/')
    return value


def rebase_history(root, pairs, included):
    """Migrate and rebase only the new, explicitly imported destination copy."""
    root = Path(root)
    with closing(sqlite3.connect((root / 'state.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        legacy = connection.execute('PRAGMA user_version').fetchone()[0] == 0
    if legacy:
        migrate_sqlite(root)
    with process_lock(root):
        store = StateStore(root)
        state = store.load()
        for record in state['packages']:
            record['portableLocalOmission'] = record['releaseTag'] not in included
        store.save(replace_paths(state, pairs))
