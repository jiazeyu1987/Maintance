import json,subprocess,hashlib,os,sys,xml.etree.ElementTree as ET
from pathlib import Path
repo=Path('C:/SpugHandoff/release/app-refresh-1205');out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
commit='20fa2d04b75a66c4a6343313032a1438552a13d2'
assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()==commit
repair=len(sys.argv)>1 and sys.argv[1] in ('repair','repair-v2')
if repair:
 changed=subprocess.check_output(['git','-C',str(repo),'diff','--name-only'],text=True).splitlines()
 assert set(changed)=={'IntRuoyiBackend/yudao-module-mes/src/test/java/cn/iocoder/yudao/module/mes/service/pro/route/MesProRouteServiceImplDisplayFieldsTest.java','IntRuoyiFronted/tests/route-name-save-snapshot-token.test.cjs'}
else:
 assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip()
stem='backend-tests-'+sys.argv[1] if repair else 'backend-tests'
names=['MesProRouteVersionControllerTest','MesProRouteCandidateConfigServiceTest','MesProRouteProcessFlowServiceImplTest','MesProRouteServiceImplDisplayFieldsTest','MesProRouteVersionWorkflowServiceTest','MesFrontlinePqcPatrolRoundTest','MesTeamLeaderActiveOrderServiceTest']
mvn='C:/Users/D01021/AppData/Local/Programs/JavaMaven/apache-maven-3.9.12/bin/mvn.cmd'
cmd=[mvn,'-B','-ntp','-f',str(repo/'IntRuoyiBackend/pom.xml'),'-pl','yudao-module-mes','-am','-Dtest='+','.join(names),'-Dsurefire.failIfNoSpecifiedTests=false','test']
env=os.environ.copy();env['JAVA_HOME']='C:/Users/D01021/AppData/Local/Programs/JavaMaven/jdk-17.0.20.1+1'
with (out/(stem+'.log')).open('xb') as log:
 run=subprocess.run(cmd,env=env,cwd=repo,stdout=log,stderr=subprocess.STDOUT,timeout=5400)
report={'commit':commit,'uncommittedTestRepair':repair,'exitCode':run.returncode,'tests':[],'logSha256':hashlib.sha256((out/(stem+'.log')).read_bytes()).hexdigest()}
for name in names:
 matches=list((repo/'IntRuoyiBackend/yudao-module-mes/target/surefire-reports').glob('TEST-*.'+name+'.xml'))
 if len(matches)==1:
  tree=ET.parse(matches[0]).getroot();report['tests'].append({'name':name,**{k:int(tree.attrib[k]) for k in ('tests','failures','errors','skipped')}})
(out/(stem+'.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
assert run.returncode==0 and len(report['tests'])==len(names)
assert all(t['tests']>0 and t['failures']==t['errors']==t['skipped']==0 for t in report['tests'])
