import json,hashlib,subprocess
from pathlib import Path
task=Path(__file__).parent;new=task.parent/'final-d7a029af8';new.mkdir(exist_ok=True)
old='20fa2d04b75a66c4a6343313032a1438552a13d2';commit='d7a029af8f0f920c486e783ae964cbdc31a736d5'
repo=Path('C:/SpugHandoff/release/app-refresh-1205')
assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()==commit
changed=subprocess.check_output(['git','-C',str(repo),'diff','--name-only',old,commit],text=True).splitlines()
assert set(changed)=={'IntRuoyiBackend/yudao-module-mes/src/test/java/cn/iocoder/yudao/module/mes/service/pro/route/MesProRouteServiceImplDisplayFieldsTest.java','IntRuoyiFronted/tests/route-name-save-snapshot-token.test.cjs'}
for name in ('integrate-candidate.py','verify-frontend.py','verify-backend.py','preflight-candidate.py','check-test-target.py','submit-build.py','progress.py','bind-migration-evidence.py','prepare-tools.py','frontend-validation-files.json'):
 s=(task/name).read_text('utf8').replace(old,commit).replace('latest-20fa2d04b','final-d7a029af8')
 if name=='submit-build.py':s=s.replace("out/'isolated-frontend-lf.json'","out/'isolated-frontend.json'")
 if name=='verify-backend.py':s=s.replace("assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()","assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()")
 with (new/name).open('x',encoding='utf8') as f:f.write(s)
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/final-d7a029af8');out.mkdir(exist_ok=True)
(new/'candidate-identity.json').write_text(json.dumps({'commit':commit,'base':old,'changedFiles':changed,'scope':'Only two test repairs; production tree unchanged from latest remote20fa2d04b'},indent=2),encoding='utf8')
print(json.dumps({'finalCandidate':commit,'taskDirectory':str(new)}))
