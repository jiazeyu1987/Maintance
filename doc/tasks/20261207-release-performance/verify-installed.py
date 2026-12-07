"""Run focused fixtures against installed modules, with isolated test data only."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest

task = Path(__file__).resolve().parent
source = Path('C:/SpugHandoff/release/source/ops/spug/release-center')
tests = task.parents[2] / 'ops/spug/release-center'
sys.path.insert(0, str(source))
# The tests' child Python processes must inspect the same installed modules.
os.environ['PYTHONPATH'] = str(source)
# Test inheritance must use the committed fixtures paired with this change,
# rather than an older test file retained in the installation directory.
base_spec = importlib.util.spec_from_file_location('test_build_worktree_cleanup', tests / 'test_build_worktree_cleanup.py')
base_module = importlib.util.module_from_spec(base_spec)
sys.modules[base_spec.name] = base_module
base_spec.loader.exec_module(base_module)
suite = unittest.TestSuite()
for name in ('test_state_store_incremental', 'test_release_capacity', 'test_cleanup_resume'):
    spec = importlib.util.spec_from_file_location('installed_' + name, tests / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
for name in ('state_store', 'release_capacity', 'build_worktree_cleanup', 'cleanup_worker',
             'executor', 'intruoyi_runtime', 'intruoyi_runtime_agent'):
    installed = __import__(name)
    assert Path(installed.__file__).resolve().parent == source.resolve(), name + ' source mismatch'
result = unittest.TextTestRunner(verbosity=1).run(suite)
report = dict(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
              skipped=len(result.skipped), installedSourceVerified=True)
(task / 'installed-regression.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
