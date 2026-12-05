"""Read-only follow-up after the original Vite cold-start readiness timeout."""
import hashlib, json, time, urllib.request
from pathlib import Path
import psutil

task = Path(__file__).parent
private = Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/final-d7a029af8')
proof = json.loads((task/'frontend-restoration-proof.json').read_text('utf8'))
capture = json.loads((private/'frontend-original-process.private.json').read_text('utf8'))
root = psutil.Process(proof['restoredRootPid'])
assert root.cmdline() == capture['args'] and root.cwd() == capture['cwd']
assert root.create_time() > proof['stoppedAt']
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha for p, sha in proof['scriptHashes'].items())
descendants = root.children(recursive=True)
vite = [p for p in descendants if '8081' in p.cmdline() and any('vite.js' in a for a in p.cmdline())]
assert len(vite) == 1
assert Path(vite[0].cwd()) == Path(capture['cwd'])/'IntRuoyiFronted'
listeners = psutil.net_connections('tcp')
assert {c.pid for c in listeners if c.status == 'LISTEN' and c.laddr.port == 8081} == {vite[0].pid}
backend = {c.pid for c in listeners if c.status == 'LISTEN' and c.laddr.port == 48081}
assert backend and all(psutil.Process(pid).create_time() < proof['stoppedAt'] for pid in backend)
assert psutil.Process(68024).create_time() == 1796215283.485823
for pid in proof['originalProcesses']:
    assert not psutil.pid_exists(int(pid)) or psutil.Process(int(pid)).create_time() != proof['originalProcesses'][pid]
responses = []
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for route in ('/', '/@vite/client'):
    start = time.monotonic()
    with opener.open('http://127.0.0.1:8081'+route, timeout=60) as response:
        body = response.read()
        assert response.status == 200 and body
        if route == '/':
            assert b'/@vite/client' in body
        responses.append(dict(route=route, status=response.status, bytes=len(body), elapsedSeconds=round(time.monotonic()-start, 2)))
assert proof['cleanupStatus'] == 'PASS'
proof.update(status='PASS', restorationStatus='PASS', frontendHttpStatus=200, restoredAt=time.time(), restoredVitePid=vite[0].pid, restoredRootCreateTime=root.create_time(), backendUnchanged=True, executorUnchanged=True, responses=responses, initialReadiness='FAIL: 120-second startup readiness timeout; original process retained. Vite reported cold start 97280ms; subsequent root request returned HTTP200 after49.36s. Follow-up checks passed without restart or configuration change.')
(task/'frontend-restoration-proof.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
print(json.dumps(dict(status=proof['status'], rootPid=root.pid, vitePid=vite[0].pid, responses=responses)))
