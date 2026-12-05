"""Read-only target prerequisite evidence for the two candidate index migrations."""
import sys,json,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261206'
src=root/'source/ops/spug/release-center';sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
queries={
'tables':"SELECT TABLE_NAME,ENGINE,ROW_FORMAT FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('system_electronic_signature','mes_pqc_process_inspection_aggregate_detail') ORDER BY TABLE_NAME;",
'signatureColumn':"SELECT COLUMN_NAME,DATA_TYPE,CHARACTER_MAXIMUM_LENGTH,COLLATION_NAME,IS_NULLABLE FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='system_electronic_signature' AND COLUMN_NAME='idempotency_key';",
'indexes':"SELECT TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX,COLUMN_NAME,SUB_PART,NON_UNIQUE,INDEX_TYPE,IS_VISIBLE,COLLATION FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND ((TABLE_NAME='system_electronic_signature' AND INDEX_NAME='uk_system_esign_idempotency') OR (TABLE_NAME='mes_pqc_process_inspection_aggregate_detail' AND INDEX_NAME='idx_mes_pqc_aggregate_active_order')) ORDER BY TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX;",
'pageSize':'SELECT @@innodb_page_size;'}
module=(src/'intruoyi_remote.py').read_text('utf8').split("if __name__ == '__main__':")[0]
for env in ('test','prod'):
 p=r.profile(env)
 assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
 code=module+'\np='+repr(p)+'\nqueries='+repr(queries)+'\nprint(json.dumps({k:sql(p,q) for k,q in queries.items()}))\n'
 run=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
 assert run.returncode==0, 'Read-only target query failed'
 result=json.loads(run.stdout)
 (out/(env+'-index-origins.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
 print(json.dumps(dict(environment=env,results=result)),flush=True)
