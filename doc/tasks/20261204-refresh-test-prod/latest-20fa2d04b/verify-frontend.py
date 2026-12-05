import hashlib, json, os, subprocess, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release/app-refresh-1205')
commit='20fa2d04b75a66c4a6343313032a1438552a13d2'
assert subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD']).decode().strip()==commit
assert not subprocess.check_output(['git','-C',str(root),'status','--porcelain']).strip()
manifest=json.loads((root/'docs/tasks/20261204-frontend-release-validation/validation-manifest.json').read_text(encoding='utf-8'))
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
out.mkdir(exist_ok=True)
env=os.environ.copy()
env.pop('NODE_PATH',None)
env['PLAYWRIGHT_BROWSERS_PATH']=str(out.parent/'playwright-browsers')
receipt=sys.argv[1] if len(sys.argv)>1 else 'isolated-frontend'
assert receipt in ('isolated-frontend','frontend-browser-ready','isolated-frontend-lf')
assert not (out/(receipt+'.tap')).exists(), 'Preserve original results'
node='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
files=json.loads(Path(__file__).with_name('frontend-validation-files.json').read_text(encoding='utf-8'))
if receipt=='frontend-browser-ready':
    files=['tests/unit/frontline-pqc-'+name+'.test.cjs' for name in ('completion','groups','inspection-type-selector')]
run=subprocess.run([node,'--test','--test-reporter=tap',*files],cwd=root/'IntRuoyiFronted',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
(out/(receipt+'.tap')).write_bytes(run.stdout)
summary=[line for line in run.stdout.decode('utf-8').splitlines() if line.startswith(('# tests','# pass','# fail','# skipped'))]
result=dict(commit=commit,files=files,exitCode=run.returncode,summary=summary,sha256=hashlib.sha256(run.stdout).hexdigest())
(out/(receipt+'.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
assert run.returncode==0 and '# fail 0' in summary and '# skipped 0' in summary
