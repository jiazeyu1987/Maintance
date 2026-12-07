"""Close only this integrated checkout, with a durable external receipt."""
import json
from pathlib import Path
import sys

source = Path('C:/SpugHandoff/release/source/ops/spug/release-center')
sys.path.insert(0, str(source))
from build_worktree_cleanup import CleanupPending, cleanup_build_worktree
from cleanup_worker import atomic_json

root = Path('C:/SpugHandoff/release')
target = root / 'performance-20261207'
repo = Path(__file__).resolve().parents[3]
proof_path = root / 'private/release-performance-20261207/worktree-cleanup.json'
prior = json.loads(proof_path.read_text('utf-8')) if proof_path.exists() else None


def save(value):
    atomic_json(proof_path, value)


try:
    result = cleanup_build_worktree(repo, target, root, 'ae1ce33e001011a63db7080fdcded3083f831175',
                                    integration_branch='codex/release-performance-20261207',
                                    merged_into='int_main', prior_proof=prior,
                                    before_remove=save, wait_seconds=15)
except CleanupPending:
    print(json.dumps({'status': 'pending', 'operationPreserved': True}))
    raise SystemExit(3)
result.update(branch='codex/release-performance-20261207', mergedInto='int_main')
save(result)
(Path(__file__).parent / 'worktree-cleanup.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result))
