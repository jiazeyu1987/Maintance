import hashlib,json
from pathlib import Path
task=Path(__file__).resolve().parent.parent;root=Path('C:/SpugHandoff/release')
secrets=[]
def visit(value):
    if isinstance(value,dict):
        for key,v in value.items():
            if any(k in key.lower() for k in ('password','secret','token','bridgekey','privatekey')) and isinstance(v,str) and len(v)>5:secrets.append(v)
            visit(v)
    elif isinstance(value,list):
        for v in value:visit(v)
for p in (root/'executor.private.json',root/'private/loginCredentials.json'):
    visit(json.loads(p.read_text('utf-8-sig')))
files=[]
for path in task.rglob('*'):
    if not path.is_file():continue
    assert path.suffix in ('.md','.json','.py','.ps1','.cjs') and '.private.' not in path.name
    raw=path.read_bytes();text=raw.decode('utf-8')
    assert not any(v in text for v in secrets),'Protected value in '+str(path)
    assert ('-----BEGIN '+'PRIVATE KEY-----') not in text
    files.append(dict(path=str(path.relative_to(task)),sha256=hashlib.sha256(raw).hexdigest()))
report=dict(status='PASS',checkedFiles=len(files),utf8=True,protectedCredentialValuesAbsent=True,privateRawFilesAbsent=True)
(task/'public-record-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
