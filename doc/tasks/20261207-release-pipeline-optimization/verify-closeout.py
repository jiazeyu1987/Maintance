"""Final read-only identity, history and owned-worktree closeout checks."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import psutil

task=Path(__file__).resolve().parent
repo=task.parents[2]
spec=importlib.util.spec_from_file_location('installer',task/'install-pipeline.py')
installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
installed=json.loads((task/'installation-result.json').read_text(encoding='utf-8'))
tests=json.loads((task/'installed-regression.json').read_text(encoding='utf-8'))
assert tests['tests']==66 and tests['errors']==tests['failures']==tests['skipped']==0
assert tests['activeUiVerified'] and tests['spugUiHttpVerified'] and tests['installedSourceVerified']
process=psutil.Process(installed['newPid'])
assert process.create_time()==installed['newCreated']
assert Path(process.cwd())==installer.SOURCE/installer.PREFIX
config_raw=installer.CONFIG.read_bytes()
assert installer.sha(config_raw)==installed['configurationSha256']
config=json.loads(config_raw.decode('utf-8-sig'))
assert installer.identity(config)['application']['id']=='intruoyi'
sys.path.insert(0,str(installer.SOURCE/installer.PREFIX))
from state_store import read_state
state=read_state(installer.STATE/'state.sqlite3')
assert installer.fingerprint(state)==installed['historySha256']
installer.idle(state)
proof=json.loads((task/'worktree-cleanup.json').read_text(encoding='utf-8'))
assert proof['status']=='passed' and proof['registeredAfter'] is False and proof['physicalPathExists'] is False
target=Path(proof['path'])
assert target.resolve().parent==installer.ROOT.resolve() and not os.path.lexists(target)
worktrees=subprocess.check_output(['git','-C',str(repo),'worktree','list','--porcelain']).decode('utf-8')
assert all(Path(line[9:]).resolve()!=target.resolve() for line in worktrees.splitlines() if line.startswith('worktree '))
subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',installed['commit'],'int_main'],check=True)
active=json.loads((task/'active-ui-deployment.json').read_text(encoding='utf-8'))
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:18081/release-center/app.js',timeout=15) as response:
    assert response.status==200 and installer.sha(response.read())==active['expectedSha256']
report=dict(status='passed',implementationCommit=installed['commit'],
            executorPid=process.pid,stableDirectory=process.cwd(),historyPreserved=True,
            jobs=len(state['jobs']),packages=len(state['packages']),configurationPreserved=True,
            activeUiHttpVerified=True,ownedWorktreeRemoved=True,gitRegistrationRemoved=True,
            mergedInto='int_main',businessReleasePerformed=False)
(task/'final-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report))
