import sys,json,subprocess,hashlib
from pathlib import Path
app=Path('C:/SpugHandoff/release/app-latest-1213-followup/IntRuoyiBackend')
out=Path('C:/SpugHandoff/release/private/latest-followup-1213')
command=[sys.executable,'-X','utf8','-B','script/release/run-release-migration-policy-gate.py','--sql-root','sql/mysql']
r=subprocess.run(command,cwd=app,capture_output=True)
(out/'migration-policy.stdout.private.json').write_bytes(r.stdout)
(out/'migration-policy.stderr.private.log').write_bytes(r.stderr)
print(json.dumps({'exitCode':r.returncode,'stdoutSha256':hashlib.sha256(r.stdout).hexdigest(),'stderrBytes':len(r.stderr)}))
sys.exit(r.returncode)
