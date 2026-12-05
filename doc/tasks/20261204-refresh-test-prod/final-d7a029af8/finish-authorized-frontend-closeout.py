"""Scoped, explicitly authorized frontend interruption with guaranteed restore attempt."""
import hashlib, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
import psutil

task = Path(__file__).parent
private = Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/final-d7a029af8')
app = Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
startup = app / '.runtime/local-refresh-20261204-latest/start-frontend.ps1'
root = psutil.Process(14776)
assert root.create_time() == 1796395748.1461115
assert Path(root.cwd()) == app
assert Path(root.cmdline()[-1]) == startup
expected = {14776, 50172, 72836, 62092, 48276, 72824, 68356}
chain = [root, *root.children(recursive=True)]
assert {p.pid for p in chain} == expected
identity = {p.pid: p.create_time() for p in chain}
def listeners(port):
    return {c.pid for c in psutil.net_connections('tcp') if c.status == 'LISTEN' and c.laddr.port == port}
assert listeners(8081) == {72824}
backend = {pid: psutil.Process(pid).create_time() for pid in listeners(48081)}
assert backend
executor = psutil.Process(68024)
assert executor.create_time() == 1796215283.485823
with urllib.request.urlopen('http://127.0.0.1:8081', timeout=15) as response:
    assert response.status == 200
capture = dict(exe=root.exe(), args=root.cmdline(), cwd=root.cwd(), env=root.environ())
(private / 'frontend-original-process.private.json').write_text(json.dumps(capture), encoding='utf8')
scripts = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (startup, app/'scripts/runtime/start-branch-frontend.ps1')}
proof = dict(status='in_progress', authorization='User explicitly permitted temporary stop and restore of local frontend 8081', originalProcesses=identity, originalStartup=str(startup), scriptHashes=scripts)
def save():
    (task/'frontend-restoration-proof.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
save()
log = task.parent/'execution-log.md'
with log.open('a', encoding='utf8') as f:
    f.write('\n\n## 用户授权本机前端短暂停止与恢复\n用户明确允许短暂停止并恢复本机8081前端。首次只读门禁发现额外的直属conhost子进程而拒绝继续，未停止任何进程；补充核实PID50172为原启动器控制台宿主。复核原启动脚本、7个进程PID及创建时间、8081监听归属、HTTP200、48081后端和稳定发布执行器；原命令与环境仅保存于受保护私密目录。\nGREEN: experience-preflight -> PASS；仅停止已核验前端进程链，使用正式清理器与既有归属回执清理app-refresh-1204；finally按原命令、cwd和环境隐藏启动，验证8081及未改动后端/执行器。\n')
cleanup_error = None
try:
    for p in chain:
        assert p.create_time() == identity[p.pid]
    root.terminate()
    for p in reversed(chain[1:]):
        try:
            p.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(chain, timeout=15)
    assert not alive and not listeners(8081)
    proof['stoppedAt'] = time.time(); save()
    print('Authorized frontend stopped; formal cleanup starting', flush=True)
    with (private/'authorized-final-cleanup.log').open('wb') as output:
        result = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(task/'closeout-worktrees.py'), 'app-refresh-1204'], stdout=output, stderr=subprocess.STDOUT)
    assert result.returncode == 0, 'Formal cleanup failed; see private cleanup log'
    proof['cleanupStatus'] = 'PASS'
except BaseException as exc:
    cleanup_error = exc
    proof['cleanupStatus'] = 'FAIL'
    proof['cleanupErrorType'] = type(exc).__name__
finally:
    assert not listeners(8081), 'Unexpected frontend listener; preserve and inspect before restart'
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha for p, sha in scripts.items())
    with (private/'frontend-restored.stdout.log').open('ab') as stdout, (private/'frontend-restored.stderr.log').open('ab') as stderr:
        restored = subprocess.Popen(capture['args'], executable=capture['exe'], cwd=capture['cwd'], env=capture['env'], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    proof['restoredRootPid'] = restored.pid; save()
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        assert restored.poll() is None, 'Original frontend startup exited'
        try:
            with urllib.request.urlopen('http://127.0.0.1:8081', timeout=4) as response:
                if response.status == 200:
                    break
        except OSError:
            pass
        time.sleep(2)
    else:
        raise RuntimeError('Restored frontend HTTP readiness timed out')
    descendants = psutil.Process(restored.pid).children(recursive=True)
    assert listeners(8081) and listeners(8081) <= {p.pid for p in descendants}
    vite = [p for p in descendants if '8081' in p.cmdline() and any('vite.js' in a for a in p.cmdline())]
    assert len(vite) == 1 and Path(vite[0].cwd()) == app/'IntRuoyiFronted'
    assert {pid: psutil.Process(pid).create_time() for pid in listeners(48081)} == backend
    assert psutil.Process(68024).create_time() == 1796215283.485823
    proof.update(restorationStatus='PASS', frontendHttpStatus=200, restoredAt=time.time(), restoredVitePid=vite[0].pid, backendUnchanged=True, executorUnchanged=True)
    proof['status'] = 'PASS' if cleanup_error is None else 'CLEANUP_FAILED_FRONTEND_RESTORED'
    save()
    print(json.dumps({k: proof[k] for k in ('status','restoredRootPid','restoredVitePid','frontendHttpStatus','backendUnchanged','executorUnchanged')}), flush=True)
if cleanup_error:
    raise cleanup_error
