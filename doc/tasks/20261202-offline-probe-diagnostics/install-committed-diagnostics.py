"""Install the verified two-file change into the idle local executor only."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import urllib.request

import psutil

root = Path('C:/SpugHandoff/release')
source = root / 'source'
worktree = root / 'maint-probe-log-install-20261202'
commit = '5f1708cd37f81d11a13ce3353ac6a4f8b3951233'
base = 'f8504ac4430ed9226b46205e07ffcd637914f07c'
prefix = 'ops/spug/release-center/'
changed = prefix + 'build_artifact_guard.py'
added = prefix + 'offline_probe_diagnostics.py'
backup = root / 'private/offline-probe-diagnostics-20261202/install-pwsh'
config_path = root / 'executor.private.json'
task = Path(__file__).resolve().parent


def sha(value):
    return hashlib.sha256(value).hexdigest()


def git(*args):
    return subprocess.run(['git', '-C', str(worktree), *args], check=True,
                          capture_output=True, timeout=30).stdout


def payload():
    with sqlite3.connect((root / 'state/state.sqlite3').as_uri() + '?mode=ro', uri=True) as db:
        return db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0]


def idle(value):
    jobs = json.loads(value)['jobs']
    assert not any(j['status'] in ('running', 'queued') for j in jobs), 'Active task; install refused'
    assert not any(j['status'] == 'interrupted' and (
        j['action'] in ('clean-artifacts', 'check-prerequisites', 'scan-artifacts') or
        (j.get('restoreVerification') and (j['action'] == 'verify-restore-drill' or
                                         j.get('remotePhase') == 'completed'))) for j in jobs), \
        'Restart would rewrite an interrupted record'


def identity(config):
    assert config.get('listenHost', '127.0.0.1') in ('127.0.0.1', '0.0.0.0')
    request = urllib.request.Request('http://127.0.0.1:' + str(config['port']) + '/identity',
                                      headers={'X-Release-Key': config['bridgeKey']})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=2) as response:
        return json.loads(response.read(16384))


assert git('rev-parse', 'HEAD').decode().strip() == commit
assert not git('status', '--porcelain')
candidate = {name: git('show', commit + ':' + name) for name in (changed, added)}
for name, content in candidate.items():
    compile(content, name, 'exec')
assert (source / changed).read_bytes().replace(b'\r\n', b'\n') == git('show', base + ':' + changed)
assert not (source / added).exists()
process = psutil.Process(29516)
assert process.create_time() == 1796210470.7957172
argv, cwd, environment = process.cmdline(), process.cwd(), process.environ()
assert Path(cwd) == source / prefix
assert str(source / (prefix + 'intruoyi_executor.py')).lower() in [a.lower() for a in argv]
assert all(child.name().lower() == 'conhost.exe' for child in process.children(recursive=True))
before = payload()
idle(before)
config_bytes = config_path.read_bytes()
config = json.loads(config_bytes.decode('utf-8-sig'))
before_identity = identity(config)
assert before_identity['application']['id'] == 'intruoyi'
pins = {p.relative_to(source).as_posix(): sha(p.read_bytes()) for p in source.rglob('*') if p.is_file()}
plan = dict(status='preflight-passed', commit=commit, originalPid=process.pid,
    originalCreated=process.create_time(), activeJobs=0, targetFiles=[changed, added],
    candidateSha256={k: sha(v) for k, v in candidate.items()}, pinnedFiles=len(pins))
if '--apply' not in sys.argv:
    (task / 'installation-plan-pwsh.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(plan))
    raise SystemExit(0)

assert not backup.exists(), 'Installation directory exists; inspect previous outcome'
backup.mkdir()
# This directory inherits the verified private ACL: current user, SYSTEM and Administrators only.
(backup / 'payload-before.json').write_text(before, encoding='utf-8')
(backup / 'original.py').write_bytes((source / changed).read_bytes())
(backup / 'executor.private.json').write_bytes(config_bytes)
(backup / 'process.private.json').write_text(json.dumps(dict(argv=argv, cwd=cwd, env=environment)), encoding='utf-8')
(backup / 'source-pins.json').write_text(json.dumps(pins), encoding='utf-8')
with sqlite3.connect((root / 'state/state.sqlite3').as_uri() + '?mode=ro', uri=True) as db:
    with sqlite3.connect(backup / 'state.sqlite3') as saved:
        db.backup(saved)
staged = {}
for name, content in candidate.items():
    path = (source / name).with_suffix('.py.5f1708c.new')
    assert not path.exists()
    path.write_bytes(content)
    staged[name] = path
# Preserve the existing guard's ACL; use the same ACL for the new source module.
replacement = backup / 'replace.ps1'
replacement.write_text("$ErrorActionPreference='Stop'\n" +
    "$old='" + str(source / changed) + "'\n" +
    "$new='" + str(source / added) + "'\n" +
    "$acl=Get-Acl -LiteralPath $old\n" +
    "Set-Acl -LiteralPath '" + str(staged[added]) + "' -AclObject $acl\n" +
    "[IO.File]::Move('" + str(staged[added]) + "',$new)\n" +
    "[IO.File]::Replace('" + str(staged[changed]) + "',$old,'" + str(backup / 'replaced-original.py') + "')\n" +
    "if ((Get-Acl -LiteralPath $old).Sddl -ne $acl.Sddl) {throw 'Guard ACL changed'}\n" +
    "if ((Get-Acl -LiteralPath $new).Sddl -ne $acl.Sddl) {throw 'Module ACL differs'}\n", encoding='utf-8')
assert payload() == before, 'History changed during preparation'
assert config_path.read_bytes() == config_bytes
assert process.create_time() == plan['originalCreated']
for name, pin in pins.items():
    assert sha((source / name).read_bytes()) == pin, 'Installed source changed before activation'
# Stop admission for the final idle check. Resume unchanged if the check rejects.
process.suspend()
try:
    assert payload() == before, 'History changed before stop'
    idle(before)
    assert all(child.name().lower() == 'conhost.exe' for child in process.children(recursive=True))
except BaseException:
    process.resume()
    raise
process.terminate()
process.wait(timeout=15)
try:
    replaced = subprocess.run(['pwsh.exe', '-NoProfile', '-File', str(replacement)],
                              capture_output=True, timeout=30)
    (backup / 'replace.stdout.private.log').write_bytes(replaced.stdout)
    (backup / 'replace.stderr.private.log').write_bytes(replaced.stderr)
    replaced.check_returncode()
    for name, content in candidate.items():
        assert (source / name).read_bytes() == content
    assert (backup / 'replaced-original.py').read_bytes() == (backup / 'original.py').read_bytes()
finally:
    # Always restore the stable console path, even if a replacement verification fails.
    with (backup / 'stdout.private.log').open('wb') as out, (backup / 'stderr.private.log').open('wb') as err:
        child = subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
            stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
    (backup / 'launched.json').write_text(json.dumps(dict(pid=child.pid,
        created=psutil.Process(child.pid).create_time())), encoding='utf-8')
for attempt in range(20):
    assert child.poll() is None, 'Replacement executor exited; inspect private startup log'
    try:
        after_identity = identity(config)
        break
    except (OSError, ValueError):
        time.sleep(.25)
else:
    raise RuntimeError('Replacement executor identity did not become available')
assert after_identity == before_identity
assert payload() == before, 'History changed; compare private original before claiming preservation'
assert config_path.read_bytes() == config_bytes
for name, pin in pins.items():
    if name != changed:
        assert sha((source / name).read_bytes()) == pin, 'Unrelated installed file changed'
assert {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()} == set(pins) | {added}
result = dict(plan, status='passed', pid=child.pid, created=psutil.Process(child.pid).create_time(),
    identityVerified=True, privateConfigByteIdentical=True, historyPayloadByteIdentical=True,
    unchangedFiles=len(pins)-1, stableEntry=str(source / (prefix + 'intruoyi_executor.py')))
(task / 'installation-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result))
