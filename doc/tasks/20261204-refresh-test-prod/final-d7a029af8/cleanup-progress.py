import json,psutil
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent
names=['app-refresh-1204','app-refresh-1205','mt-refresh-1204','mt-refresh-1205']
result=[]
for name in names:
 path=task/(name+'-cleanup.json')
 value=json.loads(path.read_text('utf8')) if path.exists() else {}
 result.append(dict(name=name,pathExists=(root/name).exists(),proofStatus=value.get('status')))
processes=[]
for p in psutil.process_iter(['pid','name','cmdline']):
 args=p.info['cmdline'] or []
 if any(a.replace('\\','/').endswith('/closeout-worktrees.py') for a in args) or (p.info['name'].lower()=='git.exe' and 'remove' in args and any(any(n in a for n in names) for a in args)):
  try:processes.append(dict(pid=p.pid,name=p.name(),cpuSeconds=sum(p.cpu_times()[:2]),io=p.io_counters()._asdict()))
  except psutil.NoSuchProcess:pass
print(json.dumps(dict(worktrees=result,processes=processes)))
