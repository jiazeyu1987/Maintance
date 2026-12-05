import hashlib,json,sqlite3,sys
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'mt-refresh-1205'))
from ops.release.release_database_contract import validate_package
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",('JOB-c5b7e6e42d',)).fetchone()[0])
pkg=job['sealedPackage'];tag=pkg['releaseTag']
assert tag=='2026-12-05-02-19-52' and pkg['gitCommit']=='d7a029af8f0f920c486e783ae964cbdc31a736d5'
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
