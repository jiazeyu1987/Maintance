"""Read authorized runtime status without exposing protected configuration."""
import json, sys
from pathlib import Path
root = Path('C:/SpugHandoff/release')
sys.path.insert(0, str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
env = sys.argv[1]
assert env in ('test', 'prod')
runtime = Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
assert runtime.profile(env)['host'] == {'test':'172.30.30.58','prod':'172.30.30.57'}[env]
result = runtime.observe(env)
summary = {key: result.get(key) for key in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending','backupSourceBindingPending')}
print(json.dumps(summary))
