import json, subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release/private/refresh-test-20261202')
proof=json.loads((root/'docker-probe.json').read_text(encoding='utf-8'))
check=json.loads((root/'docker-probe-recheck.json').read_text(encoding='utf-8'))
assert check['status']=='PASS'
name='intruoyi-build-probe:refresh-212740-backend'
assert proof['probeImage']==name
current=json.loads(subprocess.check_output(['docker','image','inspect',name]))[0]
assert current['RepoTags']==[name]
assert current['Id'] in (root/'docker-probe-recheck.log').read_text(encoding='utf-8')
assert not subprocess.check_output(['docker','ps','-a','--filter','ancestor='+name,'--format','{{.ID}}']).strip()
report=dict(currentImageId=current['Id'],firstImageId=proof['probeImageId'],removed=[])
destination=root/'docker-probe-cleanup.json'
assert not destination.exists(),'Review existing cleanup receipt'
destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
subprocess.run(['docker','image','rm',name],check=True)
report['removed'].append(name)
destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
old=subprocess.run(['docker','image','inspect',proof['probeImageId']],capture_output=True)
if old.returncode==0:
    info=json.loads(old.stdout)[0]
    assert not info.get('RepoTags') and not info.get('RepoDigests'),'Original probe acquired references; retain'
    assert not subprocess.check_output(['docker','ps','-a','--filter','ancestor='+proof['probeImageId'],'--format','{{.ID}}']).strip()
    subprocess.run(['docker','image','rm',proof['probeImageId']],check=True)
    report['removed'].append(proof['probeImageId'])
else:
    report['firstImageAlreadyAbsent']=True
assert subprocess.run(['docker','image','inspect',name],capture_output=True).returncode!=0
report['status']='PASS'
destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
