"""Install committed pipeline changes into the verified idle local executor.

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
import tempfile
import urllib.request

import psutil

ROOT = Path('C:/SpugHandoff/release')
SOURCE = ROOT / 'source'
CONFIG = ROOT / 'executor.private.json'
STATE = ROOT / 'state'
PREFIX = 'ops/spug/release-center/'
BASE = '2db8d911961834daf930e15caf1178b378516d58'
FILES = [PREFIX + name for name in ('intruoyi_executor.py', 'intruoyi_runtime.py',
    'intruoyi_runtime_agent.py', 'intruoyi_remote.py', 'registered_operational_events.py')]
NEW_FILES = {PREFIX+'registered_operational_events.py'}
NODE = 'C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
UI_FILE = PREFIX+'ui/app.js'
UI_BASE_SHA = 'a43869e0347f3826c49f5140a58c604f1407cca8fabb30a8d1ec279bb51f6b5c'
UI_TEST_SHA = '6221a971e9555516edcf7a1a0e0a76d5371d7e71e1e1fbd804146a6e20eb71e5'
UI_COMMIT = '6010429f718dd8f3757e4e4de1b74f1cbd4a07ac'


def compose_ui(repo, commit, original, original_test, *, expected_sha=UI_BASE_SHA):
    """Apply only the committed UI delta to the audited installed UI origin."""
    assert commit == UI_COMMIT, 'Unreviewed UI target commit'
    assert sha(original) == expected_sha, 'Audited installed UI origin drifted'
    assert sha(original_test) == UI_TEST_SHA, 'Audited installed UI test drifted'
    def git(*args):
        return subprocess.run(['git', '-C', str(repo), *args], check=True,
                              capture_output=True, timeout=30).stdout
    delta = git('diff', '--binary', '--no-ext-diff', BASE, commit, '--', UI_FILE)
    test_delta = git('diff', '--no-ext-diff', '--unified=0', BASE, commit, '--', PREFIX+'test_ui_remote.cjs')
    added = [line[1:] for line in test_delta.splitlines(keepends=True)
             if line.startswith(b'+') and not line.startswith(b'+++')]
    removed = [line for line in test_delta.splitlines() if line.startswith(b'-') and not line.startswith(b'---')]
    assert len(added) == 6 and not removed and all(line.startswith(b'assert.match(') for line in added), 'Unexpected task UI assertion delta'
    committed_test = git('show', commit+':'+PREFIX+'test_ui_remote.cjs')
    assert all(line in committed_test for line in added)
    anchor = b'const h=harness();h.set(remote);\n'
    assert original_test.count(anchor) == 1 and all(line not in original_test for line in added)
    combined_test = original_test.replace(anchor, anchor+b''.join(added), 1)
    with tempfile.TemporaryDirectory(prefix='pipeline-ui-compose-') as folder:
        root = Path(folder)
        ui = root/UI_FILE
        ui.parent.mkdir(parents=True)
        ui.write_bytes(original)
        def apply(*flags):
            subprocess.run(['git', '-c', 'core.autocrlf=false', '-C', str(root), 'apply', *flags, '-'], input=delta,
                           check=True, capture_output=True, timeout=30)
        apply('--check'); apply()
        candidate = ui.read_bytes()
        assert candidate != original
        apply('--reverse', '--check'); apply('--reverse')
        assert ui.read_bytes() == original, 'UI delta reverse did not restore exact origin'
        apply()
        assert ui.read_bytes() == candidate, 'UI delta replay differs'
        subprocess.run([NODE, '--check', str(ui)], check=True, capture_output=True, timeout=30)
        fixture = root/PREFIX/'test_ui_remote.cjs'
        outcomes = []
        for name, raw in (('stable-original-suite', original_test), ('stable-suite-plus-six-committed-assertions', combined_test)):
            fixture.write_bytes(raw)
            run = subprocess.run([NODE, str(fixture)], capture_output=True, timeout=60)
            assert run.returncode == 0, name+' failed: '+run.stderr.decode('utf8', errors='replace')
            outcomes.append(dict(name=name, returncode=run.returncode, fixtureSha256=sha(raw), stdoutSha256=sha(run.stdout)))
    return candidate, dict(mode='committed-delta-on-pinned-installed-origin', commit=commit,
        baseCommit=BASE, baseSha256=sha(original), candidateSha256=sha(candidate), patchSha256=sha(delta),
        originalTestSha256=sha(original_test), addedAssertions=6, reverseExact=True, tests=outcomes)



def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def idle(state):
    assert not any(j.get('status') in ('running', 'queued') for j in state['jobs']), 'Active release task'
    assert not any(j.get('buildWorktreeCleanup', {}).get('status') == 'pending' for j in state['jobs']), 'Pending owned cleanup must finish before installation'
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
    worktree = ROOT / 'mt-events-install-1208'
    task = Path(__file__).resolve().parent
    sys.path.insert(0, str(worktree / PREFIX))
    from state_store import read_state

    def git(*arguments):
        return subprocess.run(['git', '-C', str(worktree), *arguments], check=True,
                              capture_output=True, timeout=30).stdout

    assert git('rev-parse', 'HEAD').decode().strip() == args.commit
    candidate = {name: git('show', args.commit + ':' + name) for name in FILES}
    assert not git('diff', 'HEAD', '--', *FILES), 'Uncommitted implementation'
    assert args.commit == '219577b0d7d4d7b7801c551ed4922612d3263461'
    assert not git('status','--porcelain').strip()
    main_repo = task.parents[3]
    subprocess.run(['git','-C',str(main_repo),'merge-base','--is-ancestor',args.commit,'HEAD'],check=True,capture_output=True)
    for report in ('integration-result.json','main-regression.json','install-regression.json','live-readonly-install-result.json'):
        assert json.loads((task/report).read_text('utf-8'))['status']=='PASS'
    for name, raw in candidate.items():
        if name.endswith('.py'):
            compile(raw, name, 'exec')
        elif name.endswith('.js'):
            syntax = subprocess.run([NODE, '--check', '-'], input=raw, capture_output=True, timeout=30)
            assert syntax.returncode == 0, 'JavaScript syntax validation failed'
        else:
            raise ValueError('Unreviewed installation suffix: ' + name)
        installed = SOURCE / name
        if name in NEW_FILES:
            assert not installed.exists(), 'New module already exists; investigate prior installation'
        elif name != UI_FILE:
            assert installed.is_file(), 'Installed baseline missing: ' + name
            assert installed.read_bytes().replace(b'\r\n', b'\n') == git('show', BASE + ':' + name).replace(b'\r\n', b'\n'), 'Installed baseline differs: ' + name
    process = psutil.Process(66224)
    assert process.create_time() == 1796635286.079358, 'Original executor identity changed'
    argv, cwd, environment = process.cmdline(), process.cwd(), process.environ()
    assert Path(cwd) == SOURCE / PREFIX
    assert str(SOURCE / (PREFIX + 'intruoyi_executor.py')).casefold() in [a.casefold() for a in argv]
    assert all(child.name().lower() == 'conhost.exe' for child in process.children(recursive=True))
    config_raw = CONFIG.read_bytes()
    config = json.loads(config_raw.decode('utf-8-sig'))
    assert identity(config)['application']['id'] == 'intruoyi'
    contract=json.loads((ROOT/'private/final-test-prod-20261208/prod/operational-event-registration.private.json').read_text('utf-8'))
    assert 'registeredOperationalEvents' not in config['targets']['prod']
    from registered_operational_events import digest,require_release_window
    live=json.loads((task/'live-readonly-install-result.json').read_text('utf-8'))
    assert digest(contract)==live['contractSha256']
    config['targets']['prod']['registeredOperationalEvents']=contract
    config_candidate=(json.dumps(config,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    from intruoyi_runtime import Runtime
    proof=Runtime(config).observe('prod')['operationalEventProof']
    assert proof['contractSha256']==live['contractSha256'] and proof['fullSchemaSha256']==live['fullSchemaSha256']
    require_release_window(proof,max(3600,config.get('operationTimeout',3600))+600)
    original_bundle=Path('C:/Users/D01021/Documents/spug-handoff-work-20261030/package/integrity.json')
    original_bundle_pin=sha(original_bundle.read_bytes())
    original = read_state(STATE / 'state.sqlite3')
    idle(original)
    state_pin = fingerprint(original)
    pins = {p.relative_to(SOURCE).as_posix(): sha(p.read_bytes()) for p in SOURCE.rglob('*') if p.is_file()}
    plan = dict(status='preflight-passed', commit=args.commit, originalPid=process.pid,
                originalCreated=process.create_time(), activeJobs=0, jobs=len(original['jobs']),
                packages=len(original['packages']), historySha256=state_pin, targetFiles=FILES,
                candidateSha256={name: sha(raw) for name, raw in candidate.items()},
                contractSha256=live['contractSha256'], originalBundleManifestSha256=original_bundle_pin,
                configurationSha256=sha(config_raw), configurationChanged=True, stateMigration=False,
                backupFrequencyChanged=False, pinnedFiles=len(pins))
    (task / 'installation-plan.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
    if not args.apply:
        print(json.dumps(plan))
        return
    backup = ROOT / 'private/final-test-prod-20261208/prod/operational-events-install'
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
        staged = backup / 'staged' / (str(index) + Path(name).suffix)
        staged.write_bytes(raw)
        if target.exists():
            (backup / 'originals' / (str(index) + Path(name).suffix)).write_bytes(target.read_bytes())
        entries.append(dict(target=str(target), staged=str(staged), backup=str(backup / ('replaced-' + str(index))),
                            reference=str(target if target.exists() else SOURCE / (PREFIX + 'executor.py'))))
    staged_config=backup/'staged/config.json'
    staged_config.write_bytes(config_candidate)
    entries.append(dict(target=str(CONFIG),staged=str(staged_config),backup=str(backup/'replaced-config'),reference=str(CONFIG)))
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
    with (task/'execution-log.md').open('a',encoding='utf-8') as stream:
        stream.write('\nGREEN: experience-preflight -> PASS; committed dependency closure, both 184-test suites, real read-only event proof, idle state, exact original process/files/config, SQLite backup, atomic replacement and ACL probe verified. Install only five runtime files and the approved event registration.\n')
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
    assert CONFIG.read_bytes() == config_candidate, 'Candidate configuration differs'
    assert sha(original_bundle.read_bytes())==original_bundle_pin
    for name, pin in pins.items():
        if name not in candidate:
            assert sha((SOURCE / name).read_bytes()) == pin, 'Unrelated installed file changed'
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
            assert identity(config)['application']['id'] == 'intruoyi'
            break
        except (OSError, urllib.error.URLError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(.5)
    assert fingerprint(read_state(STATE / 'state.sqlite3')) == state_pin
    running = psutil.Process(child.pid)
    assert Path(running.cwd()) == SOURCE / PREFIX
    assert any(c.status == psutil.CONN_LISTEN and c.laddr.port == config['port']
               for c in running.net_connections(kind='tcp')), 'Identity listener is not owned by the new executor'
    result = dict(plan, status='installed', newPid=child.pid, newCreated=created,
                  historyPreserved=True, configurationPreservedExceptApprovedContract=CONFIG.read_bytes()==config_candidate, stableSource=str(SOURCE), schemaVersion=2,
                  unrelatedSourcePinsPreserved=True, identityHttp=200)
    (task / 'installation-result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
