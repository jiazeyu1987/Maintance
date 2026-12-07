"""Verify exact derived caches, then close this integrated task's checkout."""
import hashlib
import importlib.util
import io
import json
import marshal
from pathlib import Path
import subprocess
import sys

task=Path(__file__).resolve().parent
repo=task.parents[2]
root=Path('C:/SpugHandoff/release')
target=root/'pipeline-20261207'
commit='6010429f718dd8f3757e4e4de1b74f1cbd4a07ac'
branch='codex/release-pipeline-20261207'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import _consumers, _registration, cleanup_build_worktree, CleanupPending
from cleanup_worker import atomic_json

def git(*args):
    return subprocess.check_output(['git','-c','core.longpaths=true','-C',str(target),*args])

proof_path=task/'worktree-cleanup.json'
prior=json.loads(proof_path.read_text(encoding='utf-8')) if proof_path.exists() else None
if not prior:
    assert target.resolve().parent==root.resolve() and target.resolve()!=repo.resolve()
    assert git('rev-parse','HEAD').decode().strip()==commit
    assert not git('status','--porcelain','-z','--untracked-files=all')
    subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',commit,'int_main'],check=True)
    registered=_registration(repo,target.resolve())
    assert registered and registered.get('branch')=='refs/heads/'+branch and not registered.get('locked')
    expected=['ops/spug/release-center/__pycache__/'+name+'.cpython-312.pyc' for name in
              ('build_worktree_cleanup','cleanup_worker','executor','release_order','state_store')]
    ignored=[x.decode('utf-8') for x in git('ls-files','--others','--ignored','--exclude-standard','-z').split(b'\0') if x]
    assert sorted(ignored)==sorted(expected), 'Unexpected ignored files preserved'
    rows=[]
    for relative in expected:
        path=target/relative
        assert not path.is_symlink() and not path.is_junction()
        source=path.parent.parent/(path.name.split('.cpython-')[0]+'.py')
        git('ls-files','--error-unmatch',source.relative_to(target).as_posix())
        data=path.read_bytes();content=source.read_bytes();stats=source.stat()
        assert data[:4]==importlib.util.MAGIC_NUMBER and int.from_bytes(data[4:8],'little')==0
        assert int.from_bytes(data[8:12],'little')==int(stats.st_mtime)&0xffffffff
        assert int.from_bytes(data[12:16],'little')==len(content)&0xffffffff
        stream=io.BytesIO(data[16:]);original=marshal.load(stream)
        assert stream.tell()==len(data)-16 and Path(original.co_filename).resolve()==source.resolve()
        compiled=compile(content,original.co_filename,'exec',dont_inherit=True,optimize=0)
        # Version 2 compares every code field without version-4 object-reference
        # encoding, whose bytes vary with the in-memory sharing of equal strings.
        assert original==compiled and marshal.dumps(original,2)==marshal.dumps(compiled,2), 'Cache differs from controlled source'
        rows.append(dict(path=relative,source=source.relative_to(target).as_posix(),
                         cacheSha256=hashlib.sha256(data).hexdigest(),sourceSha256=hashlib.sha256(content).hexdigest()))
    _consumers(target.resolve())
    cache_proof=dict(status='verified',commit=commit,files=rows,exactCompiledCodeMatch=True,comparisonMarshalVersion=2)
    atomic_json(task/'generated-cache-cleanup.json',cache_proof)
    if '--apply' not in sys.argv:
        print(json.dumps(cache_proof));raise SystemExit(0)
    backup=root/'private/release-pipeline-20261207/generated-cache'
    assert backup.parent.is_dir(), 'Installation backup must already exist'
    backup.mkdir(exist_ok=False)
    for row in rows:
        path=target/row['path'];data=path.read_bytes()
        assert hashlib.sha256(data).hexdigest()==row['cacheSha256']
        saved=backup/path.name;saved.write_bytes(data)
        assert saved.read_bytes()==data
        path.unlink()
    cache_dir=target/'ops/spug/release-center/__pycache__'
    assert not list(cache_dir.iterdir());cache_dir.rmdir()
    assert not git('ls-files','--others','--ignored','--exclude-standard','-z')
    cache_proof.update(status='removed',originalBytesPreservedPrivately=True)
    atomic_json(task/'generated-cache-cleanup.json',cache_proof)
else:
    assert '--apply' in sys.argv, 'Existing removal must be observed explicitly'

def save(value):atomic_json(proof_path,value)
try:
    result=cleanup_build_worktree(repo,target,root,commit,integration_branch=branch,
        merged_into='int_main',prior_proof=prior,before_remove=save,wait_seconds=15)
except CleanupPending:
    print(json.dumps(dict(status='pending',originalOperationPreserved=True)));raise SystemExit(3)
result.update(branch=branch,mergedInto='int_main',producedNewCommits=True,mergedCommit=commit)
save(result)
print(json.dumps(result))
