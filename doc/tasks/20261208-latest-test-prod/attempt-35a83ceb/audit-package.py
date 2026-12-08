import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'C:/SpugHandoff/release/mt-repaired-1208')
from ops.release.release_database_contract import validate_package
task=Path(__file__).resolve().parent;pin=json.loads((task/'package-pin.json').read_text('utf-8'))
root=Path('C:/SpugHandoff/release/state/packages')/pin['releaseTag']
manifest=json.loads((root/'manifest.json').read_text('utf-8'))
assert manifest['gitCommit']==pin['gitCommit'] and manifest['releaseTag']==manifest['IMAGE_TAG']==root.name
checks=validate_package(root,manifest)
for entry in manifest['files']:
    path=(root/entry['name']).resolve();assert path.is_relative_to(root.resolve())
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    assert digest==entry['sha256'],entry['name']
assert hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest()==pin['manifestSha256']
result=dict(status='PASS',releaseTag=root.name,gitCommit=manifest['gitCommit'],files=len(manifest['files']),databaseChecks=len(checks['checks']),manifestSha256=pin['manifestSha256'])
(task/'candidate-package-audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
