"""Bind the live source owner and program policy to one immutable capture config."""
import argparse,copy,datetime,fcntl,hashlib,json,os,pathlib,socket,subprocess,time,urllib.request

ROOT=pathlib.Path('/var/lib/docker/intruoyi-data/spug-intruoyi-57-safe-20261024-v1')
UNIT='spug-intruoyi-source-57-20261105.service'
SOURCE='intruoyi-57-safe-20261024-v1'
LOCK=pathlib.Path('/var/lib/docker/intruoyi-data/prod-spug-backup-20261019/source-locks/source.lock')
EXPECTED_ENGINE='engine-convergence-successor-944d245'
EXPECTED_PACKAGE='e2dda8cf315b58cd93b3b9a505c2ea8c993d1c2c2780de46e163b36cad4369e3'
EXPECTED_CONTROL='159c5cc79397b09e879e25032c796a23d28738644ab97f7c9dcc81dc52b307fb'
EXPECTED_OWNER='b271fae6abca80c7fb86cf080a67810d67ceb520c674690ab06fab6e3de9fe82'
EXPECTED_CAPTURE='202b102d7d6fc42efb21c50d92b095f5de28a794a7a9a57a0237124bfebd0d62'
EXPECTED_POLICY_CAPTURE='dfe01a035725a0f5055a29a4676bbc002e7c3b7cc0f81ede6cfb0ae496a3eecd'


def need(ok,code):
    if not ok:raise ValueError('CAPTURE_POLICY_'+code)


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def pin(path,raw):return dict(path=str(path),bytes=len(raw),sha256=digest(raw))


def derive(control,owner,capture,capture_path,owner_path):
    new_capture=copy.deepcopy(capture)
    new_owner=copy.deepcopy(owner)
    new_control=copy.deepcopy(control)
    need(new_capture.get('schemaVersion')=='minimal-source-capture-config/v1' and
         new_capture.get('sourceConfigRef')==SOURCE and
         new_capture.get('limits',{}).get('dataMaxRows')==50000000,'CAPTURE_CONFIG_INVALID')
    need(new_owner.get('sources',{}).get(SOURCE,{}).get('configurationPath') is not None,
         'SOURCE_OWNER_INVALID')
    policy=new_control.get('sourceProgramPolicies',{}).get(SOURCE)
    need(type(policy) is dict and type(policy.get('captureConfigurationPins')) is dict and
         set(policy['captureConfigurationPins'])=={SOURCE},'PROGRAM_CAPTURE_POLICY_INVALID')
    new_owner['sources'][SOURCE]['configurationPath']=str(capture_path)
    policy['captureConfigurationPins'][SOURCE]=pin(capture_path,canonical(new_capture))
    new_control['sourceConfigurations']={SOURCE:pin(owner_path,canonical(new_owner))}
    projected=copy.deepcopy(new_control)
    projected['sourceConfigurations']=control['sourceConfigurations']
    projected['sourceProgramPolicies']=control['sourceProgramPolicies']
    need(canonical(projected)==canonical(control),'UNEXPECTED_CONTROL_CHANGE')
    return new_control,new_owner,new_capture


def run(args,timeout=30):
    result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    if result.returncode:raise ValueError('CAPTURE_POLICY_COMMAND_FAILED')
    return result.stdout


def service_pid():return int(run(['systemctl','show',UNIT,'-p','MainPID','--value']).strip())


def read_process(pid):
    base=pathlib.Path('/proc')/str(pid)
    argv=[x.decode() for x in (base/'cmdline').read_bytes().split(b'\0') if x]
    env={x.split(b'=',1)[0].decode():x.split(b'=',1)[1].decode() for x in
         (base/'environ').read_bytes().split(b'\0') if b'=' in x}
    return argv,env


def active():
    need(run(['systemctl','is-active',UNIT]).strip()==b'active','SERVICE_INACTIVE')
    pid=service_pid();argv,env=read_process(pid)
    need(len(argv)==6 and argv[1]=='-B' and argv[2].endswith('/control_entry.py') and
         pathlib.Path(argv[2]).parent.name==EXPECTED_ENGINE and argv[3:5]==['serve','--config-pin'],
         'ACTIVE_PROCESS_CHANGED')
    control_pin=json.loads(argv[5]);control_raw=pathlib.Path(control_pin['path']).read_bytes()
    need(pin(control_pin['path'],control_raw)==control_pin and digest(control_raw)==EXPECTED_CONTROL,
         'ACTIVE_CONTROL_CHANGED')
    control=json.loads(control_raw)
    need(set(control.get('sourceConfigurations',{}))=={SOURCE} and
         set(control.get('sourceProgramPolicies',{}))=={SOURCE},'ACTIVE_SOURCE_SET_CHANGED')
    owner_pin=control['sourceConfigurations'][SOURCE];owner_raw=pathlib.Path(owner_pin['path']).read_bytes()
    need(pin(owner_pin['path'],owner_raw)==owner_pin and owner_pin['sha256']==EXPECTED_OWNER,'ACTIVE_OWNER_CHANGED')
    owner=json.loads(owner_raw)
    policy_pin=control['sourceProgramPolicies'][SOURCE]['captureConfigurationPins'][SOURCE]
    need(policy_pin['sha256']==EXPECTED_POLICY_CAPTURE,'ACTIVE_POLICY_CAPTURE_CHANGED')
    old_capture_raw=pathlib.Path(owner['sources'][SOURCE]['configurationPath']).read_bytes()
    need(digest(old_capture_raw)==EXPECTED_CAPTURE,'ACTIVE_CAPTURE_CHANGED')
    capture=json.loads(old_capture_raw)
    need(policy_pin['path']!=owner['sources'][SOURCE]['configurationPath'],'CAPTURE_PIN_ALREADY_ALIGNED')
    engine=pathlib.Path(argv[2]).parent
    manifest=json.loads((engine/'package.json').read_bytes())
    need(manifest.get('packageSha256')==EXPECTED_PACKAGE and len(manifest.get('files',{}))==147,
         'ACTIVE_PACKAGE_CHANGED')
    for name,sha in manifest['files'].items():
        need(digest((engine/name).read_bytes())==sha,'ACTIVE_ENGINE_FILE_CHANGED')
    return pid,argv,env,control_pin,control,owner_pin,owner,policy_pin,capture,engine


def worker_guard(command,cwd):
    if str(ROOT).encode() in command or cwd==ROOT.resolve():
        need(b'control_entry.py' in command,'ACTIVE_SOURCE_WORKER')


def no_workers(pid):
    for entry in pathlib.Path('/proc').iterdir():
        if not entry.name.isdecimal() or int(entry.name)==pid:continue
        try:
            command=(entry/'cmdline').read_bytes();cwd=(entry/'cwd').resolve()
            worker_guard(command,cwd)
        except FileNotFoundError:pass
    need(not pathlib.Path('/var/lib/spug-restore-resources/active.json').exists(),
         'ACTIVE_RESTORE_RESERVATION')


def selections(control,startup=False):
    if startup:
        deadline=time.monotonic()+30
        while True:
            try:
                with socket.create_connection(('127.0.0.1',int(control['listenPort'])),timeout=1):break
            except OSError:
                if time.monotonic()>=deadline:raise ValueError('SOURCE_LISTENER_TIMEOUT')
                time.sleep(.1)
    auth=json.loads(pathlib.Path(control['authCredentialRef']['path']).read_bytes())
    request=urllib.request.Request('http://127.0.0.1:'+str(control['listenPort'])+'/selections',headers=auth['headers'])
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=60) as response:
        need(response.status==200,'SELECTIONS_HTTP');value=json.load(response)
    rows=[item for item in value.get('applications',[]) if item.get('sourceConfigRef')==SOURCE]
    need(len(rows)==1 and rows[0].get('applicationId')==SOURCE and rows[0].get('fullReady') is True,
         'SOURCE_SELECTIONS_NOT_READY')
    return value


def runtime_snapshot():
    ids=run(['/usr/bin/docker','--host','unix:///var/run/docker.sock','ps','-aq','--no-trunc']).decode().split()
    if not ids:return {}
    rows=json.loads(run(['/usr/bin/docker','--host','unix:///var/run/docker.sock','inspect',*ids],120))
    result={}
    for row in rows:
        value={key:row[key] for key in ('Path','Args','HostConfig','Config')}
        value['Mounts']=sorted(row['Mounts'],key=lambda item:item['Destination'])
        result[row['Id']]=digest(canonical(value))
    return result


def protected_mounts():
    return sorted(' '.join(line.split()[1:]) for line in
        pathlib.Path('/proc/self/mountinfo').read_text().splitlines()
        if ' - cifs ' in line or 'intruoyi' in line or '/mnt/nas' in line)


def write_new(path,raw,mode=0o600):
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW
    fd=os.open(path,flags,mode)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(path,pathlib.Path(path).read_bytes())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--validate-only',action='store_true')
    parser.add_argument('--install',action='store_true')
    parser.add_argument('--commit')
    args=parser.parse_args()
    need(args.validate_only != args.install,'MODE_REQUIRED')
    need(not args.install or (type(args.commit) is str and len(args.commit)==40 and
         all(ch in '0123456789abcdef' for ch in args.commit)),'SOURCE_COMMIT_REQUIRED')
    lockfd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW)
    fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    pid,oldargv,oldenv,oldpin,control,ownerpin,owner,policy_pin,capture,engine=active()
    no_workers(pid)
    old_selections=selections(control)
    before=runtime_snapshot();fstab=pin('/etc/fstab',pathlib.Path('/etc/fstab').read_bytes())
    mounts=protected_mounts()
    if args.validate_only:
        need(policy_pin['sha256']==EXPECTED_POLICY_CAPTURE and
             owner['sources'][SOURCE]['configurationPath']!=policy_pin['path'],
             'EXPECTED_POLICY_MISMATCH_NOT_PRESENT')
        print(json.dumps(dict(status='VALIDATE_PASS',pid=pid,engine=str(engine),packageSha256=EXPECTED_PACKAGE,
            controlPin=oldpin,ownerPin=ownerpin,ownerCapturePath=owner['sources'][SOURCE]['configurationPath'],
            ownerCaptureSha256=EXPECTED_CAPTURE,programPolicyCapturePin=policy_pin,
            dataMaxRows=capture['limits']['dataMaxRows'],sourceSelectionsHttp=200,
            allBusinessContainers=sorted(before),protectedMountCount=len(mounts),fstabPin=fstab,
            noWorkers=True,sourceLockHeld=True),separators=(',',':')))
        return
    commit=args.commit
    short=commit[:7]
    config_dir=ROOT/'configuration'/('runtime-policy-successor-'+short)
    dropin=pathlib.Path('/etc/systemd/system')/(UNIT+'.d')/('z'*34+'source-policy-successor-'+short+'.conf')
    need(not config_dir.exists() and not dropin.exists(),'SUCCESSOR_PATH_EXISTS')
    capture_path=config_dir/'capture.json';owner_path=config_dir/'repository-source.json'
    control_path=config_dir/'control-source.json'
    new_control,new_owner,new_capture=derive(control,owner,capture,capture_path,owner_path)
    no_workers(pid)
    assert active()[:7]==(pid,oldargv,oldenv,oldpin,control,ownerpin,owner)
    config_dir.mkdir(mode=0o700)
    activated=False;content=None
    try:
        capture_pin=write_new(capture_path,canonical(new_capture))
        new_owner_pin=write_new(owner_path,canonical(new_owner))
        need(new_owner_pin==new_control['sourceConfigurations'][SOURCE],'NEW_OWNER_PIN_MISMATCH')
        need(capture_pin==new_control['sourceProgramPolicies'][SOURCE]['captureConfigurationPins'][SOURCE],
             'NEW_CAPTURE_POLICY_PIN_MISMATCH')
        control_pin=write_new(control_path,canonical(new_control))
        config_arg=json.dumps(control_pin,sort_keys=True,separators=(',',':'),ensure_ascii=False)
        def quote(value):return '"'+value.replace('\\','\\\\').replace('"','\\"').replace('%','%%')+'"'
        content=('[Service]\nExecStart=\nExecStart='+oldargv[0]+' -B '+str(engine/'control_entry.py')+
            ' serve --config-pin '+quote(config_arg)+'\n').encode()
        dropin.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
        dropin_pin=write_new(dropin,content,0o644);activated=True
        run(['systemctl','daemon-reload']);run(['systemctl','restart',UNIT],120)
        need(run(['systemctl','is-active',UNIT]).strip()==b'active','NEW_SERVICE_INACTIVE')
        newpid=service_pid();newargv,newenv=read_process(newpid)
        need(newpid!=pid and pathlib.Path(newargv[2]).parent==engine and
             json.loads(newargv[5])==control_pin,'NEW_PROCESS_BINDING')
        selections(new_control,startup=True)
        need(runtime_snapshot()==before and pin('/etc/fstab',pathlib.Path('/etc/fstab').read_bytes())==fstab and
             protected_mounts()==mounts,'BUSINESS_OR_STORAGE_CHANGED')
        receipt=dict(schemaVersion='SourceCaptureProgramPolicyRepair/v1',status='PASS',
            observedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),sourceCommit=commit,
            predecessorPid=pid,newPid=newpid,engine=str(engine),packageSha256=EXPECTED_PACKAGE,
            predecessorControlPin=oldpin,newControlPin=control_pin,predecessorOwnerPin=ownerpin,
            newOwnerPin=new_owner_pin,predecessorPolicyCapturePin=policy_pin,newCapturePin=capture_pin,
            dataMaxRows=new_capture['limits']['dataMaxRows'],dropinPin=dropin_pin,
            allBusinessContainersUnchanged=True,protectedMountsUnchanged=True,sourceSelectionsHttp=200)
        write_new(config_dir/'installation.json',canonical(receipt))
        print(json.dumps(receipt,separators=(',',':')))
    except Exception:
        if activated:
            need(dropin.read_bytes()==content,'DROPIN_REPLACED')
            dropin.unlink();run(['systemctl','daemon-reload']);run(['systemctl','restart',UNIT],120)
            need(run(['systemctl','is-active',UNIT]).strip()==b'active','ROLLBACK_SERVICE_INACTIVE')
            rollback_pid=service_pid();rollback_argv,_=read_process(rollback_pid)
            need(str(engine/'control_entry.py') in rollback_argv and json.loads(rollback_argv[5])==oldpin,
                 'ROLLBACK_BINDING')
            selections(control,startup=True)
        raise
    finally:os.close(lockfd)


if __name__=='__main__':main()
