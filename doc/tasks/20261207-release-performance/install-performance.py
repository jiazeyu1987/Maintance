"""Install committed performance changes into the verified idle local executor.

Private originals and process environment stay outside Git. No remote commands.
On partial installation failure preserve evidence and stop for inspection.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import urllib.request

import psutil

ROOT = Path('C:/SpugHandoff/release')
SOURCE = ROOT / 'source'
CONFIG = ROOT / 'executor.private.json'
STATE = ROOT / 'state'
PREFIX = 'ops/spug/release-center/'
BASE = 'a704764474cf4ccbfa3f4c0388efe89fc77c86a5'
FILES = [PREFIX + name for name in (
    'state_store.py', 'executor.py', 'fenbeitong_executor.py', 'build_worktree_cleanup.py',
    'cleanup_worker.py', 'intruoyi_build.py', 'intruoyi_runtime.py', 'intruoyi_runtime_agent.py',
    'release_capacity.py', 'release_precheck.py', 'runtime_env_metadata.py', 'route_import_correction.py')]
FILES += ['ops/spug/portable/' + name for name in ('state_access.py', 'export_local.py', 'import_local.py')]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def idle(state):
    assert not any(j.get('status') in ('running', 'queued') for j in state['jobs']), 'Active release task'
    assert not any(j.get('status') == 'interrupted' and (
        j.get('action') in ('clean-artifacts', 'check-prerequisites', 'scan-artifacts') or
        (j.get('restoreVerification') and (j.get('action') == 'verify-restore-drill' or
                                          j.get('remotePhase') == 'completed'))) for j in state['jobs']), \
        'Startup would change interrupted history'


def identity(config):
    request = urllib.request.Request('http://127.0.0.1:' + str(config['port']) + '/identity',
                                    headers={'X-Release-Key': config['bridgeKey']})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as response:
        return json.loads(response.read(16384))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--commit', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    worktree = Path(__file__).resolve().parents[3]
    task = Path(__file__).resolve().parent
    sys.path.insert(0, str(worktree / PREFIX))
    from state_store import read_state

    def git(*arguments):
        return subprocess.run(['git', '-C', str(worktree), *arguments], check=True,
                              capture_output=True, timeout=30).stdout

    assert git('rev-parse', 'HEAD').decode().strip() == args.commit
    candidate = {name: git('show', args.commit + ':' + name) for name in FILES}
    assert not git('diff', '--', *FILES), 'Uncommitted implementation'
    for name, raw in candidate.items():
        compile(raw, name, 'exec')
        installed = SOURCE / name
        if installed.exists():
            assert installed.read_bytes().replace(b'\r\n', b'\n') == git('show', BASE + ':' + name), \
                'Installed baseline differs: ' + name
    process = psutil.Process(68024)
    assert process.create_time() == 1796215283.485823, 'Original executor identity changed'
    argv, cwd, environment = process.cmdline(), process.cwd(), process.environ()
    assert Path(cwd) == SOURCE / PREFIX
    assert str(SOURCE / (PREFIX + 'intruoyi_executor.py')).casefold() in [a.casefold() for a in argv]
    assert all(child.name().lower() == 'conhost.exe' for child in process.children(recursive=True))
    config_raw = CONFIG.read_bytes()
    config = json.loads(config_raw.decode('utf-8-sig'))
    assert identity(config)['application']['id'] == 'intruoyi'
    original = read_state(STATE / 'state.sqlite3')
    idle(original)
    state_pin = fingerprint(original)
    pins = {p.relative_to(SOURCE).as_posix(): sha(p.read_bytes()) for p in SOURCE.rglob('*') if p.is_file()}
    updated_config = json.loads(config_raw.decode('utf-8-sig'))
    for target in ('test', 'backup', 'rehearsal'):
        # Explicit conservative reservation; actual capture checks still apply.
        updated_config['targets'][target]['recoveryCheckpointBudgetBytes'] = 32 * 1024 ** 3
    plan = dict(status='preflight-passed', commit=args.commit, originalPid=process.pid,
                originalCreated=process.create_time(), activeJobs=0, jobs=len(original['jobs']),
                packages=len(original['packages']), historySha256=state_pin, targetFiles=FILES,
                candidateSha256={name: sha(raw) for name, raw in candidate.items()},
                recoveryBudgetBytes=32 * 1024 ** 3, recoveryBudgetTargets=['test', 'backup', 'rehearsal'],
                backupFrequencyChanged=False, pinnedFiles=len(pins))
    (task / 'installation-plan.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
    if not args.apply:
        print(json.dumps(plan))
        return
    backup = ROOT / 'private/release-performance-20261207'
    backup.mkdir(exist_ok=False)
    (backup / 'originals').mkdir()
    (backup / 'staged').mkdir()
    (backup / 'process.private.json').write_text(json.dumps(dict(argv=argv, cwd=cwd, env=environment)), encoding='utf-8')
    (backup / 'source-pins.json').write_text(json.dumps(pins), encoding='utf-8')
    (backup / 'executor.private.json').write_bytes(config_raw)
    with closing(sqlite3.connect((STATE / 'state.sqlite3').as_uri() + '?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(backup / 'state.sqlite3')) as destination:
            source.backup(destination)
    assert fingerprint(read_state(backup / 'state.sqlite3')) == state_pin
    entries = []
    for index, (name, raw) in enumerate(candidate.items()):
        target = SOURCE / name
        assert target.parent.is_dir(), 'Missing installation parent: ' + name
        staged = backup / 'staged' / (str(index) + '.py')
        staged.write_bytes(raw)
        if target.exists():
            (backup / 'originals' / (str(index) + '.py')).write_bytes(target.read_bytes())
        entries.append(dict(target=str(target), staged=str(staged), backup=str(backup / ('replaced-' + str(index))),
                            reference=str(target if target.exists() else SOURCE / (PREFIX + 'executor.py'))))
    staged_config = backup / 'staged/config.json'
    staged_config.write_text(json.dumps(updated_config, ensure_ascii=False, indent=2), encoding='utf-8')
    entries.append(dict(target=str(CONFIG), staged=str(staged_config), backup=str(backup / 'replaced-config'), reference=str(CONFIG)))
    (backup / 'entries.json').write_text(json.dumps(entries), encoding='utf-8')
    script = backup / 'replace.ps1'
    script.write_text("""param([string]$Root,[switch]$Apply)
$ErrorActionPreference='Stop'
$enc=[System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=$enc
$old=Join-Path $Root 'probe-old'
$new=Join-Path $Root 'probe-new'
$saved=Join-Path $Root 'probe-saved'
if (-not $Apply) {
    [IO.File]::WriteAllText($old,'old',$enc)
    [IO.File]::WriteAllText($new,'new',$enc)
    $sddl=[IO.File]::GetAccessControl($old).Sddl
    [IO.File]::Replace($new,$old,$saved)
    if ([IO.File]::ReadAllText($old) -ne 'new' -or [IO.File]::ReadAllText($saved) -ne 'old' -or [IO.File]::GetAccessControl($old).Sddl -ne $sddl) { throw 'Atomic replacement probe failed' }
    Write-Output 'Atomic replacement and ACL probe PASS'
    exit 0
}
$entries=ConvertFrom-Json ([IO.File]::ReadAllText((Join-Path $Root 'entries.json'),$enc))
foreach ($item in $entries) {
    $acl=[IO.File]::GetAccessControl($item.reference)
    [IO.File]::SetAccessControl($item.staged,$acl)
    if ([IO.File]::Exists($item.target)) { [IO.File]::Replace($item.staged,$item.target,$item.backup) }
    else { [IO.File]::Move($item.staged,$item.target) }
    if ([IO.File]::GetAccessControl($item.target).Sddl -ne $acl.Sddl) { throw 'Installed ACL differs' }
}
Write-Output 'Replacement and ACL verification PASS'
""", encoding='utf-8')
    command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Root', str(backup)]
    probe = subprocess.run(command, capture_output=True, timeout=30)
    (backup / 'probe.log').write_bytes(probe.stdout + probe.stderr)
    probe.check_returncode()
    assert CONFIG.read_bytes() == config_raw and fingerprint(read_state(STATE / 'state.sqlite3')) == state_pin
    for name, pin in pins.items():
        assert sha((SOURCE / name).read_bytes()) == pin, 'Installed source changed'
    assert process.create_time() == plan['originalCreated']
    process.suspend()
    try:
        assert fingerprint(read_state(STATE / 'state.sqlite3')) == state_pin
        assert all(child.name().lower() == 'conhost.exe' for child in process.children(recursive=True))
    except BaseException:
        process.resume()
        raise
    process.terminate()
    process.wait(timeout=15)
    replacement = subprocess.run(command + ['-Apply'], capture_output=True, timeout=60)
    (backup / 'replace.log').write_bytes(replacement.stdout + replacement.stderr)
    replacement.check_returncode()
    for name, raw in candidate.items():
        assert (SOURCE / name).read_bytes() == raw
    assert json.loads(CONFIG.read_text('utf-8')) == updated_config
    for name, pin in pins.items():
        if name not in candidate:
            assert sha((SOURCE / name).read_bytes()) == pin, 'Unrelated installed file changed'
    migrated = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(SOURCE / (PREFIX + 'state_store.py')),
                               '--root', str(STATE), '--migrate-sqlite'], capture_output=True, timeout=300)
    (backup / 'migration.log').write_bytes(migrated.stdout + migrated.stderr)
    migrated.check_returncode()
    assert fingerprint(read_state(STATE / 'state.sqlite3')) == state_pin
    with (backup / 'stdout.private.log').open('wb') as out, (backup / 'stderr.private.log').open('wb') as err:
        child = subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
    created = psutil.Process(child.pid).create_time()
    (backup / 'launched.json').write_text(json.dumps(dict(pid=child.pid, created=created)), encoding='utf-8')
    deadline = time.monotonic() + 60
    while True:
        assert child.poll() is None, 'New executor exited; inspect private stderr'
        try:
            assert identity(updated_config)['application']['id'] == 'intruoyi'
            break
        except (OSError, urllib.error.URLError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(.5)
    assert fingerprint(read_state(STATE / 'state.sqlite3')) == state_pin
    running = psutil.Process(child.pid)
    assert Path(running.cwd()) == SOURCE / PREFIX
    assert any(c.status == psutil.CONN_LISTEN and c.laddr.port == updated_config['port']
               for c in running.net_connections(kind='tcp')), 'Identity listener is not owned by the new executor'
    result = dict(plan, status='installed', newPid=child.pid, newCreated=created,
                  historyPreserved=True, stableSource=str(SOURCE), schemaVersion=2,
                  unrelatedSourcePinsPreserved=True, identityHttp=200)
    (task / 'installation-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
