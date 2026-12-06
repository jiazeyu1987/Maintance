import sys,subprocess,os,json,hashlib
from pathlib import Path
from types import SimpleNamespace
root=Path('C:/SpugHandoff/release');app=root/'app-latest-7e8ece9d'
out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'mt-latest-7e8ece9d/ops/spug/release-center'))
from intruoyi_build import frontend_dependency_store
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==json.loads(Path(__file__).with_name('candidate-pin.json').read_text('utf8'))['commit']
assert set(subprocess.check_output(['git','-C',str(app),'diff','--name-only'],text=True).splitlines()) <= {'IntRuoyiBackend/sql/mysql/release-sources.json'}
store=frontend_dependency_store(SimpleNamespace(root=root/'state'),app/'IntRuoyiFronted')
pnpm='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/fallback/pnpm.cmd'
with (out/'frontend-install.log').open('xb') as log:
 result=subprocess.run([pnpm,'install','--frozen-lockfile','--reporter=append-only','--store-dir',str(store),'--package-import-method=copy','--verify-store-integrity=true'],cwd=app/'IntRuoyiFronted',stdout=log,stderr=subprocess.STDOUT,timeout=3600)
print(json.dumps({'exitCode':result.returncode,'logSha256':hashlib.sha256((out/'frontend-install.log').read_bytes()).hexdigest()}))
assert result.returncode==0
