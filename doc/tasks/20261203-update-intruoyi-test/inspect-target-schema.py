import json
import subprocess
import sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
src=root/'mt-test-1203/ops/spug/release-center'
sys.path[:0]=[str(src)]
from intruoyi_runtime import Runtime, ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
p=r.profile('test')
assert p['host']=='172.30.30.58'
queries={
 'activeOrderShape':'DESCRIBE mes_pro_process_pool_active_order;',
 'scheduleOrderShape':'DESCRIBE mes_pro_schedule_order;',
 'materialTables':"SHOW TABLES LIKE 'mes_pro_order_material_revision';",
 'storageDefaults':"SELECT @@SESSION.default_storage_engine, DEFAULT_CHARACTER_SET_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=DATABASE();",
}
module=(src/'intruoyi_remote.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
code=module+'\np='+repr(p)+'\nq='+repr(queries)+'\nprint(json.dumps({k:sql(p,v) for k,v in q.items()}))\n'
run=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=90)
assert run.returncode==0,'Read-only schema inspection failed'
value=json.loads(run.stdout)
(Path(__file__).parent/'target-schema.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps(value))
