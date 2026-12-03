import hashlib,json,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/promote-223951-20261203'
worktree=root/'prod-223951-20261203'
assert Path.cwd().resolve()==worktree.resolve()
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()=='9bc882398a536c869dd8dba447f7f50e22581b22'
assert not subprocess.check_output(['git','status','--porcelain','--untracked-files=all']).strip()
state=json.loads((out/'state.json').read_text(encoding='utf-8'))
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
package=next(p for p in state['packages'] if p['releaseTag']=='2026-12-02-22-39-51')
assert package['stage']=='tested'
job=next(j for j in state['jobs'] if j['id']=='JOB-95ecb3f957')
assert job['status']=='succeeded' and job['target']=='test' and job['technicalVerification']['status']=='passed'
folder=root/'state/packages'/package['releaseTag']
manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
assert manifest['gitCommit']=='82e01988789eadbbcf567637fcbb77ee17246f81'
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==package['manifestSha256']=='98538d76867f9c146f74a59afc891c47ad670d1c7f24c24ec6b9df239218c00a'
assert package['packageSha256']=='883161ceb98c3d6e93e865af7a10a3306bd926b4f70a8e42d1959fb5ac82750d'
page=json.loads((root/'private/refresh-test-20261202/pages-test/menu-page.review.json').read_text(encoding='utf-8'))
assert page['releaseTag']==package['releaseTag'] and page['status']=='PASS_WITH_OBSERVATIONS' and len(page['checks'])==9 and not page['blockers']
assert hashlib.sha256(Path(page['rawEvidence']).read_bytes()).hexdigest()==page['rawSha256']
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,release_workflow
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'));runtime=Runtime(config)
policy=release_workflow(config)
profile=runtime.profile('prod')
assert profile['host']=='172.30.30.57'
assert profile['acceptanceUrl']=='http://172.30.30.57:38084'
result=dict(status='PASS',releaseTag=package['releaseTag'],sourceCommit=manifest['gitCommit'],worktree=str(worktree),maintenanceCommit='9bc882398a536c869dd8dba447f7f50e22581b22',testJobId=job['id'],packageSha256=package['packageSha256'],manifestSha256=package['manifestSha256'],policy={k:policy.get(k) for k in ('version','productionRecovery','externalRecoveryConfirmed')},acceptanceUrl=profile['acceptanceUrl'])
(out/'preflight.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
