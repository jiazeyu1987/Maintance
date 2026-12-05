"""Prepare pinned validation helpers; never modify candidate sources."""
from pathlib import Path
import json
import subprocess

task = Path(__file__).parent
prior = task.parent / '20261204-latest-test-prod'
root = Path('C:/SpugHandoff/release/app-refresh-1204')
commit = 'aa59d211c5ae27f55cf4623a14f0510a24b35afe'
old = 'e72db17db409b32230987c178be703f882dff845'
out = Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204')
out.mkdir(exist_ok=True)
source = (prior / 'repaired-e72db17d/check-test-target.py').read_text(encoding='utf-8')
source = source.replace('app-latest-1204', 'app-refresh-1204').replace('mt-latest-1204', 'mt-refresh-1204')
(task / 'check-test-target.py').write_text(source, encoding='utf-8')
manifest = json.loads((root/'docs/tasks/20261204-frontend-release-validation/validation-manifest.json').read_text(encoding='utf-8'))
files = set(manifest['final']['files'])
changed = subprocess.check_output(['git', '-C', str(root), 'diff', '--name-only', old, commit], text=True, encoding='utf-8').splitlines()
for path in changed:
    if path.startswith('IntRuoyiFronted/') and ('/tests/unit/' in path or path.endswith('.test.mjs') or '-static.spec.' in path):
        files.add(path.removeprefix('IntRuoyiFronted/'))
assert all((root/'IntRuoyiFronted'/name).is_file() for name in files)
(task/'frontend-validation-files.json').write_text(json.dumps(sorted(files), indent=2), encoding='utf-8')
source = (prior/'verify-repaired-frontend.py').read_text(encoding='utf-8')
source = source.replace('app-latest-1204', 'app-refresh-1204').replace(old, commit).replace('private/latest-test-prod-20261204/repaired-e72db17d', 'private/refresh-test-prod-20261204')
source = source.replace("*manifest['final']['files']", "*json.loads(Path(__file__).with_name('frontend-validation-files.json').read_text(encoding='utf-8'))")
source = source.replace("'# tests 452' in summary", "'# fail 0' in summary")
(task/'verify-frontend.py').write_text(source, encoding='utf-8')
print(json.dumps({'commit': commit, 'frontendTestFiles': len(files)}))
