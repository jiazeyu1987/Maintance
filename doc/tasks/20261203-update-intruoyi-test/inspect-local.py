"""Read configuration identities and current jobs, never credential values."""
import json
import sqlite3
import subprocess
from pathlib import Path

root = Path('C:/SpugHandoff/release')
config = json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
print('CONFIG', json.dumps({k: config.get(k) for k in ('repo', 'stateRoot', 'port', 'buildRoot', 'python', 'workflowMode')}, ensure_ascii=False))
repo = Path(config['repo'])
for label, path in [('repo', repo), ('backend', repo/'IntRuoyiBackend'), ('frontend', repo/'IntRuoyiFronted')]:
    result = {}
    for name, args in [('root', ['rev-parse','--show-toplevel']), ('head', ['rev-parse','HEAD']), ('branch', ['branch','--show-current']), ('status', ['status','--short','--untracked-files=normal'])]:
        proc = subprocess.run(['git','-C',str(path), *args], capture_output=True, encoding='utf-8', check=True)
        result[name] = proc.stdout.strip()
    print(label, json.dumps(result, ensure_ascii=False))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
    jobs = [json.loads(r[0]) for r in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j")]
    safe = [{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep','createdAt','updatedAt')} for j in jobs if j.get('status') in ('running','queued')]
    print('ACTIVE', json.dumps(safe))
    print('RECENT', json.dumps([{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep','createdAt','updatedAt')} for j in jobs[-5:]]))
