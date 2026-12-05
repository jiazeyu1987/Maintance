import subprocess,json,hashlib
from pathlib import Path
repo=Path('C:/SpugHandoff/release/app-refresh-1205');out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
relative='IntRuoyiFronted/src/views/mes/pro/route/RouteFlowGraphDesigner.vue';file=repo/relative
blob=subprocess.check_output(['git','-C',str(repo),'show','HEAD:'+relative])
before=file.read_bytes();assert before.replace(b'\r\n',b'\n')==blob
node='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
results=[]
try:
 for label,content in [('LF',blob),('CRLF',blob.replace(b'\n',b'\r\n'))]:
  file.write_bytes(content)
  assert file.read_bytes()==content
  result=subprocess.run([node,'--test','--test-reporter=tap','tests/route-name-save-snapshot-token.test.cjs'],cwd=repo/'IntRuoyiFronted',capture_output=True)
  (out/('route-token-'+label+'.tap')).write_bytes(result.stdout+result.stderr)
  results.append({'ending':label,'exitCode':result.returncode,'sourceSha256':hashlib.sha256(content).hexdigest()})
  assert result.returncode==0
finally:file.write_bytes(before)
assert file.read_bytes()==before
(out/'route-test-portability.json').write_text(json.dumps(results,indent=2),encoding='utf8');print(json.dumps(results))
