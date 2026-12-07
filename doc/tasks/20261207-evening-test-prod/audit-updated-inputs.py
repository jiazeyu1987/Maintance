"""Read committed inputs to check whether the reported blocking preconditions changed."""
import json
import subprocess
from pathlib import Path
from datetime import datetime,timezone

repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
old='5a41fdf124f507eb70397e00d9cb16360e933205'
new='5ed4ce536866f786702dd6ddd3cedd9e5e98240f'
def git(*args):
    return subprocess.check_output(['git','-C',str(repo),*args])
assert git('rev-parse','HEAD').decode().strip()==new
assert git('rev-parse','origin/int_main').decode().strip()==new
paths=[
 'IntRuoyiFronted/tests/e2e/release-task-notification-recovery-behavior.spec.cjs',
 'IntRuoyiFronted/tests/unit/approval-opinion-policy.test.cjs',
 'IntRuoyiFronted/tests/unit/dcc-workflow-distribution.test.cjs',
 'IntRuoyiBackend/yudao-module-mes/src/test/resources/sql/create_tables.sql',
 'IntRuoyiBackend/yudao-module-mes/src/main/java/cn/iocoder/yudao/module/mes/dal/dataobject/pro/route/MesProRouteDO.java',
 'IntRuoyiBackend/yudao-module-mes/src/test/java/cn/iocoder/yudao/module/mes/service/pro/frontline/MesFrontlinePqcPatrolRoundTest.java',
 'IntRuoyiBackend/yudao-module-mes/src/main/java/cn/iocoder/yudao/module/mes/service/pro/frontline/MesFrontlinePqcContextServiceImpl.java'
]
identities=[]
for path in paths:
    a=git('rev-parse',old+':'+path).decode().strip()
    b=git('rev-parse',new+':'+path).decode().strip()
    identities.append(dict(path=path,oldBlob=a,newBlob=b,unchanged=a==b))
missing=[]
for path in ['srm/supplier-access/index.vue','srm/framework-plan/index.vue','srm/procurement-plan/index.vue','srm/supplier-portal/review/index.vue','srm/payment-execution/index.vue','srm/purchase-order/my.vue']:
    full='IntRuoyiFronted/src/views/'+path
    result=subprocess.run(['git','-C',str(repo),'cat-file','-e',new+':'+full],capture_output=True)
    missing.append(dict(path=full,presentInCommit=result.returncode==0))
schema=git('show',new+':'+paths[3]).decode('utf-8')
route=schema.split('CREATE TABLE IF NOT EXISTS "mes_pro_route" (',1)[1].split(');',1)[0]
report=dict(observedAt=datetime.now(timezone.utc).isoformat(),previousCommit=old,updatedCommit=new,
            changedFiles=git('diff','--no-ext-diff','--name-only',old,new).decode().splitlines(),
            inputs=identities,srmPages=missing,h2RouteColumns={k:'"'+k+'"' in route for k in ['parent_id','node_type']},
            status='BLOCKED',scope='Committed-input comparison only; no new-candidate test run claimed')
Path(__file__).with_name('updated-input-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(dict(commit=new,unchangedBlockingInputs=sum(x['unchanged'] for x in identities),missingSrmPages=sum(not x['presentInCommit'] for x in missing),h2RouteColumns=report['h2RouteColumns'],status=report['status'])))
