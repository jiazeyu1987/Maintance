"""Compare both inspectors on the same disposable real files, alternating order."""
import ast,hashlib,json,statistics,subprocess,sys,tempfile,time
from pathlib import Path
task=Path(__file__).resolve().parent
repo=Path('C:/SpugHandoff/release/pipeline-20261207')
sys.path.insert(0,str(repo/'ops/spug/release-center'))
import build_worktree_cleanup as current
old_source=subprocess.check_output(['git','-C',str(repo),'show',
    '0e93744d42b017572a989c2f629fbbb11ea08ce9:ops/spug/release-center/build_worktree_cleanup.py']).decode('utf8')
node=next(n for n in ast.parse(old_source).body if isinstance(n,ast.FunctionDef) and n.name=='_inspect')
namespace=dict(current.__dict__)
exec(compile(ast.Module(body=[node],type_ignores=[]),'<baseline-inspector>','exec'),namespace)
old=namespace['_inspect']; measurements={'baseline':[],'candidate':[]}
with tempfile.TemporaryDirectory(prefix='release-scan-benchmark-') as temp:
    root=Path(temp);tree={}
    for index in range(2000):
        relative='part'+str(index%20)+'/file'+str(index)+'.txt'
        path=root/relative;path.parent.mkdir(exist_ok=True)
        data=('verified content '+str(index)+'\n').encode()*32
        path.write_bytes(data);tree[relative]=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    for iteration in range(3):
        order=[('baseline',old),('candidate',current._inspect)]
        if iteration%2:order.reverse()
        for name,function in order:
            start=time.perf_counter();count,links=function(root,tree,False)
            elapsed=time.perf_counter()-start
            assert count==len(tree) and links==[]
            measurements[name].append(elapsed)
            print(json.dumps(dict(iteration=iteration,variant=name,seconds=elapsed)),flush=True)
result=dict(status='PASS',fileCount=2000,runs=measurements,
            medianSeconds={name:statistics.median(values) for name,values in measurements.items()},
            scope='Disposable warm-cache files only; not an end-to-end release speed claim.')
(task/'scan-benchmark.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result))
