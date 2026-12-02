"""Remove the clean, detached install checkout through the existing gate."""
import json
from pathlib import Path
import sys

task = Path(__file__).resolve().parent
repo = task.parents[2]
sys.path.insert(0, str(repo / 'ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree

checkpoint = task / 'install-worktree-cleanup-checkpoint.json'
def save(value):
    checkpoint.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

result = cleanup_build_worktree(str(repo),
    'C:/SpugHandoff/release/maint-probe-log-install-20261202', 'C:/SpugHandoff/release',
    '5f1708cd37f81d11a13ce3353ac6a4f8b3951233', before_remove=save)
(task / 'install-worktree-cleanup-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result))
