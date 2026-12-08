"""Fast-forward only the verified result and preserve unrelated local edits."""
import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'));repo=Path(config['repo'])
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))['commit']
def git(*args):return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])
def snapshot():
    status=git('status','--porcelain=v1','-z','--untracked-files=all');files={}
    for row in status.decode('utf-8').split('\0'):
        if not row:continue
        assert row[:2].strip() not in ('R','C')
        p=repo/row[3:];files[row[3:]]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    return dict(statusSha=hashlib.sha256(status).hexdigest(),files=files,stagedSha=hashlib.sha256(git('diff','--cached','--binary')).hexdigest())
for name in ('backend','frontend','preflight'):
    report=json.loads((task/(name+'-result.json')).read_text('utf-8'));assert report['status']=='PASS' and report['commit']==pin
assert git('branch','--show-current').strip()==b'int_main'
assert git('rev-parse','HEAD').decode().strip()=='589e9918a405c8fbc41d1d0363a4aab3c62c6a7e'
before=snapshot();changed=git('diff','--name-only','HEAD',pin).decode().splitlines()
assert not set(changed)&set(before['files'])
private=root/'private/final-test-prod-20261208'
(private/'main-before.json').write_text(json.dumps(before),encoding='utf-8')
with (task/'execution-log.md').open('a',encoding='utf-8') as f:f.write('\nGREEN: experience-preflight -> PASS；最终目标35a83ceb在隔离工作区后端/前端/迁移全部通过，主工作区既有改动无重叠，允许快进融合。\n')
run=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),'merge','--ff-only',pin],capture_output=True)
(private/'main-fast-forward.log').write_bytes(run.stdout+run.stderr)
assert run.returncode==0
assert snapshot()==before
assert git('rev-parse','HEAD').decode().strip()==pin
report=dict(status='PASS',commit=pin,preservedDirtyFiles=len(before['files']),onlyChangedFiles=changed,verifiedExactMergedCommit=True)
(task/'integration-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
