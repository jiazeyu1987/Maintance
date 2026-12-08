"""Read real metadata and validate the user-approved event without altering it."""
import hashlib,json,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');mode=sys.argv[1] if len(sys.argv)>1 else 'main'
assert mode in ('main','install')
work=root/('mt-events-install-1208' if mode=='install' else 'mt-operational-events-1208');src=work/'ops/spug/release-center'
out=root/'private/final-test-prod-20261208/prod';task=Path(__file__).parent
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
from registered_operational_events import digest,inspect_events,bind_zero_migration_basis,require_release_window
from intruoyi_build import target_input_plan
c=json.loads((root/'executor.private.json').read_text('utf-8-sig'));r=Runtime(c);p=r.profile('prod')
assert p['host']=='172.30.30.57'
module=(src/'intruoyi_remote.py').read_text('utf-8').split("if __name__ == '__main__':")[0]
code=module+'\np='+repr(p)+'\nr=observe(p)\nprint(json.dumps(dict(raw={k:r[k] for k in ("schema","schemaSha256","databaseIdentity")},events=operational_event_metadata(p))))\n'
process=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=120)
assert process.returncode==0,'Real metadata observation failed'
value=json.loads(process.stdout);raw=value['raw'];events=value['events']
assert len(events)==1 and events[0]['name']=='intruoyi_erp_plan166_enable_20261209_0500'
assert events[0]['executeAtUtc']=='2026-12-08T21:00:00+00:00'
assert raw==json.loads((out/'prod-raw-schema.private.json').read_text('utf-8')),'Origin changed during review'
tag='2026-12-08-19-27-35'
contract=dict(version='registered-operational-events-v1',environment='prod',releaseTag=tag,
    approvalReference='20261208-latest-test-prod/user-confirmed-retain-ERP-0500',
    databaseIdentitySha256=digest(raw['databaseIdentity']),releaseNotAfter='2026-12-09T04:00:00+08:00',
    events=[dict(name=e['name'],sha256=digest(e)) for e in events])
c['targets']['prod']['registeredOperationalEvents']=contract
proof=inspect_events(raw,c['targets']['prod'],events)
require_release_window(proof,max(3600,c.get('operationTimeout',3600))+600)
(out/'operational-event-registration.private.json').write_text(json.dumps(contract,indent=2),encoding='utf-8')
(out/'operational-event-metadata.private.json').write_text(json.dumps(events,indent=2),encoding='utf-8')
current=Runtime(c).observe('prod')
assert current['operationalEventProof']==proof
manifest=json.loads((root/'state/packages'/tag/'manifest.json').read_text('utf-8'))
plan=target_input_plan(manifest['migrations'],current['ledgerRecords'],'prod')
source=json.loads((out/'test-raw-schema.private.json').read_text('utf-8'))['schemaSha256']
basis=bind_zero_migration_basis(proof,source,plan,c['targets']['prod'],tag)
report=dict(status='PASS',releaseTag=tag,mutations=False,eventNames=proof['eventNames'],codeRoot=str(work),
    commit=subprocess.check_output(['git','-C',str(work),'rev-parse','HEAD']).decode().strip(),
    fullSchemaSha256=proof['fullSchemaSha256'],applicationSchemaSha256=proof['applicationSchemaSha256'],
    contractSha256=proof['contractSha256'],applyCount=sum(x['action']=='APPLY' for x in plan['items']),
    releaseNotAfter=contract['releaseNotAfter'],sourceSchemaSha256=source,
    observations='Actual SSH/MySQL metadata and complete Runtime.observe transport verified; no deployment implied')
(task/('live-readonly-'+mode+'-result.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
