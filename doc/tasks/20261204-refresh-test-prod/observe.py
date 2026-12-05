import concurrent.futures,json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204';out.mkdir(exist_ok=True)
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
active=[{k:j.get(k) for k in ('id','action','status','releaseTag')} for j in state['jobs'] if j['status']=='running' or (j['status']=='interrupted' and not j.get('resolution'))]
print(json.dumps({'active':active}));assert not active
def observe(env):
 v=r.observe(env);(out/(env+'-before.private.json')).write_text(json.dumps(v,indent=2),encoding='utf-8')
 return env,{k:v.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending','backupSourceBindingPending')}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: result=dict(pool.map(observe,['test','prod']))
Path(__file__).with_name('before-summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
