"""Verify actual post-release event and timezone against the approved originals."""
import hashlib,json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from registered_operational_events import digest
out=root/'private/final-test-prod-20261208/prod/events-attempt'
final=json.loads((out/'prod-final-runtime-verification.json').read_text('utf-8'));assert final['status']=='PASS'
c=json.loads((root/'executor.private.json').read_text('utf-8-sig'));r=Runtime(c);p=r.profile('prod')
assert p['host']=='172.30.30.57'
module=(root/'source/ops/spug/release-center/intruoyi_remote.py').read_text('utf-8').split("if __name__ == '__main__':")[0]
code=module+'\np='+repr(p)+'''\nmetadata=operational_event_metadata(p)
container=json.loads(subprocess.check_output(['docker','inspect',p['backend']]))[0]
zones=[v for v in container['Config']['Env'] if v.startswith('DCC_WORKFLOW_ZONE_ID=')]
print(json.dumps(dict(events=metadata,zones=zones)))
'''
run=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=90)
assert run.returncode==0,'Post-release event/timezone read failed'
value=json.loads(run.stdout)
original=json.loads((out.parent/'operational-event-metadata.private.json').read_text('utf-8'))
assert value['events']==original,'Approved event changed'
assert value['zones']==['DCC_WORKFLOW_ZONE_ID=Asia/Shanghai'],'Timezone changed'
observation=r.observe('prod');proof=observation['operationalEventProof']
live=json.loads((task/'live-readonly-install-result.json').read_text('utf-8'))
for key in ('contractSha256','fullSchemaSha256','applicationSchemaSha256'):assert proof[key]==live[key]
(out/'retained-event-timezone.private.json').write_text(json.dumps(value),encoding='utf-8')
report=dict(status='PASS',releaseTag=final['releaseTag'],eventName=original[0]['name'],eventMetadataSha256=digest(original[0]),
 eventUnchanged=True,timezone='Asia/Shanghai',schemaSha256=proof['fullSchemaSha256'],contractSha256=proof['contractSha256'])
(task/'preservation-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
