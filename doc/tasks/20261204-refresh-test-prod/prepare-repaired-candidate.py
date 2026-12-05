"""Prepare a separate evidence directory for an already committed repair."""
import json
import subprocess
import sys
from pathlib import Path

task = Path(__file__).parent
commit = sys.argv[1]
assert len(commit) == 40 and all(c in '0123456789abcdef' for c in commit)
root = Path('C:/SpugHandoff/release')
app = root/'app-refresh-1204'
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD'],text=True).strip() == commit
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
name = 'repaired-'+commit[:12]
dest = task/name
dest.mkdir(exist_ok=False)
private = root/'private/refresh-test-prod-20261204'/name
private.mkdir(exist_ok=False)
for filename in ['preflight-candidate.py','check-test-target.py','submit-build.py','progress.py','verify-frontend.py']:
    source = (task/filename).read_text(encoding='utf-8')
    source = source.replace('aa59d211c5ae27f55cf4623a14f0510a24b35afe',commit)
    source = source.replace("private/refresh-test-prod-20261204'", "private/refresh-test-prod-20261204/"+name+"'")
    source = source.replace("str(out/'playwright-browsers')", "str(out.parent/'playwright-browsers')")
    (dest/filename).write_text(source,encoding='utf-8')
files = set(json.loads((task/'frontend-validation-files.json').read_text(encoding='utf-8')))
changed = subprocess.check_output(['git','-C',str(app),'diff','--name-only','aa59d211c5ae27f55cf4623a14f0510a24b35afe',commit],text=True).splitlines()
for path in changed:
    if path.startswith('IntRuoyiFronted/') and ('/tests/' in path or path.endswith('.test.mjs')):
        files.add(path.removeprefix('IntRuoyiFronted/'))
assert all((app/'IntRuoyiFronted'/p).is_file() for p in files), 'Removed test requires explicit scope review'
(dest/'frontend-validation-files.json').write_text(json.dumps(sorted(files),indent=2),encoding='utf-8')
print(json.dumps({'commit':commit,'task':str(dest),'private':str(private),'files':len(files)}))
