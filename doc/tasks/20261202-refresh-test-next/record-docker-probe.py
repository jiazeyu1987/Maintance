import hashlib, json, subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release')
folder=root/'state/packages/2026-12-02-21-27-40/build-context'
worktree=root/'build/2026-12-02-21-27-40'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(folder/'app.jar')==digest(worktree/'IntRuoyiBackend/yudao-server/target/yudao-server-exec.jar')
info=json.loads((folder/'release-info.json').read_text(encoding='utf-8'))
assert info['sourceCommit']=='82e01988789eadbbcf567637fcbb77ee17246f81'
name='intruoyi-build-probe:refresh-212740-backend'
image=json.loads(subprocess.check_output(['docker','image','inspect',name]))[0]
assert name in image['RepoTags']
report=dict(originalJob='JOB-e942328408',originalStatus='failed',probeImage=name,probeImageId=image['Id'],dockerfileSha256=digest(folder/'Dockerfile.backend'),jarSha256=digest(folder/'app.jar'),releaseInfo=info,scope='same failed backend context rebuilt as a diagnostic only; not a sealed release')
(root/'private/refresh-test-20261202/docker-probe.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ('originalJob','probeImage','probeImageId','dockerfileSha256','jarSha256')}))
