import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');src=root/'source/ops/spug/release-center';out=root/'private/final-test-prod-20261208/prod'
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')));p=r.profile('prod');assert p['host']=='172.30.30.57'
registered=json.loads((out/'schema-drift-registered.private.json').read_text('utf-8'))
module=(src/'intruoyi_remote.py').read_text('utf-8').split("if __name__ == '__main__':")[0]
body='''
ids=run(['docker','ps','-aq','--no-trunc']).decode().splitlines()
current=inspect(p['backend'])
result={'registeredContainerRetained':old_id in ids,'currentContainerId':current['Id'],'configurationChangedKeys':[]}
if old_id in ids:
 old=inspect(old_id)
 for section in ('Config','HostConfig','Mounts','NetworkSettings'):
  a=old[section];b=current[section]
  if section=='NetworkSettings':
   result['networks']={'registered':sorted(a['Networks']),'current':sorted(b['Networks'])}
  elif isinstance(a,dict):
   for key in sorted(set(a)|set(b)):
    if a.get(key)!=b.get(key):
     entry={'section':section,'key':key}
     if key=='Env':
      aa=dict(x.split('=',1) for x in a[key]);bb=dict(x.split('=',1) for x in b[key])
      entry['variableNames']=[x for x in sorted(set(aa)|set(bb)) if aa.get(x)!=bb.get(x)]
      if entry['variableNames']==['DCC_WORKFLOW_ZONE_ID']:entry['timezone']={'registered':aa.get('DCC_WORKFLOW_ZONE_ID'),'current':bb.get('DCC_WORKFLOW_ZONE_ID')}
     result['configurationChangedKeys'].append(entry)
  elif a!=b:
   result['configurationChangedKeys'].append({'section':section})
   if section=='Mounts':
    result['mountDiff']={'registered':[{k:x.get(k) for k in ('Type','Source','Destination','Mode','RW')} for x in a],'current':[{k:x.get(k) for k in ('Type','Source','Destination','Mode','RW')} for x in b]}
print(json.dumps(result))
'''
code=module+'\np='+repr(p)+'\nold_id='+repr(registered['components']['backend']['containerId'])+'\n'+body
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
assert v.returncode==0,'Readonly runtime origin inspection failed'
result=json.loads(v.stdout);(out/'runtime-origin-diff.private.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
