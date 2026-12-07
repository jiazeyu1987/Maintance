"""Read-only final identity, source, configuration and history verification."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import psutil

task = Path(__file__).resolve().parent
root = Path('C:/SpugHandoff/release')
source = root / 'source'
sys.path.insert(0, str(source / 'ops/spug/release-center'))
from state_store import read_state

installed = json.loads((task / 'installation-result.json').read_text('utf-8'))
for name, digest in installed['candidateSha256'].items():
    assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest
config = json.loads((root / 'executor.private.json').read_text('utf-8-sig'))
original_config = json.loads((root / 'private/release-performance-20261207/executor.private.json').read_text('utf-8-sig'))
for target in ('test', 'backup', 'rehearsal'):
    assert config['targets'][target]['recoveryCheckpointBudgetBytes'] == 32 * 1024 ** 3
    config['targets'][target].pop('recoveryCheckpointBudgetBytes')
assert config == original_config, 'Configuration changed beyond the declared reservations'
state = read_state(root / 'state/state.sqlite3')
digest = hashlib.sha256(json.dumps(state, ensure_ascii=False, sort_keys=True,
                                  separators=(',', ':')).encode('utf-8')).hexdigest()
assert digest == installed['historySha256']
assert not any(j.get('status') in ('running', 'queued') for j in state['jobs'])
process = psutil.Process(installed['newPid'])
assert process.create_time() == installed['newCreated']
assert Path(process.cwd()) == source / 'ops/spug/release-center'
assert any(c.status == psutil.CONN_LISTEN and c.laddr.port == config['port']
           for c in process.net_connections(kind='tcp'))
request = urllib.request.Request('http://127.0.0.1:' + str(config['port']) + '/identity',
                                headers={'X-Release-Key': config['bridgeKey']})
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as response:
    assert json.load(response)['application']['id'] == 'intruoyi'
result = dict(status='passed', pid=process.pid, stableSource=True, identityHttp=200,
              sourcePinsPreserved=True, onlyDeclaredConfigChanges=True,
              historySha256=digest, jobs=len(state['jobs']), packages=len(state['packages']), activeJobs=0)
(task / 'final-verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result))
