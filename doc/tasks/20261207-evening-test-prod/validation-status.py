import json
from pathlib import Path
import psutil
import time

processes=[]
for process in psutil.process_iter(['pid','name','cmdline','create_time']):
    command=process.info.get('cmdline') or []
    if process.info['name'].lower().startswith('python') and any(str(a).endswith('validate.py') for a in command) and 'backend' in command:
        for item in [process,*process.children(recursive=True)]:
            try:
                io=item.io_counters();cpu=item.cpu_times()
                processes.append(dict(pid=item.pid,name=item.name(),ageSeconds=round(time.time()-item.create_time()),cpuSeconds=round(cpu.user+cpu.system,2),readBytes=io.read_bytes,writeBytes=io.write_bytes))
            except psutil.NoSuchProcess:pass
path=Path('C:/SpugHandoff/release/private/evening-test-prod-20261207/backend.log')
raw=path.read_bytes()
lines=[line.decode('ascii') for line in raw.splitlines() if line.isascii() and (b'[INFO]' in line or b'[ERROR]' in line)]
print(json.dumps(dict(processes=processes,logSize=len(raw),recent=lines[-8:])))
