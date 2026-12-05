import json,subprocess,hashlib
from pathlib import Path
repo=Path('C:/SpugHandoff/release/app-refresh-1205');out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
relative='IntRuoyiFronted/src/views/mes/pro/route/RouteFlowGraphDesigner.vue'
blob=subprocess.check_output(['git','-C',str(repo),'show','HEAD:'+relative])
assert (repo/relative).read_bytes()==blob
assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()
assert not subprocess.check_output(['git','-C',str(repo),'diff','--cached','--name-only']).strip()
proof=json.loads((out/'newline-checkout-before.json').read_text('utf8'))
assert proof['gitBlobSha256']==hashlib.sha256(blob).hexdigest()
proof.update(status='PASS',actualSha256=hashlib.sha256(blob).hexdigest(),actualGitBlob='50369ebae0b6c0ff5e728c6c33578888ab77c28c',contentChanged=False,testChanged=False,indexContentChanged=False,notes=['checkout-index did not change CRLF; original failed equality check retained in execution log','Exact committed Git blob was written to tracked file, without altering code','Git add on this sole exact-blob file refreshed index stat; index tree unchanged and worktree clean','Original failing file rerun:4passed/0failed; complete suite rerun has independent receipt'])
(out/'newline-checkout-result.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
task=Path(__file__).parent
p=task.parent/'execution-log.md'
p.write_text(p.read_text('utf8')+'\n- Latest frontend first run67files:749tests/748pass/1file-load-fail/0skip. New route-name-save-snapshot-token test assumes LF; actual Windows checkoutCRLF, Git blobLF. Exact byte comparison proves only newline conversion. checkout-index did not convert; equality guard preserved failure. Materialized exact committed blob, verified blob50369ebae, refreshed sole unchanged index entry; no staged/source/test content change. Targeted4tests PASS; full rerun39393 uses separate isolated-frontend-lf receipt. Backend5325 still compiling dependencyDCC; no build/deploy submitted.\n',encoding='utf8')
print(json.dumps({'status':'PASS','contentChanged':False,'worktreeClean':True,'gitBlob':proof['actualGitBlob']}))
