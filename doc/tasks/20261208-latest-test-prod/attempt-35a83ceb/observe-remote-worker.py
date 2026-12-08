"""Inspect only the bound remote worker identity and process I/O, never arguments."""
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
observation = json.loads((out / 'remote-deploy-observation.private.json').read_text(encoding='utf-8'))
sys.path.insert(0, str(root / 'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime, ssh_source_bytes
runtime = Runtime(json.loads((root / 'executor.private.json').read_text(encoding='utf-8-sig')))
profile = runtime.profile(env)
assert profile['host'] == {'test': '172.30.30.58', 'prod': '172.30.30.57'}[env]
source = 'pid=' + repr(observation['pid']) + '\nexpected=' + repr(observation['processStart']) + '\n' + '''
import json
from pathlib import Path
process=Path('/proc')/str(pid)
fields=(process/'stat').read_text().rsplit(') ',1)[1].split()
assert fields[19]==expected, 'Original worker identity changed'
rows=[]
for current in [pid]+[int(v) for v in (process/'task'/str(pid)/'children').read_text().split()]:
    folder=Path('/proc')/str(current)
    if not folder.exists():continue
    values=(folder/'stat').read_text().rsplit(') ',1)[1].split()
    args=(folder/'cmdline').read_bytes()
    markers=[name for name in ('mysqldump','mysql','tar','sha256sum') if name.encode() in args]
    rows.append(dict(pid=current,name=(folder/'comm').read_text().strip(),state=values[0],userTicks=values[11],systemTicks=values[12],io=(folder/'io').read_text(),programMarkers=markers))
print(json.dumps(rows))
'''
result = subprocess.run(['ssh', *runtime.ssh_options(), 'root@' + profile['host'], profile['python'] + ' -'],
                        input=ssh_source_bytes(source), capture_output=True, timeout=45)
assert result.returncode == 0, 'Bound remote worker observation failed'
report = {'observedAt': datetime.now(timezone.utc).isoformat(), 'operationId': observation['operationId'],
          'jobId': observation['jobId'], 'processes': json.loads(result.stdout)}
with (out / 'worker-progress.private.jsonl').open('a', encoding='utf-8') as stream:
    stream.write(json.dumps(report) + '\n')
print(json.dumps(report))
