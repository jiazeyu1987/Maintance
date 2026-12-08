import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).parent;repo=Path('C:/SpugHandoff/release/mt-operational-events-1208')
base='2db8d911961834daf930e15caf1178b378516d58'
files=['intruoyi_executor.py','intruoyi_runtime.py','intruoyi_runtime_agent.py','intruoyi_remote.py']
result=[]
for name in files:
 path='ops/spug/release-center/'+name
 blob=subprocess.check_output(['git','-C',str(repo),'show',base+':'+path])
 actual=(Path('C:/SpugHandoff/release/source')/path).read_bytes()
 result.append(dict(path=path,exactMatch=blob==actual,normalizedMatch=blob.replace(b'\r\n',b'\n')==actual.replace(b'\r\n',b'\n'),
                    actualSha256=hashlib.sha256(actual).hexdigest(),baseSha256=hashlib.sha256(blob).hexdigest()))
report=dict(base=base,files=result)
(task/'installed-base.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
