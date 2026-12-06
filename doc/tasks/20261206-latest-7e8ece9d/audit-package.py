import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, 'C:/SpugHandoff/release/mt-latest-7e8ece9d')
from ops.release.release_database_contract import validate_package
root = Path('C:/SpugHandoff/release/state/packages/2026-12-06-19-39-58')
manifest = json.loads((root/'manifest.json').read_text(encoding='utf-8'))
assert manifest['gitCommit'] == '7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9'
assert manifest['releaseTag'] == manifest['IMAGE_TAG'] == root.name
checks = validate_package(root, manifest)
for entry in manifest['files']:
    path = (root/entry['name']).resolve()
    assert path.is_relative_to(root.resolve())
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert digest == entry['sha256'], entry['name']
result = dict(status='PASS', releaseTag=root.name, gitCommit=manifest['gitCommit'], files=len(manifest['files']), databaseChecks=len(checks['checks']), manifestSha256=hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest(), scope='Repaired candidate sealed package integrity only; not deployment or business acceptance')
Path(__file__).with_name('candidate-package-audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
