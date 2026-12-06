"""Task-specific exact-file cleanup using existing manifest and recovery contracts."""
import hashlib,json,sqlite3,subprocess,sys
from pathlib import Path
ROOT=Path('C:/SpugHandoff/release');TASK=Path(__file__).resolve().parent;SRC=ROOT/'source/ops/spug/release-center'
sys.path.insert(0,str(SRC))
from intruoyi_runtime import Runtime,ssh_source_bytes
from post_release_cleanup import protected_tags,resource_entries
def read_state():
 with sqlite3.connect((ROOT/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:return json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
state=read_state();assert not any(j['status'] in ('running','queued') for j in state['jobs']),'Active release job'
config=json.loads((ROOT/'executor.private.json').read_text('utf8'));r=Runtime(config);p=r.profile('test');assert p['host']=='172.30.30.58'
o=r.observe('test');assert o['backendHealth']['status']=='UP' and o['frontendHttpStatus']==200 and o['maintenance'] is False
assert not o.get('runtimeOpeningPending') and not o.get('backupSourceBindingPending')
class Adapter:
 c=config
 def manifest(self,tag):
  pkg=next(x for x in state['packages'] if x['releaseTag']==tag);path=Path(pkg['directory'])/'manifest.json'
  assert hashlib.sha256(path.read_bytes()).hexdigest()==pkg['manifestSha256']
  return pkg,json.loads(path.read_text('utf8'))
adapter=Adapter();filtered=dict(state,frontendPatches=[],backendPatches=[])
entries=resource_entries(adapter,filtered,'test')
# This explicit test-only retirement is not the automatic three-server collector.
# Lifecycle stage alone does not retain every old tested package forever; all
# unresolved incidents, rehearsals, rollback holds and current versions still do.
held=protected_tags(dict(state,packages=[]))|{o['releaseTag']}
retirement=[]
for pkg in state['packages']:
 tag=pkg['releaseTag']
 accepted=[j for j in state['jobs'] if j.get('releaseTag')==tag and j['action']=='publish-test' and j['status']=='succeeded' and j.get('technicalVerification',{}).get('status')=='passed']
 if pkg.get('activeRehearsal') or not accepted or pkg['stage'] not in ('tested','prod-deployed','prod-accepted','backup-deployed','completed'):
  held.add(tag)
 else:retirement.append(dict(releaseTag=tag,acceptedTestJobIds=[j['id'] for j in accepted]))
(TASK/'retirement-proof.json').write_text(json.dumps(retirement,indent=2),encoding='utf8')
payload=dict(entries=entries,protectedTags=sorted(held),currentReleaseTag=o['releaseTag'],expectedImages=o['images'])
modules={n:(SRC/(n+'.py')).read_text('utf8') for n in ('artifact_files','operation_journal')}
code='import sys,types,json\n'
for name,source in modules.items():
 code+='m=types.ModuleType('+repr(name)+');sys.modules['+repr(name)+']=m;exec(compile('+repr(source)+','+repr(name)+',"exec"),m.__dict__)\n'
code+='profile='+repr(p)+'\npayload='+repr(payload)+'\nmode='+repr(sys.argv[1])+'\n'
if sys.argv[1]=='apply':
 plan=json.loads((TASK/'plan.json').read_text('utf8'));assert plan['currentReleaseTag']==o['releaseTag']
 code+='approved='+repr(plan)+'\n'
code+=(TASK/'remote-cleanup.py').read_text('utf8')
v=subprocess.Popen(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
v.stdin.write(ssh_source_bytes(code));v.stdin.close()
result=None
for line in v.stdout:
 row=json.loads(line)
 if row.get('event')=='result':result=row['value']
 else:print(json.dumps(row,ensure_ascii=False),flush=True)
stderr=v.stderr.read();rc=v.wait()
if rc:
 print('Remote operation failed; inspect receipt before retry',rc);print(stderr.decode('utf8',errors='replace')[-2500:]);sys.exit(rc)
assert result is not None
(TASK/('plan.json' if sys.argv[1]=='plan' else 'result.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps({k:result[k] for k in result if k not in ('files','retained','protectedFiles','removed')},ensure_ascii=False))
print('files=',len(result.get('files',[])),'removed=',len(result.get('removed',[])),'retained=',len(result.get('retained',[])))
