"""Run affected candidate regressions in exclusive worktrees."""
import os,sys,json,subprocess,hashlib,shutil
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
app=root/'app-latest-1213-followup';mt=root/'mt-latest-1213-followup';private=root/'private/latest-followup-1213'
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==pin['commit']
changed=subprocess.check_output(['git','-C',str(app),'diff','--name-only','aaea81e9a9a3de668905aaf977656e6ffa181a75',pin['commit']]).decode().splitlines()
mode=sys.argv[1]; env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
if mode=='dependencies':
    sys.path[:0]=[str(mt),str(mt/'ops/spug/release-center')]
    from intruoyi_build import install_frontend
    executor=SimpleNamespace(root=root/'state',log=lambda j,m:print(m,flush=True))
    install_frontend(executor,{'id':'latest-followup-1213-dependencies'},shutil.which('pnpm.cmd'),app/'IntRuoyiFronted')
    print('Dependencies PASS');sys.exit(0)
if mode=='frontend':
    files=[p.removeprefix('IntRuoyiFronted/') for p in changed if p.startswith('IntRuoyiFronted/tests/') and p.endswith(('.cjs','.mjs','.js'))]
    command=['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--test','--test-reporter=tap',*files]
    cwd=app/'IntRuoyiFronted'
elif mode=='backend':
    names=[Path(p).stem for p in changed if '/src/test/' in p and p.endswith('Test.java')]
    command=['C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd','-B','-ntp','-f',str(app/'IntRuoyiBackend/pom.xml'),'-pl','yudao-module-bpm,yudao-module-dcc,yudao-module-mes','-am','-Dtest='+','.join(names),'-Dsurefire.failIfNoSpecifiedTests=false','test']
    env['JAVA_HOME']='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1';env['JAVA_TOOL_OPTIONS']='-Dfile.encoding=UTF-8';cwd=app
else: raise ValueError(mode)
log=private/(mode+'.log')
with log.open('xb') as stream:
    run=subprocess.run(command,cwd=cwd,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=5400)
report={'commit':pin['commit'],'command':command,'exitCode':run.returncode,'logSha256':hashlib.sha256(log.read_bytes()).hexdigest()}
if mode=='backend':
    results=[]
    for name in names:
        paths=list((app/'IntRuoyiBackend').glob('*/target/surefire-reports/TEST-*.'+name+'.xml'))
        if len(paths)==1:
            node=ET.parse(paths[0]).getroot();results.append({'name':name,**{k:int(node.attrib[k]) for k in ('tests','failures','errors','skipped')}})
    report['tests']=results
    valid=len(results)==len(names) and all(x['tests']>0 and x['failures']==x['errors']==x['skipped']==0 for x in results)
else:
    report['summary']=[s for s in log.read_text('utf-8').splitlines() if s.startswith(('# tests','# pass','# fail','# skipped'))]
    valid='# fail 0' in report['summary'] and '# skipped 0' in report['summary']
report['status']='PASS' if run.returncode==0 and valid else 'FAIL'
(task/(mode+'-result.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report));sys.exit(0 if report['status']=='PASS' else 1)
