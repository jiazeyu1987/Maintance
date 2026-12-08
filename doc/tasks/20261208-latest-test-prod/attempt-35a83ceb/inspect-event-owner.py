import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');src=root/'source/ops/spug/release-center';out=root/'private/final-test-prod-20261208/prod'
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')));p=r.profile('prod');assert p['host']=='172.30.30.57'
module=(src/'intruoyi_remote.py').read_text('utf-8').split("if __name__ == '__main__':")[0]
queries={
 'eventMetadata':"SELECT EVENT_NAME,DEFINER,TIME_ZONE,EVENT_TYPE,EXECUTE_AT,STATUS,ON_COMPLETION,CREATED,LAST_ALTERED,LAST_EXECUTED,EVENT_COMMENT FROM information_schema.EVENTS WHERE EVENT_SCHEMA=DATABASE();",
 'clock':"SELECT NOW(),UTC_TIMESTAMP(),@@global.event_scheduler,@@global.time_zone,@@system_time_zone;"}
code=module+'\np='+repr(p)+'\nq='+repr(queries)+'\nprint(json.dumps({k:sql(p,v) for k,v in q.items()}))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
assert v.returncode==0,'Readonly event metadata capture failed'
result=json.loads(v.stdout)
old=json.loads((out/'schema-drift-registered.private.json').read_text('utf-8'));new=json.loads((out/'schema-drift-current.private.json').read_text('utf-8'))
result['componentChanges']={k:{f:{'registered':a[f],'current':new['components'][k][f]} for f in a if a[f]!=new['components'][k][f]} for k,a in old['components'].items()}
(out/'event-metadata.private.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
