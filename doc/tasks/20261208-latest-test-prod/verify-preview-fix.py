"""Validate only the two owned test fixes and related authorization contracts."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
task = Path(__file__).resolve().parent
app = Path('C:/SpugHandoff/release/app-latest-1208')
private = Path('C:/SpugHandoff/release/private/latest-test-prod-20261208')
names = ['BusinessFileAccessServiceTest', 'DccControlledFilePreviewProtectionTest',
         'DccControlledFileDetailAuthorizationGuardTest', 'DccControlledFileBodyReadCurrentSourceTest',
         'DccBusinessFileAccessProviderTest', 'DccBusinessFileAccessProviderContextTest',
         'DccOnlineFilePreviewServiceTest', 'DccOnlineFilePreviewReadingSessionServiceTest',
         'DccOnlineFilePreviewControllerTest', 'DccControlledFilePreviewDownloadApiTest']
assert subprocess.check_output(['git','-C',str(app),'branch','--show-current']).decode().strip() == 'codex/release-regression-fixes-1208'
command = ['C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd',
           '-B','-ntp','-f',str(app/'IntRuoyiBackend/pom.xml'),'-pl','yudao-module-dcc,yudao-module-infra',
           '-am','-Dtest='+','.join(names),'-Dsurefire.failIfNoSpecifiedTests=false','test']
env = dict(os.environ, JAVA_HOME='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1',
           MAVEN_OPTS='-Xmx4096m',JAVA_TOOL_OPTIONS='-Dfile.encoding=UTF-8')
attempt = sys.argv[1]
assert attempt.isalnum()
log = private/('preview-fix-'+attempt+'.log')
with log.open('xb') as output:
    run = subprocess.run(command,cwd=app,env=env,stdout=output,stderr=subprocess.STDOUT,timeout=3600)
tests=[]
for name in names:
    files=list((app/'IntRuoyiBackend').glob('**/target/surefire-reports/TEST-*.'+name+'.xml'))
    if len(files)==1:
        node=ET.parse(files[0]).getroot()
        tests.append(dict(name=name,**{k:int(node.attrib[k]) for k in ('tests','failures','errors','skipped')}))
passed=run.returncode==0 and len(tests)==len(names) and all(t['tests']>0 and t['failures']==t['errors']==t['skipped']==0 for t in tests)
report=dict(status='PASS' if passed else 'BLOCKED',exitCode=run.returncode,tests=tests,command=command,
            logSha256=hashlib.sha256(log.read_bytes()).hexdigest())
(task/('preview-fix-'+attempt+'-result.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report));sys.exit(0 if passed else 1)
