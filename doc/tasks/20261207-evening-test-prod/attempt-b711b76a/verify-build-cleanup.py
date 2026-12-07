"""Independently verify the original build cleanup and preserve its final proof."""
import json
from pathlib import Path
import subprocess
import sys

task = Path(__file__).resolve().parent
root = Path('C:/SpugHandoff/release')
sys.path.insert(0, str(root / 'source/ops/spug/release-center'))
from state_store import read_state
pin = json.loads((task / 'package-pin.json').read_text(encoding='utf-8'))
state = read_state(root / 'state/state.sqlite3')
job = next(j for j in state['jobs'] if j['id'] == pin['buildJob'])
proof = job['buildWorktreeCleanup']
assert proof['status'] == 'passed' and proof['sourceVerified']
directory = root / 'build' / pin['releaseTag']
assert Path(proof['path']).resolve() == directory.resolve()
assert not directory.exists() and not proof['registeredAfter'] and not proof['physicalPathExists']
config = json.loads((root / 'executor.private.json').read_text(encoding='utf-8-sig'))
result = subprocess.run(['git', '-C', config['repo'], 'worktree', 'list', '--porcelain'], capture_output=True, check=True)
paths = [Path(line[9:]).resolve() for line in result.stdout.decode('utf-8').splitlines() if line.startswith('worktree ')]
assert directory.resolve() not in paths
(task / 'build-cleanup-final.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
print(json.dumps({'status': 'PASS', 'registeredAfter': False, 'physicalPathExists': False,
                  'releaseTag': pin['releaseTag'], 'trackedFiles': proof['verifiedTrackedFiles']}))
