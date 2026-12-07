"""Run the affected local regression without invoking a business release."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('--repo', required=True)
parser.add_argument('--label', default='integration')
args = parser.parse_args()
task = Path(__file__).resolve().parent
source = Path(args.repo) / 'ops/spug/release-center'
modules = ('test_build_cleanup_state test_cleanup_resume test_cleanup_scan_budget '
           'test_integration_worktree_cleanup test_build_stages test_intruoyi_build '
           'test_build_recurrence_guards test_nas_package_retry test_interruption '
           'test_intruoyi_flow').split()
reports=[]
for name,cwd,names in [('release',source,modules),('portable',source.parent/'portable',['test_portable','test_state_handoff'])]:
    command = [sys.executable, '-X', 'utf8', '-B', '-m', 'unittest', *names, '-v']
    started = time.monotonic()
    result = subprocess.run(command, cwd=cwd, capture_output=True)
    output = (result.stdout + result.stderr).decode('utf-8', errors='strict')
    (task / (args.label+'-'+name+'-regression.log')).write_text(output, encoding='utf-8')
    reports.append(dict(command=command,cwd=str(cwd),exitCode=result.returncode,
                        elapsedSeconds=time.monotonic()-started,finalLines=output.splitlines()[-5:]))
report=dict(groups=reports,exitCode=max(row['exitCode'] for row in reports))
(task / (args.label+'-regression.json')).write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
print(json.dumps(report))
raise SystemExit(report['exitCode'])
