import json,sqlite3,subprocess,psutil
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/final-d7a029af8'
tag='2026-12-05-02-19-52'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    jobs=[json.loads(r[0]) for r in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j")]
original=next(j for j in jobs if j['id']=='JOB-c5b7e6e42d')
assert original['status']=='failed' and original['currentStep']=='publish-original-package-to-nas'
assert original['releaseTag']==tag and not original.get('effectsStarted') and not original.get('resolution')
assert original['buildWorktreeCleanup']['ownershipVerified'] is True
target=Path(original['buildWorktree'])
assert not target.exists()
listing=subprocess.check_output(['git','-C','C:/Users/D01021/Documents/ChatGPT/IntRuoyi','worktree','list','--porcelain']).decode()
assert target.as_posix() not in listing.replace('\\','/')
assert not any(j['status'] in ('running','queued') for j in jobs)
assert psutil.Process(68024).create_time()==1796215283.485823
for proc in psutil.process_iter(['name','cmdline']):
    args=proc.info.get('cmdline') or []
    assert not (proc.info.get('name','').lower()=='git.exe' and 'remove' in args and any(target.as_posix().casefold() in a.replace('\\','/').casefold() for a in args))
audit=json.loads(Path(__file__).with_name('sealed-pending-audit.json').read_text('utf8'))
assert audit['status']=='PASS' and audit['packageSha256']==original['sealedPackage']['packageSha256']
payload=dict(applicationId='intruoyi',releaseTag=tag,jobId=original['id'],decision='retry',requestId='refresh-d7a029af8-resume-sealed-20261205',note='Continue authorized current int_main release from the unchanged independently verified sealed package. Original Git removal exceeded180seconds; owned orphan29528 exited, exact checkout physically removed and unregistered. Preserve timeout history; complete formal original-package cleanup proof and NAS registration without compilation or deployment.')
with (out/'resume-sealed-intent.json').open('x',encoding='utf8') as f:json.dump(payload,f,indent=2)
config=json.loads((root/'executor.private.json').read_text('utf8'))
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-refresh-d7a029af8'})
with urlopen(request,timeout=60) as response:value=json.load(response)
(out/'resume-sealed-submission.json').write_text(json.dumps(value,indent=2),encoding='utf8')
print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
