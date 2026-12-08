"""Run changed preview/access call-chain tests against the frozen candidate."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

task = Path(__file__).resolve().parent
app = Path('C:/SpugHandoff/release/app-repaired-1208')
private = Path('C:/SpugHandoff/release/private/repaired-test-prod-20261208')
pin = json.loads((task/'candidate-pin.json').read_text(encoding='utf-8'))['commit']
assert subprocess.check_output(['git', '-C', str(app), 'rev-parse', 'HEAD']).decode().strip() == pin
assert not subprocess.check_output(['git', '-C', str(app), 'status', '--porcelain']).strip()
names = ['DccOnlineFilePreviewServiceTest', 'DccOnlineFilePreviewReadingSessionServiceTest',
         'DccOnlineFilePreviewControllerTest', 'DccControlledFilePreviewProtectionTest',
         'DccControlledFilePreviewDownloadApiTest', 'DccBusinessFileAccessProviderTest',
         'DccBusinessFileAccessProviderContextTest', 'BusinessFileAccessServiceTest']
mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
assert mode in ('all', 'dcc')
if mode == 'dcc':
    names = [name for name in names if name.startswith('Dcc')]
command = ['C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd',
           '-B', '-ntp', '-f', str(app/'IntRuoyiBackend/pom.xml'), '-pl', 'yudao-module-dcc,yudao-module-infra',
           '-am', '-Dtest='+','.join(names), '-Dsurefire.failIfNoSpecifiedTests=false', 'test']
env = dict(os.environ, JAVA_HOME='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1',
           MAVEN_OPTS='-Xmx4096m', JAVA_TOOL_OPTIONS='-Dfile.encoding=UTF-8')
suffix = '' if mode == 'all' else '-dcc'
log = private/('file-access-regression'+suffix+'.log')
with log.open('xb') as output:
    result = subprocess.run(command, cwd=app, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=5400)
tests = []
for name in names:
    files = list((app/'IntRuoyiBackend').glob('**/target/surefire-reports/TEST-*.'+name+'.xml'))
    if len(files) == 1:
        node = ET.parse(files[0]).getroot()
        tests.append(dict(name=name, **{key:int(node.attrib[key]) for key in ('tests','failures','errors','skipped')}))
passed = result.returncode == 0 and len(tests) == len(names) and all(t['tests'] > 0 and t['failures'] == t['errors'] == t['skipped'] == 0 for t in tests)
report = dict(commit=pin, command=command, exitCode=result.returncode, tests=tests,
              status='PASS' if passed else 'BLOCKED', logSha256=hashlib.sha256(log.read_bytes()).hexdigest())
(task/('file-access'+suffix+'-result.json')).write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report))
sys.exit(0 if passed else 1)
