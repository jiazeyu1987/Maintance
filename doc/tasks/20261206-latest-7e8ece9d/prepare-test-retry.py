"""New attempt receipts; preserve the original failed attempt and restored scheduler audit."""
import json,hashlib,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent;base=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206');dest=base/'test-retry1'
assert json.loads((task/'approved-space-cleanup-result.json').read_text('utf8'))['status']=='PASS'
assert json.loads((task/'retired-owned-upload.json').read_text('utf8'))['status']=='PASS'
dest.mkdir(exist_ok=False);pins=[]
for name in ('scheduler-control.cjs','drain-poll.py','pages-test/menu-page-check.cjs','test-actions.py'):
 s=(base/name).read_text('utf8')
 if name=='test-actions.py':
  s=s.replace("assert not any(j['action'] == mode for j in state['jobs']), 'Original deployment already submitted'", "original=next(j for j in state['jobs'] if j['id']=='JOB-fc02653259')\n        assert original['status']=='failed' and original['resolution']['decision']=='abandon' and not original.get('effectsStarted')\n        assert not any(j['action']==mode and j.get('payload',{}).get('retryOf')==original['id'] for j in state['jobs']), 'Retry already submitted'\n        pre=json.loads((out/'check-prerequisites-submission.json').read_text('utf8'))\n        assert next(j for j in state['jobs'] if j['id']==pre['id'])['status']=='succeeded'")
  s=s.replace("requestId='test-latest-7e8ece9d-2026-12-06-19-39-58-' + mode", "retryOf='JOB-fc02653259', requestId='test-latest-7e8ece9d-2026-12-06-19-39-58-retry1-' + mode")
 p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf8')
 if p.suffix=='.py':compile(s,str(p),'exec')
 else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(p)],check=True)
 pins.append(dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
updates={
 'verify-release.py':[("out=base if env=='test' else base/'prod'","out=base/'test-retry1' if env=='test' else base/'prod'")],
 'observe-deployment.py':[("out=base if env=='test' else base/'prod'","out=base/'test-retry1' if env=='test' else base/'prod'")],
 'review-test-pages.py':[("if env=='prod':base=base/'prod'","base=base/('prod' if env=='prod' else 'test-retry1')")],
 'inspect-ui.py':[("if env=='prod':base=base/'prod'","base=base/('prod' if env=='prod' else 'test-retry1')")],
 'closeout-worktrees.py':[("[('test',out),('prod',out/'prod')]","[('test',out/'test-retry1'),('prod',out/'prod')]")],
 'prod-actions.py':[("(base/'test-final-runtime-verification.json')","(base/'test-retry1/test-final-runtime-verification.json')"),("(base/'database-contract-summary.json')","(base/'test-retry1/database-contract-summary.json')"),("(base/'test-page-review.json')","(base/'test-retry1/test-page-review.json')")]
}
for name,changes in updates.items():
 p=task/name;s=p.read_text('utf8')
 for old,new in changes:assert old in s;s=s.replace(old,new)
 compile(s,str(p),'exec');p.write_text(s,encoding='utf8');pins.append(dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(task/'retry-helper-pins.json').write_text(json.dumps(dict(originalFailedJob='JOB-fc02653259',retryFolder=str(dest),files=pins),indent=2),encoding='utf8')
print('Retry helpers prepared; original receipts unchanged')
