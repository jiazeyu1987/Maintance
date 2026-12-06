"""Run affected committed-source regressions in this task's checkout."""
import os,sys,json,subprocess,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
task=Path(__file__).parent
app=Path('C:/SpugHandoff/release/app-latest-7e8ece9d')
out=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206')
pin=json.loads((task/'candidate-pin.json').read_text('utf8'))['commit']
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==pin
mode=sys.argv[1]
dirty=subprocess.check_output(['git','-C',str(app),'diff','--name-only'],text=True).splitlines()
assert set(dirty)<= {'IntRuoyiBackend/sql/mysql/release-sources.json','scripts/tests/test_edhr012_active_order_lock_index_mysql.py','scripts/tests/test_edhr013_full_idempotency_mysql.py'}
changed=subprocess.check_output(['git','-C',str(app),'diff','--name-only','1cb7cb3f1',pin],text=True).splitlines()
env=dict(os.environ);env['PYTHONUTF8']='1';env['PYTHONDONTWRITEBYTECODE']='1'
if mode=='backend':
    names=[Path(p).stem for p in changed if '/src/test/' in p and p.endswith('Test.java')]
    cmd=['C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd','-B','-ntp','-f',str(app/'IntRuoyiBackend/pom.xml'),'-pl','yudao-module-mes','-am','-Dtest='+','.join(names),'-Dsurefire.failIfNoSpecifiedTests=false','test']
    env['JAVA_HOME']='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1'
    cwd=app;timeout=5400
elif mode=='frontend':
    files=[p.removeprefix('IntRuoyiFronted/') for p in changed if p.startswith('IntRuoyiFronted/tests/') and p.endswith(('.js','.cjs','.mjs'))]
    files.append('scripts/calendar-initialization-selection-regression.cjs')
    cmd=['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--test','--test-reporter=tap',*files]
    cwd=app/'IntRuoyiFronted';timeout=300
elif mode in ('mysql012','mysql013'):
    name={'mysql012':'test_edhr012_active_order_lock_index_mysql.py','mysql013':'test_edhr013_full_idempotency_mysql.py'}[mode]
    cmd=[sys.executable,'-X','utf8','-B',str(app/'scripts/tests'/name)]
    cwd=app;timeout=600
else:
    raise ValueError(mode)
stem=mode+('-tmpfs' if mode.startswith('mysql') else '')
with (out/(stem+'.log')).open('xb') as log:
    result=subprocess.run(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
report=dict(commit=pin,mode=mode,exitCode=result.returncode,command=cmd,uncommittedChanges=dirty,logSha256=hashlib.sha256((out/(stem+'.log')).read_bytes()).hexdigest())
if mode=='backend':
    tests=[]
    for name in names:
        matches=list((app/'IntRuoyiBackend').glob('**/target/surefire-reports/TEST-*.'+name+'.xml'))
        if len(matches)==1:
            node=ET.parse(matches[0]).getroot();tests.append(dict(name=name,**{k:int(node.attrib[k]) for k in ('tests','failures','errors','skipped')}))
    report['tests']=tests
    report['complete']=len(tests)==len(names) and all(t['tests']>0 and t['failures']==t['errors']==t['skipped']==0 for t in tests)
elif mode=='frontend':
    report['summary']=[s for s in (out/(mode+'.log')).read_text('utf8').splitlines() if s.startswith(('# tests','# pass','# fail','# skipped'))]
    report['complete']='# fail 0' in report['summary'] and '# skipped 0' in report['summary']
else:report['complete']=result.returncode==0
(task/(stem+'-result.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
assert result.returncode==0 and report['complete']
