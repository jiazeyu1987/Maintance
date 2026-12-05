import subprocess,json,hashlib
from pathlib import Path
repo=Path('C:/SpugHandoff/release/app-refresh-1205');out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
relative='IntRuoyiFronted/src/views/mes/pro/route/RouteFlowGraphDesigner.vue'
blob=subprocess.check_output(['git','-C',str(repo),'show','HEAD:'+relative]);before=(repo/relative).read_bytes()
assert b'\r\n' in before and b'\r\n' not in blob
assert before.replace(b'\r\n',b'\n')==blob,'Difference beyond Git checkout newline conversion'
proof={'path':relative,'beforeSha256':hashlib.sha256(before).hexdigest(),'gitBlobSha256':hashlib.sha256(blob).hexdigest(),'cause':'Windows autocrlf conversion; added source-extraction test requires literal LF','action':'materialize exact Git committed blob bytes for one clean tracked file; no source/test content edits','earlierCheckoutIndexResult':'core.autocrlf=false checkout-index left CRLF bytes; equality guard failed before any test ran'}
(out/'newline-checkout-before.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()
(repo/relative).write_bytes(blob)
assert (repo/relative).read_bytes()==blob
assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()
node='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
with (out/'route-name-git-blob.tap').open('xb') as log:
 result=subprocess.run([node,'--test','--test-reporter=tap','tests/route-name-save-snapshot-token.test.cjs'],cwd=repo/'IntRuoyiFronted',stdout=log,stderr=subprocess.STDOUT)
proof.update(exitCode=result.returncode,afterSha256=hashlib.sha256((repo/relative).read_bytes()).hexdigest())
(out/'newline-checkout-result.json').write_text(json.dumps(proof,indent=2),encoding='utf8');print(json.dumps(proof))
assert result.returncode==0
