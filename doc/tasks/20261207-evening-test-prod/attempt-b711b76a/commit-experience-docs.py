"""Commit only the verified browser dependency gate documentation."""
import hashlib
import json
from pathlib import Path
import subprocess

task = Path(__file__).resolve().parent
repo = task.parents[3]
names = ['docs/experience-index.md', 'docs/release-agent-checklist.md',
         'docs/release-build-preflight-lessons.md']

def git(*args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, check=True).stdout

assert not git('diff', '--cached', '--name-only'), 'Unrelated staged changes'
expected_added = {names[0]: 2, names[1]: 4, names[2]: 11}
rows = {}
for line in git('diff', '--numstat', '--', *names).decode('utf-8').splitlines():
    added, removed, name = line.split('\t')
    assert removed == '0' and int(added) == expected_added[name]
    rows[name] = {'added': int(added), 'removed': int(removed)}
assert set(rows) == set(names)
for name in names:
    raw = (repo / name).read_bytes()
    text = raw.decode('utf-8')
    assert '\ufffd' not in text
    rows[name]['sha256'] = hashlib.sha256(raw).hexdigest()
gate = (repo / names[2]).read_text(encoding='utf-8').split('## Playwright固定浏览器安装与分域代理门禁', 1)[1].split('\n## ', 1)[0]
assert all(word in gate for word in ('Trigger', 'Preflight check', 'Blocker', 'Verification', 'Forbidden action', 'Evidence'))
assert (task.parent / 'attempt-37193baa/browser-install-routed-result.json').is_file()
assert (task.parent / 'attempt-37193baa/browser-tests-result.json').is_file()
git('diff', '--check', '--', *names)
git('add', '--', *names)
assert set(git('diff', '--cached', '--name-only').decode().splitlines()) == set(names)
git('diff', '--cached', '--check')
result = git('commit', '-m', '文档: 固化浏览器依赖安装前检门禁').decode('utf-8')
commit = git('rev-parse', 'HEAD').decode().strip()
report = {'status': 'PASS', 'commit': commit, 'files': rows,
          'scope': 'Browser dependency experience gates only; deployment remains in progress.'}
(task / 'experience-docs-commit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(result)
print(json.dumps({'status': 'PASS', 'commit': commit}))
