"""Run committed focused fixtures against installed modules; no deployment commands."""
import argparse
import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.request

task=Path(__file__).resolve().parent
repo=task.parents[2]
source=Path('C:/SpugHandoff/release/source/ops/spug/release-center')
parser=argparse.ArgumentParser();parser.add_argument('--commit',required=True)
mode=parser.add_mutually_exclusive_group()
mode.add_argument('--executor-only',action='store_true')
mode.add_argument('--active-ui-only',action='store_true')
args=parser.parse_args()
names=('test_build_stages','test_cleanup_scan_budget','test_build_cleanup_state','test_cleanup_resume')
fixtures=('test_build_worktree_cleanup',*names)
prefix='ops/spug/release-center/'
assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()==args.commit
spec=importlib.util.spec_from_file_location('pipeline_installer',task/'install-pipeline.py')
installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
backup=installer.ROOT/'private/release-pipeline-20261207'
ui_index=installer.FILES.index(installer.UI_FILE)
ui_candidate,ui_delivery=installer.compose_ui(repo,args.commit,
    (backup/'originals'/(str(ui_index)+'.js')).read_bytes(),(backup/'ui-original-test.cjs').read_bytes())
assert ui_delivery==json.loads((backup/'ui-delivery.json').read_text(encoding='utf8')), 'UI provenance differs'
for relative in installer.FILES:
    committed=ui_candidate if relative==installer.UI_FILE else subprocess.check_output(['git','-C',str(repo),'show',args.commit+':'+relative])
    assert (installer.SOURCE/relative).read_bytes()==committed, 'Installed bytes differ: '+relative
def verify_active_ui():
    receipt=json.loads((task/'active-ui-deployment.json').read_text(encoding='utf8'))
    assert receipt['status']=='deployed' and receipt['commit']==args.commit
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        urllib.request.Request('http://127.0.0.1:18081/release-center/app.js',headers={'Cache-Control':'no-cache'}),timeout=30) as response:
        assert response.status==200 and installer.sha(response.read())==receipt['expectedSha256'], 'Served Spug UI differs from deployment receipt'
    return receipt
if args.active_ui_only:
    receipt=verify_active_ui()
    prior=json.loads((task/'installed-regression.json').read_text(encoding='utf8'))
    assert prior['commit']==args.commit and not any(prior[k] for k in ('failures','errors','skipped'))
    prior.update(activeUiVerified=True,spugUiHttpVerified=True,activeUiDeployment=receipt)
    (task/'installed-regression.json').write_text(json.dumps(prior,indent=2)+'\n',encoding='utf8')
    print('Installed source and active UI receipt verified; prior executor regressions retained')
    raise SystemExit(0)
config=json.loads(installer.CONFIG.read_text(encoding='utf-8-sig'))
request=urllib.request.Request('http://127.0.0.1:'+str(config['port'])+'/state',
                               headers={'X-Release-Key':config['bridgeKey']})
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=30) as response:
    state=json.loads(response.read())
assert isinstance(state.get('buildCloseouts'),list), 'Installed API lacks closeout summary'
assert not any(j.get('status') in ('running','queued') for j in state['jobs']), 'Executor is busy'
assert not any(c['status']=='pending' for c in state['buildCloseouts']), 'Pending closeout'
with tempfile.TemporaryDirectory(prefix='pipeline-installed-tests-') as folder:
    test_root=Path(folder)
    for name in fixtures:
        raw=subprocess.check_output(['git','-C',str(repo),'show',args.commit+':'+prefix+name+'.py'])
        (test_root/(name+'.py')).write_bytes(raw)
    sys.path[:0]=[str(source),str(test_root)]
    os.environ['PYTHONPATH']=os.pathsep.join((str(source),str(test_root)))
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    # Override any stale installed fixture without shadowing production modules.
    for name in fixtures:
        spec=importlib.util.spec_from_file_location(name,test_root/(name+'.py'))
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    suite=unittest.TestSuite()
    for name in names:suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[name]))
    for name in ('build_stages','build_cleanup_state','build_worktree_cleanup','cleanup_worker','executor'):
        module=importlib.import_module(name)
        assert Path(module.__file__).resolve().parent==source.resolve(), 'Wrong imported source: '+name
    result=unittest.TextTestRunner(verbosity=1).run(suite)
report=dict(commit=args.commit,tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),
            skipped=len(result.skipped),installedSourceVerified=True,stateApiVerified=True,
            uiDelivery=ui_delivery,sourceUiVerified=True,activeUiVerified=False,spugUiHttpVerified=False,
            jobs=len(state['jobs']),packages=len(state['packages']),closeouts=len(state['buildCloseouts']))
(task/'installed-regression.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
if result.wasSuccessful() and not result.skipped and not args.executor_only:
    report.update(activeUiVerified=True,spugUiHttpVerified=True,activeUiDeployment=verify_active_ui())
    (task/'installed-regression.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
