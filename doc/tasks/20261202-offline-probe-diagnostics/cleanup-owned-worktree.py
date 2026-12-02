"""Invoke the existing cleanup gate outside the checkout being removed."""
from pathlib import Path
import runpy
import sys

task = Path(__file__).resolve().parent
repo = task.parents[2]
entry = repo / 'ops/spug/release-center/integration_worktree_cleanup.py'
sys.path.insert(0, str(entry.parent))
sys.argv = [str(entry), '--repo', str(repo),
    '--worktree', 'C:/SpugHandoff/release/maint-probe-diagnostics-20261202',
    '--root', 'C:/SpugHandoff/release',
    '--commit', '5f1708cd37f81d11a13ce3353ac6a4f8b3951233',
    '--branch', 'codex/offline-probe-diagnostics-20261202', '--merged-into', 'int_main',
    '--proof', str(task / 'worktree-cleanup.json')]
runpy.run_path(str(entry), run_name='__main__')
