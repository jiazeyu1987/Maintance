import hashlib,json,sqlite3,sys
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'mt-refresh-1206'))
from ops.release.release_database_contract import validate_package
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",('JOB-726b8490e3',)).fetchone()[0])
pkg=job['sealedPackage'];tag=pkg['releaseTag']
assert tag=='2026-12-06-02-11-47' and pkg['gitCommit']=='1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2'
folder=root/'state/packages'/tag
manifest=json.loads((folder/'manifest.json').read_text('utf8'))
assert manifest['gitCommit']==pkg['gitCommit'] and manifest['releaseTag']==manifest['IMAGE_TAG']==tag
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==pkg['manifestSha256']
with (folder/'release.tar').open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==pkg['packageSha256']
checks=validate_package(folder,manifest)
for item in manifest['files']:
    path=(folder/item['name']).resolve()
    assert path.is_relative_to(folder.resolve())
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==item['sha256'],item['name']
report=dict(status='PASS',releaseTag=tag,gitCommit=pkg['gitCommit'],files=len(manifest['files']),databaseChecks=len(checks['checks']),manifestSha256=pkg['manifestSha256'],packageSha256=pkg['packageSha256'],scope='Independent sealed-package integrity only; original build closeout and NAS publication still pending')
(task/'sealed-pending-audit.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
