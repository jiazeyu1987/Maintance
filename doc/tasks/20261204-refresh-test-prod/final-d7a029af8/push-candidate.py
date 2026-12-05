import json, os, subprocess
from pathlib import Path
task=Path(__file__).parent
repo='C:/Users/D01021/Documents/ChatGPT/IntRuoyi'
commit='d7a029af8f0f920c486e783ae964cbdc31a736d5'
env=dict(os.environ)
env['PATH']='C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14;'+env['PATH']
env['PYTHONUTF8']='1'
env['PYTHONDONTWRITEBYTECODE']='1'
base=['git','-c','http.proxy=http://127.0.0.1:7890','-C',repo]
assert subprocess.check_output(base+['rev-parse','int_main']).decode().strip()==commit
result=subprocess.run(base+['push','origin','int_main'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
(task/'push-output.log').write_bytes(result.stdout)
print(json.dumps(dict(exitCode=result.returncode,log=str(task/'push-output.log'))))
assert result.returncode==0,'Inspect push-output.log'
remote=subprocess.check_output(base+['ls-remote','origin','refs/heads/int_main'],env=env).decode().split()[0]
assert remote==commit
report=json.loads((task/'integration-result.json').read_text(encoding='utf-8'))
report['validation']='Merged local test-only repair verified: frontend752/backend280 PASS; non-force push and remote exact SHA confirmed. Original93 files preserved.'
report['remoteCommit']=remote
(task/'integration-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(dict(status='PASS',remoteCommit=remote)))
