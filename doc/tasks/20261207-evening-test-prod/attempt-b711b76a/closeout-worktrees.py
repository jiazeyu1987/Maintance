"""Remove only this task's clean detached worktrees after verified release."""
import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
out=root/'private/validated-test-prod-20261207'
pins=json.loads((task/'package-pin.json').read_text('utf8'))
for env,folder in [('test',out),('prod',out/'prod')]:
    runtime=json.loads((folder/f'{env}-final-runtime-verification.json').read_text('utf8'))
    contract=json.loads((folder/'database-contract-summary.json').read_text('utf8'))
    review=json.loads((folder/f'{env}-page-review.json').read_text('utf8'))
    scheduler=json.loads((folder/f'scheduler-{env}-audit-20261207.private.json').read_text('utf8'))
    assert runtime['status']==contract['status']=='PASS' and runtime['releaseTag']==pins['releaseTag']
    assert runtime['packageSha256']==contract['packageSha256']==review['packageSha256']==pins['packageSha256']
    assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
    assert scheduler['releaseTag']==pins['releaseTag'] and set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree
sources=[task.parent/"candidate-pin.json",task.parent/"attempt-37193baa/candidate-pin.json",task/"candidate-pin.json"]
config=json.loads((root/"executor.private.json").read_text("utf-8-sig"))
items=[]
for source_path in sources:
    source=json.loads(source_path.read_text("utf-8"))
    for item in source["worktrees"]:
        directory=Path(item["path"])
        assert directory.parent.resolve()==root.resolve()
        repo=config["repo"] if directory.name.startswith("app-") else str(task.parents[3])
        items.append((repo,directory.name,item["commit"]))
assert {item[1] for item in items}=={"app-evening-1207","mt-evening-1207","app-repaired-1207","mt-repaired-1207","app-validated-1207","mt-validated-1207"}
assert len(items)==6
# Generated browser evidence is separately preserved before the normal cleanup guard.
import hashlib
artifact_rows=json.loads((task/"owned-test-artifacts.json").read_text("utf-8"))
for row in artifact_rows:
    directory=Path(row["artifactDirectory"])
    assert directory==Path(row["worktree"])/"IntRuoyiFronted/.runtime/pqc-inspection-ui"
    assert Path(row["worktree"]).name in {item[1] for item in items}
    assert Path(row["worktree"]).resolve().parent==root.resolve()
    assert directory.resolve().is_relative_to(Path(row["worktree"]).resolve())
    archive=out/"preserved-validation-artifacts"/Path(row["worktree"]).name
    archive.mkdir(parents=True,exist_ok=True)
    if directory.exists():
        assert not directory.is_symlink() and not directory.is_junction()
        assert {p.name for p in directory.iterdir()}<={item["name"] for item in row["files"]}
    for item in row["files"]:
        src=directory/item["name"]; dst=archive/item["name"]
        assert src.parent==directory and dst.parent==archive
        if src.exists():
            assert src.is_file() and not src.is_symlink()
            data=src.read_bytes(); assert hashlib.sha256(data).hexdigest()==item["sha256"]
            if not dst.exists():
                with dst.open("xb") as stream: stream.write(data)
        assert dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest()==item["sha256"]
        if src.exists():
            assert hashlib.sha256(src.read_bytes()).hexdigest()==item["sha256"]
            src.unlink()
    if directory.exists(): directory.rmdir()
(task/"test-artifacts-preserved.json").write_text(json.dumps({"status":"PASS","records":artifact_rows},indent=2),encoding="utf-8")
if len(sys.argv)>1:
    names=set(sys.argv[1:]);assert names<={item[1] for item in items}
    items=[i for i in items if i[1] in names]
for repo,name,commit in items:
    proof=task/(name+'-cleanup.json')
    prior=json.loads(proof.read_text('utf8')) if proof.exists() else None
    def save(result):
        temp=proof.with_suffix('.tmp');temp.write_text(json.dumps(result,indent=2),encoding='utf8');temp.replace(proof)
    result=cleanup_build_worktree(repo,root/name,root,commit,prior_proof=prior,before_remove=save)
    save(result);print(json.dumps(result),flush=True)
