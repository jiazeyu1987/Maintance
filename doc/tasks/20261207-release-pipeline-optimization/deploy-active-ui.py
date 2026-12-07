"""Preserve the served UI origin and deploy only the reviewed pipeline UI delta.

Default mode is read-only in the container. --apply exclusively creates a new
version, tests Nginx, changes its single release-center include, then reloads.
"""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import time
import urllib.request

TASK=Path(__file__).resolve().parent
REPO=TASK.parents[2]
CONTAINER='intruoyi-spug-handoff-20261030-spug-1'
OLD='/var/lib/intruoyi-spug/releases/dbabf7e'
NEW='/var/lib/intruoyi-spug/releases/pipeline-6010429f'
CONF='/etc/nginx/nginx.conf'
COMMIT='6010429f718dd8f3757e4e4de1b74f1cbd4a07ac'
ACTIVE_SHA='764022920321f928ea8b90ad39d5420483e5df1f3f2fb6c3392b94c0bbf68dac'
PRIVATE=Path('C:/SpugHandoff/release/private/release-pipeline-20261207/active-ui')
SPEC=importlib.util.spec_from_file_location('pipeline_installer',TASK/'install-pipeline.py')
installer=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(installer)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def docker(*args,data=None):
    return subprocess.run(['docker',*args],input=data,capture_output=True,check=True,timeout=60).stdout


def read(path):return docker('exec',CONTAINER,'cat',path)


def http_ui():
    request=urllib.request.Request('http://127.0.0.1:18081/release-center/app.js',headers={'Cache-Control':'no-cache'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=30) as response:
        assert response.status==200
        return response.read()


def snapshot():
    config=read(CONF)
    assert config.count(('include '+OLD+'/locations.conf;').encode())==1, 'Active include drifted'
    locations=read(OLD+'/locations.conf')
    assert locations.count(('alias '+OLD+'/ui/;').encode())==1, 'Active alias drifted'
    archive=docker('exec',CONTAINER,'tar','cf','-','-C',OLD,'locations.conf','ui')
    files={};modes={}
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for item in tar.getmembers():
            assert (item.isfile() or item.isdir()) and not item.name.startswith('/') and '..' not in Path(item.name).parts, 'Unsafe active UI archive entry'
            if item.isfile():
                assert item.name not in files
                files[item.name]=tar.extractfile(item).read();modes[item.name]=item.mode
    assert files['locations.conf']==locations and sha(files['ui/app.js'])==ACTIVE_SHA, 'Active UI origin drifted'
    assert http_ui()==files['ui/app.js'], 'Served UI differs from active alias file'
    identity=json.loads(docker('inspect','--format','{{json .Id}}',CONTAINER))
    pins=dict(containerId=identity,configurationSha256=sha(config),
              files={name:sha(raw) for name,raw in sorted(files.items())},modes=modes)
    return config,files,archive,pins


def assert_absent(path):
    docker('exec',CONTAINER,'python3','-c',
           'import os,sys;assert not os.path.lexists(sys.argv[1]), "Candidate directory already exists"',path)


def wait_http(expected):
    deadline=time.monotonic()+15
    while http_ui()!=expected:
        assert time.monotonic()<deadline, 'Reload did not serve expected UI'
        time.sleep(.2)


def write_config(raw,expected_sha):
    # Replace only this config, preserve ownership and permissions, refuse drift.
    code='''import hashlib,os,stat,sys,tempfile
path=sys.argv[1]
assert hashlib.sha256(open(path,'rb').read()).hexdigest()==sys.argv[2], 'Nginx config drifted'
s=os.stat(path)
fd,name=tempfile.mkstemp(prefix='.pipeline-config-',dir=os.path.dirname(path))
try:
 with os.fdopen(fd,'wb') as stream:
  stream.write(sys.stdin.buffer.read());stream.flush();os.fsync(stream.fileno())
 os.chmod(name,stat.S_IMODE(s.st_mode));os.chown(name,s.st_uid,s.st_gid)
 os.replace(name,path)
finally:
 if os.path.exists(name):os.unlink(name)
'''
    docker('exec','-i',CONTAINER,'python3','-c',code,CONF,expected_sha,data=raw)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    assert subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD']).decode().strip()==COMMIT
    assert_absent(NEW)
    config,files,archive,pins=snapshot()
    original_test=(PRIVATE.parent/'ui-original-test.cjs').read_bytes()
    candidate,delivery=installer.compose_ui(REPO,COMMIT,files['ui/app.js'],original_test,expected_sha=ACTIVE_SHA)
    candidate_files=dict(files)
    candidate_files['ui/app.js']=candidate
    candidate_files['locations.conf']=files['locations.conf'].replace(
        ('alias '+OLD+'/ui/;').encode(),('alias '+NEW+'/ui/;').encode(),1)
    newconfig=config.replace(('include '+OLD+'/locations.conf;').encode(),('include '+NEW+'/locations.conf;').encode(),1)
    assert newconfig.replace(('include '+NEW+'/locations.conf;').encode(),('include '+OLD+'/locations.conf;').encode(),1)==config
    plan=dict(status='preflight-passed',commit=COMMIT,container=CONTAINER,originalVersion=OLD,candidateVersion=NEW,
              pins=pins,uiDelivery=delivery,expectedSha256=sha(candidate),candidateConfigurationSha256=sha(newconfig),
              candidateFiles={name:sha(raw) for name,raw in sorted(candidate_files.items())})
    plan_path=TASK/'active-ui-plan.json'
    if not args.apply:
        assert snapshot()[3]==pins, 'Active UI changed during preflight'
        plan_path.write_text(json.dumps(plan,indent=2)+'\n',encoding='utf8')
        print(json.dumps(plan));return
    assert json.loads(plan_path.read_text(encoding='utf8'))==plan, 'Reviewed preflight differs; stop for review'
    PRIVATE.mkdir(exist_ok=False)
    (PRIVATE/'original-nginx.conf').write_bytes(config)
    (PRIVATE/'original-active-ui.tar').write_bytes(archive)
    (PRIVATE/'original-test.cjs').write_bytes(original_test)
    (PRIVATE/'candidate-nginx.conf').write_bytes(newconfig)
    (PRIVATE/'plan.json').write_text(json.dumps(plan,indent=2)+'\n',encoding='utf8')
    assert snapshot()[3]==pins, 'Active UI drifted before staging'
    assert_absent(NEW)
    docker('exec',CONTAINER,'mkdir',NEW)
    # The new immutable version contains every old UI file; only app.js and alias differ.
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w') as tar:
        for name,raw in sorted(candidate_files.items()):
            entry=tarfile.TarInfo(name);entry.size=len(raw);entry.mode=pins['modes'][name]
            tar.addfile(entry,io.BytesIO(raw))
    staged=buffer.getvalue();(PRIVATE/'candidate-ui.tar').write_bytes(staged)
    docker('exec','-i',CONTAINER,'tar','xf','-','-C',NEW,data=staged)
    for name,raw in candidate_files.items():assert read(NEW+'/'+name)==raw, 'Staged UI drifted'
    assert snapshot()[3]==pins, 'Active files drifted before config switch'
    check_path=NEW+'/nginx-check.conf'
    docker('exec','-i',CONTAINER,'python3','-c',
           'import sys;open(sys.argv[1],"xb").write(sys.stdin.buffer.read())',check_path,data=newconfig)
    test=docker('exec',CONTAINER,'nginx','-t','-c',check_path)
    (PRIVATE/'candidate-nginx-test.log').write_bytes(test)
    assert snapshot()[3]==pins, 'Active files drifted after config validation'
    try:
        write_config(newconfig,sha(config))
        assert read(CONF)==newconfig
        docker('exec',CONTAINER,'nginx','-t')
        docker('exec',CONTAINER,'nginx','-s','reload')
        # Nginx reload is asynchronous; bounded retries inspect only the HTTP read.
        wait_http(candidate)
        assert read(CONF)==newconfig
        for name,raw in files.items():assert read(OLD+'/'+name)==raw, 'Original UI changed'
        for name,raw in candidate_files.items():assert read(NEW+'/'+name)==raw, 'Candidate UI changed'
    except BaseException:
        # A subprocess timeout may follow a successful atomic write. Inspect
        # exact bytes; never overwrite a third party's concurrent config.
        current=read(CONF)
        assert current in (config,newconfig), 'Concurrent Nginx config change; preserve and stop'
        if current==newconfig:
            write_config(config,sha(newconfig))
            docker('exec',CONTAINER,'nginx','-t')
            docker('exec',CONTAINER,'nginx','-s','reload')
            wait_http(files['ui/app.js'])
            (PRIVATE/'rollback.json').write_text(json.dumps(dict(configurationRestored=read(CONF)==config,
                activeUiRestored=True))+'\n',encoding='utf8')
        raise
    receipt=dict(plan,status='deployed',configurationSwitched=True,nginxTestPassed=True,
                 reloadOnly=True,originalFilesPreserved=True,activeUiHttpVerified=True)
    (TASK/'active-ui-deployment.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    print(json.dumps(receipt))


if __name__=='__main__':main()
