import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261206'
src=root/'source/ops/spug/release-center';sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes,migration_id
env=sys.argv[1];assert env in ('test','prod')
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile(env)
assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
tag='2026-12-06-02-11-47';m=json.loads((root/'state/packages'/tag/'manifest.json').read_text('utf8'))
ids=['20261205_mes_pqc_aggregate_active_order_lock_index','20261205_system_esign_full_idempotency_index']
items={migration_id(x):x['sha256'] for x in m['migrations'] if migration_id(x) in ids};assert set(items)==set(ids)
module=(src/'intruoyi_remote.py').read_text('utf8').split("if __name__ == '__main__':")[0]
code=module+'\np='+repr(p)+'\nitems='+repr(items)+'''
columns=sql(p,'DESCRIBE infra_release_migration;')
assert {'migration_id','sha256','status','deleted'} <= {line.split('\\t')[0] for line in columns.splitlines()}
ledger=sql(p,"SELECT migration_id,sha256,status FROM infra_release_migration WHERE deleted=b'0' AND migration_id IN ("+','.join("'"+i+"'" for i in items)+") ORDER BY migration_id;")
rows=[line.split('\\t') for line in ledger.splitlines()]
assert len(rows)==2 and all(row[1]==items[row[0]] and row[2]=='APPLIED' for row in rows)
query="SELECT TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX,COLUMN_NAME,COALESCE(SUB_PART,0),NON_UNIQUE,INDEX_TYPE,IS_VISIBLE,COLLATION FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND ((TABLE_NAME='system_electronic_signature' AND INDEX_NAME='uk_system_esign_idempotency') OR (TABLE_NAME='mes_pqc_process_inspection_aggregate_detail' AND INDEX_NAME='idx_mes_pqc_aggregate_active_order')) ORDER BY TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX;"
raw=sql(p,query);indexes=[line.split('\\t') for line in raw.splitlines()]
expected={'idx_mes_pqc_aggregate_active_order':(['tenant_id','active_order_id','deleted','route_process_id','process_id','sample_no','item_code'],'1'),'uk_system_esign_idempotency':(['tenant_id','idempotency_key','deleted'],'0')}
for name,(fields,nonunique) in expected.items():
 selected=[row for row in indexes if row[1]==name]
 assert [row[3] for row in selected]==fields
 assert all(row[4:] == ['0',nonunique,'BTREE','YES','A'] for row in selected)
print(json.dumps(dict(status='PASS',ledger=rows,indexes=indexes)))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
assert v.returncode==0,'New index shape or migration receipt failed: '+v.stderr.decode('utf8',errors='replace')[-1000:]
proof=json.loads(v.stdout);proof.update(environment=env,releaseTag=tag,gitCommit=m['gitCommit'])
(out/(env+'-new-index-verification.json')).write_text(json.dumps(proof,indent=2),encoding='utf8')
print(json.dumps(proof))
