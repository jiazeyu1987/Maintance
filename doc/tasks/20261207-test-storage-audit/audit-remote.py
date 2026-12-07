import concurrent.futures,json,subprocess,os,shutil
from pathlib import Path
def run(args,timeout=35):
 try:v=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 except subprocess.TimeoutExpired as e:
  return dict(command=args,status='TIMEOUT',stdout=(e.output or b'').decode('utf8',errors='replace'),stderr='Incomplete statistics; no capacity conclusion for this command')
 return dict(command=args,exitCode=v.returncode,stdout=v.stdout.decode('utf8',errors='replace'),stderr=v.stderr.decode('utf8',errors='replace')[:500])
commands=[['du','-x','-B1','--max-depth=1','/var/log'],['du','-x','-B1','--max-depth=1',profile['stagingRoot']],['docker','system','df','-v'],['journalctl','--disk-usage'],['df','-B1','/','/var/lib/docker']]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,commands))
ids=subprocess.check_output(['docker','ps','-aq']).decode().split()
containers=json.loads(subprocess.check_output(['docker','inspect']+ids)) if ids else []
rows=[]
for c in containers:
 log=c.get('LogPath');lp=Path(log) if log else None
 rows.append(dict(id=c['Id'],name=c['Name'],image=c['Image'],imageName=c['Config']['Image'],status=c['State']['Status'],created=c['Created'],logPath=log,logBytes=lp.stat().st_size if lp and lp.exists() else 0,mounts=[dict(source=m.get('Source'),destination=m.get('Destination'),rw=m.get('RW')) for m in c.get('Mounts',[])]))
images=[json.loads(x) for x in subprocess.check_output(['docker','image','ls','--no-trunc','--format','{{json .}}']).decode().splitlines()]
print(json.dumps(dict(host='172.30.30.58',disk=shutil.disk_usage('/var/lib/docker')._asdict(),commands=results,containers=rows,images=images,dockerDirectories=[str(x) for x in Path('/var/lib/docker').iterdir() if x.is_dir()])))
