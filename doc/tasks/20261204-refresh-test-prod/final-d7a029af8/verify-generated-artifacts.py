"""Prove exact fixture artifacts by regenerating unchanged component tests elsewhere."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
task=Path(__file__).parent;root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/final-d7a029af8/fixture-artifact-ownership'
out.mkdir(exist_ok=False)
node='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
test_rel='IntRuoyiFronted/tests/unit/frontline-pqc-inspection-type-selector.test.cjs'
names={'preview.html','selector-desktop.png','selector-mobile.png','selector-patrol.png'}
specs=[('app-refresh-1204','7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'),('app-refresh-1205','d7a029af8f0f920c486e783ae964cbdc31a736d5')]
proof=[]
for name,commit in specs:
 repo=root/name;assert repo.resolve().parent==root.resolve() and not repo.is_symlink()
 assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()==commit
 source=repo/test_rel;raw=source.read_bytes()
 blob=subprocess.check_output(['git','-C',str(repo),'show',commit+':'+test_rel])
 assert raw.replace(b'\r\n',b'\n')==blob.replace(b'\r\n',b'\n')
 folder=repo/'IntRuoyiFronted/.runtime/pqc-inspection-ui'
 assert {p.name for p in folder.iterdir()}==names and not folder.is_symlink()
 archive=out/name/'original';archive.mkdir(parents=True)
 generated=out/name/'regenerated';generated.mkdir()
 entries=[]
 for p in sorted(folder.iterdir()):
  assert p.is_file() and not p.is_symlink()
  content=p.read_bytes();(archive/p.name).write_bytes(content)
  assert (archive/p.name).read_bytes()==content
  entries.append(dict(name=p.name,sha256=hashlib.sha256(content).hexdigest(),size=len(content)))
 # Keep every original assertion and all source/dependency resolution. Only the
 # test artifact output directory changes; originals are never overwritten.
 wrapper=out/name/'regenerate.cjs'
 script="""const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const filename=SOURCE;const input=fs.readFileSync(filename,'utf8');
const old="const artifacts = path.resolve('.runtime/pqc-inspection-ui')";
assert.equal(input.split(old).length,2);
const code=input.replace(old,'const artifacts = '+JSON.stringify(OUTPUT));
const m=new Module(filename,module);m.filename=filename;m.paths=Module._nodeModulePaths(path.dirname(filename));m._compile(code,filename);
""".replace('SOURCE',json.dumps(str(source))).replace('OUTPUT',json.dumps(str(generated)))
 wrapper.write_text(script,encoding='utf8')
 env=dict(os.environ);env.pop('NODE_PATH',None)
 env['PLAYWRIGHT_BROWSERS_PATH']=str(root/'private/refresh-test-prod-20261204/playwright-browsers')
 run=subprocess.run([node,str(wrapper)],cwd=repo/'IntRuoyiFronted',env=env,capture_output=True,timeout=180)
 (out/name/'regeneration.tap').write_bytes(run.stdout+run.stderr)
 assert run.returncode==0,'Fixture regeneration failed; originals preserved'
 assert {p.name for p in generated.iterdir()}==names
 for entry in entries:
  assert hashlib.sha256((generated/entry['name']).read_bytes()).hexdigest()==entry['sha256'],name+'/'+entry['name']+' differs; preserve originals'
 proof.append(dict(worktree=str(repo),commit=commit,test=test_rel,testSha256=hashlib.sha256(raw).hexdigest(),files=entries,regeneration='All original assertions passed; only output directory redirected; all four bytes identical'))
result=dict(status='PASS',scope='Exact eight local component-test artifacts only, no business E2E or remote action',worktrees=proof)
(task/'fixture-artifact-ownership.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',worktrees=len(proof),artifacts=sum(len(p['files']) for p in proof))))
