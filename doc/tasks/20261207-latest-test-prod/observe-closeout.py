"""Observe only owned closeout process and durable receipts, without resubmission."""
import json,psutil
from pathlib import Path
from datetime import datetime,timezone
task=Path(__file__).resolve().parent
processes=[]
for p in psutil.process_iter(['pid','name','cmdline','create_time']):
    try:
        args=p.info['cmdline'] or []
        if p.info['name'].lower()=='python.exe' and any(a.replace('\\','/').endswith('20261207-latest-test-prod/closeout-worktrees.py') for a in args):
            processes.append(dict(pid=p.pid,created=p.create_time(),cpuSeconds=sum(p.cpu_times()[:2]),
                                  children=[dict(pid=c.pid,name=c.name()) for c in p.children(recursive=True)]))
    except (psutil.NoSuchProcess,psutil.AccessDenied):pass
proofs=[]
for name in ('app-latest-1207','mt-latest-1207'):
    path=task/(name+'-cleanup.json')
    if path.exists():
        proof=json.loads(path.read_text('utf8'));op=proof.get('removalOperation',{})
        row=dict(name=name,status=proof['status'],physicalPathExists=proof.get('physicalPathExists'),operationId=op.get('token'))
        receipt=Path(op['requestFile']).with_suffix('.result.json') if op.get('requestFile') else None
        if receipt and receipt.exists():
            result=json.loads(receipt.read_text('utf8'))
            row['workerResult']={k:result.get(k) for k in ('status','gitRemovalExitCode','error')}
        proofs.append(row)
print(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(),processes=processes,proofs=proofs)))
