import hashlib,json,sqlite3
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release')
binding=json.loads((task/'release-binding.json').read_text(encoding='utf-8'))
folder=root/'state/packages'/binding['releaseTag']
manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(binding['buildJobId'],)).fetchone()
    job=json.loads(row[0])
package=job['sealedPackage']
assert manifest['gitCommit']==binding['commit'] and manifest['releaseTag']==binding['releaseTag']
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==package['manifestSha256']
report=dict(releaseTag=binding['releaseTag'],commit=binding['commit'],buildJobId=job['id'],jobStatus=job['status'],packageSha256=package['packageSha256'],manifestSha256=package['manifestSha256'],images=manifest['images'],buildWorktreeCleanup=job.get('buildWorktreeCleanup'),backendArtifactStatus=job.get('backendArtifactContract',{}).get('status'))
(task/'sealed-package.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
