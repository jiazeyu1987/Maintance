import json,sqlite3,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/update-test-20261203'
binding=json.loads(Path(__file__).with_name('release-binding.json').read_text(encoding='utf-8'))
submission=json.loads((out/'publish-test-submission.json').read_text(encoding='utf-8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()
    assert row
    job=json.loads(row[0])
assert job['releaseTag']==binding['releaseTag'] and job['target']=='test'
operations=[o for o in job.get('remoteOperations',[]) if o['action']=='deploy']
assert len(operations)==1 and operations[0]['env']=='test'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
runtime=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
profile=runtime.profile('test')
assert profile['host']=='172.30.30.58'
assert not job.get('runtimeStagingRoots'),'Inspect actual staging binding before proceeding'
operation=runtime.call('test','inspect-operation',originalOperationId=operations[0]['operationId'],originalJobId=job['id'])
(out/'remote-deployment.json').write_text(json.dumps(operation,indent=2),encoding='utf-8')
print(json.dumps({k:operation.get(k) for k in ('operationId','jobId','status','worker','action','startedAt','finishedAt','errorType')}))
source='import json, subprocess\nfrom pathlib import Path\nworker_pid='+repr(operation.get('pid'))+'\nroot=Path('+repr(profile['stagingRoot'])+')/'+repr(binding['releaseTag'])+'''\n
names=['application-before-stop.private.json','recovery-record.private.json','deployment-pending.json','business-opened.private.json','deployment-progress.private.json']
result={'markers':{n:(root/n).exists() for n in names},'contracts':[]}
rows=[line.split(None,5) for line in subprocess.check_output(['ps','-eo','pid,ppid,comm,etimes,time,wchan','--no-headers'],universal_newlines=True).splitlines()]
selected={str(worker_pid)}
for _ in range(6):
    selected.update(row[0] for row in rows if row[1] in selected)
result['workerProcesses']=[row for row in rows if row[0] in selected]
progress=root/'deployment-progress.private.json'
if progress.exists():
    v=json.loads(progress.read_text(encoding='utf-8'))
    result['progress']={k:v.get(k) for k in ('phase','stage','step','status','updatedAt')}
result['artifacts']=[dict(name=f.name,bytes=f.stat().st_size) for f in root.iterdir() if f.is_file() and (f.name.startswith('recovery-volume-') or f.name.endswith('.sql.gz'))]
for f in sorted(root.glob('database-contract-*.json')):
    result['contracts'].append(dict(file=f.name,proof=json.loads(f.read_text(encoding='utf-8'))))
print(json.dumps(result))
'''
result=subprocess.run(['ssh',*runtime.ssh_options(),'root@'+profile['host'],profile['python']+' -'],input=ssh_source_bytes(source),capture_output=True,timeout=40)
if result.returncode:
    (out/'deployment-inspection-error.log').write_bytes(result.stderr)
    raise RuntimeError('Test deployment evidence read failed; private diagnostics retained')
data=json.loads(result.stdout)
(out/'deployment-contracts.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
print(json.dumps(dict(markers=data['markers'],progress=data.get('progress'),workerProcesses=data.get('workerProcesses'),artifacts=data['artifacts'],contractFiles=[x['file'] for x in data['contracts']])))
