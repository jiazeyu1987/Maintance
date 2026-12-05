"""Read-only package audit while the original build completes cleanup/NAS."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, 'C:/SpugHandoff/release/mt-refresh-1204')
from ops.release.release_database_contract import validate_package

root = Path('C:/SpugHandoff/release')
tag = '2026-12-04-22-47-37'
commit = '7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
    state = json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
job = next(j for j in state['jobs'] if j['id'] == 'JOB-e11e0b02dc')
seal = job['sealedPackage']
folder = root/'state/packages'/tag
assert Path(seal['directory']).resolve() == folder.resolve()
assert seal['releaseTag'] == tag and seal['gitCommit'] == commit

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

assert digest(folder/'manifest.json') == seal['manifestSha256']
manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
assert manifest['gitCommit'] == commit and manifest['releaseTag'] == manifest['IMAGE_TAG'] == tag
contracts = validate_package(folder, manifest)
for entry in manifest['files']:
    path = (folder/entry['name']).resolve()
    assert path.is_relative_to(folder.resolve())
    assert digest(path) == entry['sha256'], entry['name']
assert digest(folder/'release.tar') == seal['packageSha256']
result = dict(status='PASS', releaseTag=tag, gitCommit=commit,
              manifestSha256=seal['manifestSha256'], packageSha256=seal['packageSha256'],
              files=len(manifest['files']), databaseChecks=len(contracts['checks']),
              scope='Sealed local package integrity only; build completion, NAS, cleanup and deployment remain separate gates')
Path(__file__).with_name('sealed-local-package-audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
