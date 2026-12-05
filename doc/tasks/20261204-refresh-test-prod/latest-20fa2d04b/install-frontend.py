import sys,subprocess,os,json,hashlib
from pathlib import Path
from types import SimpleNamespace
root=Path('C:/SpugHandoff/release');app=root/'app-refresh-1205'
out=root/'private/refresh-test-prod-20261204/latest-20fa2d04b'
sys.path.insert(0,str(root/'mt-refresh-1205/ops/spug/release-center'))
from intruoyi_build import frontend_dependency_store
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()=='20fa2d04b75a66c4a6343313032a1438552a13d2'
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
store=frontend_dependency_store(SimpleNamespace(root=root/'state'),app/'IntRuoyiFronted')
pnpm='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm.cmd'
with (out/'frontend-install.log').open('xb') as log:
 result=subprocess.run([pnpm,'install','--frozen-lockfile','--reporter=append-only','--store-dir',str(store),'--package-import-method=hardlink','--verify-store-integrity=true'],cwd=app/'IntRuoyiFronted',stdout=log,stderr=subprocess.STDOUT,timeout=3600)
print(json.dumps({'exitCode':result.returncode,'logSha256':hashlib.sha256((out/'frontend-install.log').read_bytes()).hexdigest()}))
assert result.returncode==0
