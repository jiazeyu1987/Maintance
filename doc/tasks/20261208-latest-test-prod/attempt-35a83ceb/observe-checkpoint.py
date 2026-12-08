"""Read recovery file metadata from the original bound deployment directory."""
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

root = Path('C:/SpugHandoff/release')
base = root / 'private/final-test-prod-20261208'
env = sys.argv[1]
assert env in ('test', 'prod')
out = base if env == 'test' else base / 'prod/events-attempt'
sys.path.insert(0, str(root / 'source/ops/spug/release-center'))
from state_store import read_state
from intruoyi_runtime import Runtime, ssh_source_bytes
state = read_state(root / 'state/state.sqlite3')
submission = json.loads((out / ('publish-test-submission.json' if env == 'test' else 'promote-submission.json')).read_text(encoding='utf-8'))
job = next(j for j in state['jobs'] if j['id'] == submission['id'])
runtime = Runtime(json.loads((root / 'executor.private.json').read_text(encoding='utf-8-sig')))
runtime.operation_context.binding = (job, lambda: None)
profile = runtime.profile(env)
assert profile['host'] == {'test': '172.30.30.58', 'prod': '172.30.30.57'}[env]
directory = profile['stagingRoot'] + '/' + job['releaseTag']
source = 'import json\nfrom pathlib import Path\np=Path(' + repr(directory) + ')\n' + '''
progress_path=p/'deployment-progress.private.json'
progress=json.loads(progress_path.read_text()) if progress_path.exists() else {}
selected={k:progress[k] for k in ('phase','step','state','status','lastCompletedStep','finishedAt') if k in progress}
print(json.dumps(dict(files=[dict(name=f.name,size=f.stat().st_size,modified=f.stat().st_mtime) for f in sorted(p.glob("recovery*")) if f.is_file()],receipts=[dict(name=f.name,modified=f.stat().st_mtime) for f in sorted(p.glob("*.json")) if f.is_file()],progress=selected)))
'''
result = subprocess.run(['ssh', *runtime.ssh_options(), 'root@' + profile['host'], profile['python'] + ' -'],
                        input=ssh_source_bytes(source), capture_output=True, timeout=45)
assert result.returncode == 0, 'Read-only checkpoint metadata observation failed'
metadata=json.loads(result.stdout)
report = {'environment': env, 'releaseTag': job['releaseTag'], 'jobId': job['id'],
          'observedAt': datetime.now(timezone.utc).isoformat(), 'files': metadata['files'], 'receipts':metadata['receipts'], 'progress':metadata['progress']}
with (out / 'checkpoint-metadata.private.jsonl').open('a', encoding='utf-8') as stream:
    stream.write(json.dumps(report) + '\n')
print(json.dumps(report))
