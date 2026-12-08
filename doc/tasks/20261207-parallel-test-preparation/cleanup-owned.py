"""Invoke official cleanup without the parent shell containing its target path."""
from pathlib import Path
import runpy
import sys

repo=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(repo/'ops/spug/release-center'))
sys.argv=['integration_worktree_cleanup.py','--repo',str(repo),
    '--worktree','C:/SpugHandoff/release/dev-parallel-test-1207',
    '--root','C:/SpugHandoff/release','--commit','a87cf792031391fac674c7fc6c7e816d3c497877',
    '--branch','codex/parallel-test-preparation','--merged-into','int_main',
    '--proof',str(Path(__file__).with_name('worktree-cleanup.json'))]
runpy.run_path(str(repo/'ops/spug/release-center/integration_worktree_cleanup.py'),run_name='__main__')
