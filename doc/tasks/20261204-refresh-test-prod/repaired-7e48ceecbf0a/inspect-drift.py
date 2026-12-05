import json,sys,subprocess,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test')
assert p['host']=='172.30.30.58'
code='import json,subprocess,os\nfrom pathlib import Path\np='+repr(p)+'''
result={'containers':{}}
for role in ('backend','frontend'):
 c=json.loads(subprocess.check_output(['docker','inspect',p[role]]))[0]
 i=json.loads(subprocess.check_output(['docker','image','inspect',c['Image']]))[0]
 result['containers'][role]={'id':c['Id'],'created':c['Created'],'started':c['State']['StartedAt'],'image':c['Image'],'configImage':c['Config']['Image'],'mounts':c['Mounts'],'imageCreated':i['Created'],'repoTags':i['RepoTags'],'labels':{k:v for k,v in c['Config'].get('Labels',{}).items() if any(x in k for x in ('release','compose','revision','source'))}}
root=Path(p['stagingRoot'])
result['stagingRoot']=str(root)
result['recentStageDirectories']=[{'name':f.name,'mtime':f.stat().st_mtime} for f in sorted(root.iterdir(),key=lambda f:f.stat().st_mtime,reverse=True)[:15]]
result['processes']=subprocess.check_output(['ps','-eo','pid,ppid,comm,etime'],universal_newlines=True)
print(json.dumps(result))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode==0,'read-only remote inspection failed'
j=json.loads(v.stdout);(out/'drift-containers.private.json').write_text(json.dumps(j,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in j.items() if k!='processes'},ensure_ascii=False))
