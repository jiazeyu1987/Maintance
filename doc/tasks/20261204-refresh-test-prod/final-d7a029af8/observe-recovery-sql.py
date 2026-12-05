import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');src=root/'source/ops/spug/release-center'
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test')
assert p['host']=='172.30.30.58'
m=(src/'intruoyi_remote.py').read_text('utf8').split("if __name__ == '__main__':")[0]
query="SELECT ID,TIME,STATE,INFO FROM information_schema.PROCESSLIST WHERE ID<>CONNECTION_ID() AND (INFO LIKE 'CHECKSUM TABLE %' OR INFO LIKE 'DESCRIBE %');"
code=m+'\np='+repr(p)+'\nprint(json.dumps(dict(recoveryQueries=sql(p,'+repr(query)+'))))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert v.returncode==0
print(v.stdout.decode('utf8'))
