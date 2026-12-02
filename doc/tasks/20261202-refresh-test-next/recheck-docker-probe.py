import json, subprocess, time
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-20261202'
context=root/'state/packages/2026-12-02-21-27-40/build-context'
log=out/'docker-probe-recheck.log'
assert not log.exists(),'Review original recheck rather than overwrite'
command=['docker','build','--pull=false','--progress=plain','-f',str(context/'Dockerfile.backend'),'-t','intruoyi-build-probe:refresh-212740-backend',str(context)]
started=time.monotonic()
with log.open('wb') as stream:
    process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT)
    print('Task diagnostic Docker PID',process.pid,flush=True)
    while process.poll() is None:
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            print('Diagnostic active seconds',round(time.monotonic()-started),flush=True)
            if time.monotonic()-started>1800:
                raise RuntimeError('Diagnostic exceeded observation limit; inspect original PID before further action')
text=log.read_text(encoding='utf-8',errors='replace')
errors=[line for line in text.splitlines() if 'Exception 0x' in line or 'ERROR:' in line]
result=dict(returncode=process.returncode,elapsedSeconds=round(time.monotonic()-started),errors=errors,status='PASS' if process.returncode==0 and not errors else 'BLOCKED')
(out/'docker-probe-recheck.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
assert result['status']=='PASS','Docker diagnostic is not clean'
