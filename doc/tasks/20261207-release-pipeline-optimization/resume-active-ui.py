"""Resume the existing UI candidate with master/worker generation evidence.

No candidate recreation, container restart, or bridge changes. A dry run reads
only; --apply switches the verified include and signals the identified master.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import time
import urllib.request

TASK=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('active_ui',TASK/'deploy-active-ui.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)


def observation():
    code=r'''from pathlib import Path
import json,hashlib,urllib.request
pid=Path('/run/nginx.pid').read_text().strip()
p=Path('/proc')/pid
def ident(q):
 return {'pid':int(q.name),'startTime':q.joinpath('stat').read_text().split(') ',1)[1].split()[19]}
master=ident(p)
master['argv']=p.joinpath('cmdline').read_bytes().replace(b'\0',b' ').decode()
assert master['argv'].startswith('nginx: master process nginx -g daemon off;')
workers=[]
for child in p.joinpath('task',pid,'children').read_text().split():
 q=Path('/proc')/child
 try:
  if q.joinpath('cmdline').read_bytes().startswith(b'nginx: worker process'):workers.append(ident(q))
 except FileNotFoundError:pass
with urllib.request.urlopen('http://127.0.0.1/release-center/app.js',timeout=5) as response:
 served=hashlib.sha256(response.read()).hexdigest()
log=Path('/var/log/nginx/error.log')
print(json.dumps({'master':master,'workers':workers,'containerHttpSha256':served,'errorLogSize':log.stat().st_size}))
'''
    value=json.loads(d.docker('exec',d.CONTAINER,'python3','-c',code))
    value['hostHttpSha256']=d.sha(d.http_ui())
    return value


def hup(master,configuration_sha):
    code=r'''from pathlib import Path
import os,sys,signal,json,hashlib
expected=json.loads(sys.argv[1]);p=Path('/proc')/str(expected['pid'])
assert Path('/run/nginx.pid').read_text().strip()==str(expected['pid'])
assert p.joinpath('stat').read_text().split(') ',1)[1].split()[19]==expected['startTime']
assert p.joinpath('cmdline').read_bytes().replace(b'\0',b' ').decode()==expected['argv']
assert hashlib.sha256(Path('/etc/nginx/nginx.conf').read_bytes()).hexdigest()==sys.argv[2]
os.kill(expected['pid'],signal.SIGHUP)
'''
    d.docker('exec',d.CONTAINER,'python3','-c',code,json.dumps(master),configuration_sha)


def sanitized_errors(offset):
    code=r'''from pathlib import Path
import json,sys,re
with Path('/var/log/nginx/error.log').open('rb') as stream:
 stream.seek(int(sys.argv[1]));raw=stream.read(1000000).decode('utf8',errors='replace')
lines=[]
for line in raw.splitlines():
 if any(k in line for k in ('[emerg]','[alert]','[crit]','[error]')):
  line=line.split(', client:')[0].split(', request:')[0]
  lines.append(re.sub(r'https?://\S+','[URL]',line)[:800])
print(json.dumps(lines))
'''
    return json.loads(d.docker('exec',d.CONTAINER,'python3','-c',code,str(offset)))


def wait_generation(before,expected,events,output):
    initial={(w['pid'],w['startTime']) for w in before['workers']}
    deadline=time.monotonic()+90
    while True:
        current=observation()
        assert current['master']==before['master'], 'Nginx master identity changed'
        current['newWorkerGeneration']=bool({(w['pid'],w['startTime']) for w in current['workers']}-initial)
        current['observedAt']=time.time()
        events.append(current)
        output.write_text(json.dumps(events,indent=2)+'\n',encoding='utf8')
        if current['newWorkerGeneration'] and current['hostHttpSha256']==current['containerHttpSha256']==expected:return current
        assert time.monotonic()<deadline, 'Master reload did not yield a new worker generation serving candidate within 90 seconds'
        time.sleep(1)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    plan=json.loads((TASK/'active-ui-plan.json').read_text(encoding='utf8'))
    assert plan==json.loads((d.PRIVATE/'plan.json').read_text(encoding='utf8'))
    assert plan['commit']==d.COMMIT and plan['candidateVersion']==d.NEW
    config,files,_,pins=d.snapshot()
    assert pins==plan['pins'], 'Original active files drifted'
    assert config==(d.PRIVATE/'original-nginx.conf').read_bytes()
    newconfig=(d.PRIVATE/'candidate-nginx.conf').read_bytes()
    assert d.sha(newconfig)==plan['candidateConfigurationSha256']
    for name,pin in plan['candidateFiles'].items():assert d.sha(d.read(d.NEW+'/'+name))==pin, 'Candidate drifted'
    before=observation()
    assert before['containerHttpSha256']==before['hostHttpSha256']==d.ACTIVE_SHA
    evidence=dict(status='preflight-passed',commit=d.COMMIT,master=before['master'],
                  workers=before['workers'],expectedSha256=plan['expectedSha256'],
                  candidateVersion=d.NEW,sourcePinsVerified=True,restart=False)
    receipt_path=TASK/'active-ui-resume-plan.json'
    if not args.apply:
        receipt_path.write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf8')
        print(json.dumps(evidence));return
    reviewed=json.loads(receipt_path.read_text(encoding='utf8'))
    assert reviewed==evidence, 'Reviewed master/worker generation changed; rerun read-only preflight'
    attempt=d.PRIVATE/'resume-master-hup'
    attempt.mkdir(exist_ok=False)
    (attempt/'preflight.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf8')
    events=[]
    try:
        assert d.snapshot()[3]==pins
        d.write_config(newconfig,d.sha(config))
        tested=d.docker('exec',d.CONTAINER,'nginx','-T')
        assert ('# configuration file '+d.NEW+'/locations.conf:').encode() in tested
        assert ('alias '+d.NEW+'/ui/;').encode() in tested
        assert ('# configuration file '+d.OLD+'/locations.conf:').encode() not in tested
        (attempt/'loaded-config-summary.json').write_text(json.dumps(dict(
            sha256=d.sha(tested),candidateInclude=True,candidateAlias=True))+'\n',encoding='utf8')
        hup(before['master'],d.sha(newconfig))
        final=wait_generation(before,plan['expectedSha256'],events,attempt/'observations.json')
        errors=sanitized_errors(before['errorLogSize'])
        (attempt/'nginx-errors.json').write_text(json.dumps(errors,indent=2)+'\n',encoding='utf8')
        assert not errors, 'Nginx emitted errors during reload; inspect redacted error evidence'
        assert d.read(d.CONF)==newconfig
        for name,pin in pins['files'].items():assert d.sha(d.read(d.OLD+'/'+name))==pin
        for name,pin in plan['candidateFiles'].items():assert d.sha(d.read(d.NEW+'/'+name))==pin
    except BaseException:
        (attempt/'nginx-errors.json').write_text(json.dumps(sanitized_errors(before['errorLogSize']),indent=2)+'\n',encoding='utf8')
        current=d.read(d.CONF)
        assert current in (config,newconfig), 'Concurrent config change; preserve and stop'
        if current==newconfig:
            rollback_before=observation()
            d.write_config(config,d.sha(newconfig))
            d.docker('exec',d.CONTAINER,'nginx','-t')
            hup(before['master'],d.sha(config))
            rollback_final=wait_generation(rollback_before,d.ACTIVE_SHA,[],attempt/'rollback-observations.json')
            (attempt/'rollback.json').write_text(json.dumps(dict(configurationRestored=d.read(d.CONF)==config,
                originalUiVerified=True,workers=rollback_final['workers']))+'\n',encoding='utf8')
        raise
    receipt=dict(plan,status='deployed',configurationSwitched=True,nginxTestPassed=True,reloadOnly=True,
        originalFilesPreserved=True,activeUiHttpVerified=True,masterIdentity=before['master'],
        finalWorkers=final['workers'],reloadMethod='identity-verified-master-SIGHUP',nginxErrors=[])
    (TASK/'active-ui-deployment.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(status='deployed',expectedSha256=plan['expectedSha256'],master=before['master'],newWorkers=len(final['workers']))))


if __name__=='__main__':main()
