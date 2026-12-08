import json,os,subprocess,sys,time,hashlib
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
worktree=root/'build/2026-12-08-19-16-10';private=root/'private/final-test-prod-20261208'
command=[sys.executable,str(worktree/'scripts/preflight/check-menu-migrations.py'),'--repo',str(worktree),'--packaged-sql',str(root/'state/packages/2026-12-08-19-16-10/packaged-sql-inputs.json')]
start=time.monotonic();status='BLOCKED';code=None
with (private/'menu-gate-diagnostic.stdout.log').open('xb') as output,(private/'menu-gate-diagnostic.stderr.log').open('xb') as error:
 try:
  run=subprocess.run(command,cwd=root/'source/ops/spug/release-center',stdout=output,stderr=error,timeout=120)
  code=run.returncode;status='PASS' if code==0 else 'BLOCKED'
 except subprocess.TimeoutExpired:pass
report=dict(status=status,exitCode=code,elapsedSeconds=time.monotonic()-start,timeoutSeconds=120,command=command)
(task/'menu-gate-diagnostic.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report));raise SystemExit(0 if status=='PASS' else 1)
