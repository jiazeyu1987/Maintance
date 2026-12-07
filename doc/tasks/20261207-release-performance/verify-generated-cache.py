"""Preserve and remove only byte-for-byte proven generated Python caches."""
import hashlib
import importlib.util
import io
import json
import marshal
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, 'C:/SpugHandoff/release/source/ops/spug/release-center')
from build_worktree_cleanup import _consumers, _linked

target = Path('C:/SpugHandoff/release/performance-20261207')
commit = 'ae1ce33e001011a63db7080fdcded3083f831175'
names = ['build_worktree_cleanup', 'cleanup_worker', 'executor', 'release_order', 'state_store']
expected = {'ops/spug/release-center/__pycache__/' + name + '.cpython-312.pyc' for name in names}


def git(*args):
    return subprocess.check_output(['git', '-C', str(target), *args])


assert git('rev-parse', 'HEAD').decode().strip() == commit
assert not git('status', '--porcelain')
ignored = set(git('ls-files', '--others', '--ignored', '--exclude-standard').decode().splitlines())
assert ignored == expected, 'Unexpected ignored assets'
verified = []
for name in sorted(expected):
    path = target / name
    assert path.resolve().is_relative_to(target) and not _linked(path) and not _linked(path.parent)
    source = path.parent.parent / (path.name.split('.cpython-')[0] + '.py')
    raw = path.read_bytes()
    source_bytes = source.read_bytes()
    assert source_bytes.replace(b'\r\n', b'\n') == git('show', commit + ':' + source.relative_to(target).as_posix())
    assert raw[:4] == importlib.util.MAGIC_NUMBER
    flags, = struct.unpack('<I', raw[4:8])
    assert flags in (0, 1, 3)
    if flags == 0:
        stamp, size = struct.unpack('<II', raw[8:16])
        assert stamp == int(source.stat().st_mtime) & 0xffffffff and size == len(source_bytes)
    else:
        assert raw[8:16] == importlib.util.source_hash(source_bytes)
    stream = io.BytesIO(raw[16:])
    code = marshal.load(stream)
    assert stream.tell() == len(raw) - 16 and Path(code.co_filename).resolve() == source.resolve()
    rebuilt = compile(source_bytes, code.co_filename, 'exec', dont_inherit=True, optimize=0)
    # Version 0 encodes the complete code object without v4 reference/intern
    # flags, which can differ after loading an otherwise identical code object.
    assert code == rebuilt and marshal.dumps(code, 0) == marshal.dumps(rebuilt, 0), 'Compiled cache differs: ' + name
    verified.append((name, path, raw, dict(path=name, cacheSha256=hashlib.sha256(raw).hexdigest(),
                                         sourceSha256=hashlib.sha256(source_bytes).hexdigest())))
backup = Path('C:/SpugHandoff/release/private/release-performance-20261207/cache-originals')
backup.mkdir(exist_ok=False)
for name, path, raw, evidence in verified:
    saved = backup / path.name
    saved.write_bytes(raw)
    assert saved.read_bytes() == raw
_consumers(target)
for name, path, raw, evidence in verified:
    assert not _linked(path) and path.read_bytes() == raw
    path.unlink()
cache_directory = target / 'ops/spug/release-center/__pycache__'
assert not list(cache_directory.iterdir())
cache_directory.rmdir()
result = dict(status='passed', commit=commit, preservedOriginals=True, files=[v[3] for v in verified])
(Path(__file__).parent / 'generated-cache-cleanup.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result))
