"""Read-only capacity calculation for an already sealed original package."""
import hashlib
import json
from pathlib import Path
import sys
import time

task = Path(__file__).resolve().parent
sys.path.insert(0, str(task.parents[2] / 'ops/spug/release-center'))
from state_store import read_state
from release_capacity import package_capacity

history = read_state(Path('C:/SpugHandoff/release/performance-evidence-20261207/history-original.sqlite3'))
tag = history['environments']['test']['releaseTag']
package, = [p for p in history['packages'] if p['releaseTag'] == tag]
root = Path(package['directory'])
manifest_bytes = (root / 'manifest.json').read_bytes()
assert hashlib.sha256(manifest_bytes).hexdigest() == package['manifestSha256']
started = time.perf_counter()
with (root / 'release.tar').open('rb') as stream:
    assert hashlib.file_digest(stream, 'sha256').hexdigest() == package['packageSha256']
verified = time.perf_counter()
facts = package_capacity(root, json.loads(manifest_bytes),
                         dict(sha256=package['packageSha256'], manifestSha256=package['manifestSha256']))
report = dict(releaseTag=tag, originalDigestsVerified=True, capacity=facts,
              hashSeconds=verified-started, capacitySeconds=time.perf_counter()-verified)
(task / 'real-package-capacity.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report))
