"""Validate the frozen latest commit without loading the dirty main checkout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
app=root/'app-repaired-1208';maintenance=root/'mt-repaired-1208';private=root/'private/final-test-prod-20261208'
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))['commit']
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==pin
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
mode=sys.argv[1];env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
changed=subprocess.check_output(['git','-C',str(app),'diff','--name-only','b711b76a329bf79ea66d79e85c1ee404ad573c09',pin],text=True).splitlines()
report=dict(commit=pin,mode=mode)
if mode=='preflight':
    sys.path[:0]=[str(maintenance),str(maintenance/'ops/spug/release-center')]
    from intruoyi_build import migration_inputs,historical_integrity,historical_package_integrity,target_input_plan
    from state_store import read_state
    migrations,references,artifacts=migration_inputs(app)
    report.update(migrationCount=len(migrations),targets={})
    for target in ('test','prod'):
        current=json.loads((private/(target+'-baseline.private.json')).read_text('utf-8'))
        historical_integrity(migrations,current['ledgerRecords'])
        plan=target_input_plan(migrations,current['ledgerRecords'],target)
        report['targets'][target]=[x['migrationId'] for x in plan['items'] if x['action']=='APPLY']
    old=root/'state/packages/2026-12-07-22-02-52/manifest.json'
    historical_package_integrity(migrations,references,json.loads(old.read_text('utf-8')))
    command=[sys.executable,'-X','utf8','-B','-m','unittest','scripts.preflight.test_release_source_registration']
    cwd=app;timeout=120
elif mode=='backend':
    names=[Path(p).stem for p in changed if '/src/test/' in p and p.endswith('Test.java')]
    names=sorted(set(names+['BusinessFileAccessServiceTest','DccControlledFilePreviewProtectionTest','DccControlledFileDetailAuthorizationGuardTest','DccControlledFileBodyReadCurrentSourceTest','DccBusinessFileAccessProviderTest','DccBusinessFileAccessProviderContextTest','DccOnlineFilePreviewServiceTest','DccOnlineFilePreviewReadingSessionServiceTest','DccOnlineFilePreviewControllerTest','DccControlledFilePreviewDownloadApiTest']))
    assert names
    modules=sorted({p.split('/')[1] for p in changed if '/src/test/' in p and p.endswith('Test.java')})
    modules=sorted(set(modules+['yudao-module-dcc','yudao-module-infra']))
    command=['C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd',
             '-B','-ntp','-f',str(app/'IntRuoyiBackend/pom.xml'),'-pl',','.join(modules),'-am',
             '-Dtest='+','.join(names),'-Dsurefire.failIfNoSpecifiedTests=false','test']
    env['JAVA_TOOL_OPTIONS']='-Dfile.encoding=UTF-8'
    env['MAVEN_OPTS']='-Xmx4096m'
    env['JAVA_HOME']='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1'
    cwd=app;timeout=5400
elif mode=='frontend':
    files=[p.removeprefix('IntRuoyiFronted/') for p in changed if p.startswith('IntRuoyiFronted/tests/') and p.endswith(('.js','.cjs','.mjs')) and ('.spec.' in p or '.test.' in p) and '.e2e.' not in p]
    assert files
    command=['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe',
             '--test','--test-reporter=tap',*files]
    cwd=app/'IntRuoyiFronted';timeout=300
else:
    raise ValueError(mode)
attempt=sys.argv[2] if len(sys.argv)>2 else 'initial'
assert attempt.replace('-','').isalnum()
log_path=private/(mode+('' if attempt=='initial' else '-'+attempt)+'.log')
with log_path.open('xb') as log:
    run=subprocess.run(command,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
report.update(attempt=attempt,exitCode=run.returncode,command=command,logSha256=hashlib.sha256(log_path.read_bytes()).hexdigest())
if mode=='backend':
    results=[]
    for name in names:
        matches=list((app/'IntRuoyiBackend').glob('**/target/surefire-reports/TEST-*.'+name+'.xml'))
        if len(matches)==1:
            node=ET.parse(matches[0]).getroot()
            results.append(dict(name=name,**{k:int(node.attrib[k]) for k in ('tests','failures','errors','skipped')}))
    report['tests']=results
    report['complete']=len(results)==len(names) and all(t['tests']>0 and t['failures']==t['errors']==t['skipped']==0 for t in results)
elif mode=='frontend':
    report['summary']=[s for s in log_path.read_text('utf-8').splitlines() if s.startswith(('# tests','# pass','# fail','# skipped'))]
    report['complete']='# fail 0' in report['summary'] and '# skipped 0' in report['summary']
else:
    report['complete']=run.returncode==0
report['status']='PASS' if report['complete'] and run.returncode==0 else 'BLOCKED'
(task/(mode+'-result.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report));assert report['status']=='PASS'
