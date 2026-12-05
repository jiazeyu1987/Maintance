"""Resolve local fixture ownership, retaining the strict PNG byte mismatch."""
import hashlib,json,subprocess
from pathlib import Path
from PIL import Image,ImageChops
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent
out=root/'private/refresh-test-prod-20261204/final-d7a029af8/fixture-artifact-ownership'
names={'preview.html','selector-desktop.png','selector-mobile.png','selector-patrol.png'}
old=out/'app-refresh-1204';tap=(old/'regeneration.tap').read_text('utf8')
assert all(x in tap for x in ('pass 2','fail 0','skipped 0'))
differences=[]
for name in sorted(names):
 a=(old/'original'/name).read_bytes();b=(old/'regenerated'/name).read_bytes()
 if name!='selector-desktop.png':assert a==b,name
 else:
  first=Image.open(old/'original'/name).convert('RGB');second=Image.open(old/'regenerated'/name).convert('RGB')
  assert first.size==second.size==(1000,700)
  delta=ImageChops.difference(first,second);pixels=list(delta.get_flattened_data())
  assert delta.getbbox()==(194,151,195,152) and sum(any(v) for v in pixels)==1 and max(max(v) for v in pixels)==4
  differences.append(dict(name=name,changedPixels=1,bbox=[194,151,195,152],maxChannelDelta=4,assessment='Codex inspected both images: same component fixture; single corner-edge rendering variance. Ownership proof, not pixel-golden-test success.',originalSha256=hashlib.sha256(a).hexdigest(),regeneratedSha256=hashlib.sha256(b).hexdigest()))
specs=[('app-refresh-1204','7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'),('app-refresh-1205','d7a029af8f0f920c486e783ae964cbdc31a736d5')]
source_paths=['IntRuoyiFronted/tests/unit/frontline-pqc-inspection-type-selector.test.cjs','IntRuoyiFronted/src/views/mes/pro/feedback/FrontlinePqcInspectionTypeSelector.vue']
baseline={};proof=[]
for name,commit in specs:
 repo=root/name
 assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()==commit
 sources=[]
 for rel in source_paths:
  blob=subprocess.check_output(['git','-C',str(repo),'show',commit+':'+rel]);current=(repo/rel).read_bytes().replace(b'\r\n',b'\n')
  assert current==blob.replace(b'\r\n',b'\n')
  sha=hashlib.sha256(current).hexdigest()
  if name=='app-refresh-1204':baseline[rel]=sha
  else:assert sha==baseline[rel]
  sources.append(dict(path=rel,sha256=sha))
 folder=repo/'IntRuoyiFronted/.runtime/pqc-inspection-ui';assert {p.name for p in folder.iterdir()}==names
 archive=out/name/'original';archive.mkdir(parents=True,exist_ok=True)
 entries=[]
 for p in sorted(folder.iterdir()):
  assert p.is_file() and not p.is_symlink()
  raw=p.read_bytes();assert raw==(old/'original'/p.name).read_bytes()
  if (archive/p.name).exists():assert (archive/p.name).read_bytes()==raw
  else:(archive/p.name).write_bytes(raw)
  assert (archive/p.name).read_bytes()==raw
  entries.append(dict(name=p.name,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw)))
 proof.append(dict(worktree=str(repo),commit=commit,sources=sources,files=entries,archive=str(archive)))
result=dict(status='PASS',scope='Exact eight known local component-test artifacts; original assertions passed, original PNG byte mismatch retained and separately reviewed; not real business E2E',worktrees=proof,regenerationTapSha256=hashlib.sha256((old/'regeneration.tap').read_bytes()).hexdigest(),differences=differences)
(task/'fixture-artifact-ownership.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',worktrees=2,artifacts=8,exactAcrossOriginalWorktrees=True,renderingDifference= differences[0])))
