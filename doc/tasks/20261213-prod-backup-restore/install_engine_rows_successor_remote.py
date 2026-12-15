"""Remote transaction for the single, pinned .57 source-control successor.

Sent as Python -c source with the immutable candidate package on stdin. It
keeps all old engine/configuration generations and changes only its own systemd
drop-in. No business-container, NAS, or database writes are performed.
"""
import argparse,base64,copy,datetime,errno,fcntl,hashlib,io,json,os,pathlib,re,socket,stat,subprocess,sys,tarfile,time,urllib.request

ROOT=pathlib.Path('/var/lib/docker/intruoyi-data/spug-intruoyi-57-safe-20261024-v1')
UNIT='spug-intruoyi-source-57-20261105.service'
SOURCE='intruoyi-57-safe-20261024-v1'
OLD_ENGINE=ROOT/'engine-convergence-successor-944d245'
LOCK=pathlib.Path('/var/lib/docker/intruoyi-data/prod-spug-backup-20261019/source-locks/source.lock')
EXPECTED_OLD_PACKAGE='e2dda8cf315b58cd93b3b9a505c2ea8c993d1c2c2780de46e163b36cad4369e3'
EXPECTED_OLD_CONFIG='26e7987b6267331df44141ea436f9d52f797f1a34adacf3e6e25f410dc38f6db'
EXPECTED_OLD_OWNER='d1fe0ef95bbe2607c730f3f7f75a11a460875bbdfa371436837ef57df0a20d83'
EXPECTED_OLD_CAPTURE='202b102d7d6fc42efb21c50d92b095f5de28a794a7a9a57a0237124bfebd0d62'
EXPECTED_NEW_COMMIT=None
MODULES=tuple(sorted(('formal/formal_data_evidence.py','formal/minimal_capture_support.py',
 'formal/formal_source_migration_ledger.py','common/repository_minimal.py',
 'common/repository_native_readback.py')))
DELTA_MODULES=tuple(sorted(('common/repository_minimal.py','common/repository_native_readback.py')))
MODULE_TRANSFORMS={
 'common/repository_minimal.py':(
  (b'connection_id, originals = reader.verify(str(target), tree, material)\n',
   b'connection_id, originals = reader.verify(str(target), tree, material, payload_content=False)\n'),),
 'common/repository_native_readback.py':(
  (b'def verify(self, archive, expected, material=None):',
   b'def verify(self, archive, expected, material=None, *, payload_content=True):'),
  (b"        before = self.tree(str(archive))\n        require(set(before) == set(expected), 'REPOSITORY_INDEPENDENT_PAYLOAD_SET_MISMATCH')\n",
   b"        before = self.tree(str(archive)) if payload_content else None\n"
   b"        if payload_content:\n"
   b"            require(set(before) == set(expected), 'REPOSITORY_INDEPENDENT_PAYLOAD_SET_MISMATCH')\n"),
  (b"            if marker == 'directory':\n                require(before[name] == marker, 'REPOSITORY_SMB_TYPE_CHANGED')\n                continue\n",
   b"            if marker == 'directory':\n"
   b"                if payload_content:\n"
   b"                    require(before[name] == marker, 'REPOSITORY_SMB_TYPE_CHANGED')\n"
   b"                continue\n"),
  (b"            reference, copy = self.read(str(target), expected_pin, retain=keep)\n",
   b"            if payload_content or keep:\n"
   b"                reference, copy = self.read(str(target), expected_pin, retain=keep)\n"
   b"            else:\n"
   b"                reference, copy = expected_pin, None\n"),
  (b"        require(self.tree(str(archive)) == before, 'REPOSITORY_SMB_TREE_CHANGED')\n",
   b"        if payload_content:\n"
   b"            require(self.tree(str(archive)) == before, 'REPOSITORY_SMB_TREE_CHANGED')\n"))}

def need(ok,code):
 if not ok:raise ValueError('ENGINE_SUCCESSOR_'+code)
def configure_successor(commit):
 global EXPECTED_NEW_COMMIT,NEW_ENGINE,CONFIG_DIR,DROPIN
 need(type(commit) is str and re.fullmatch('[0-9a-f]{40}',commit),'COMMIT_INVALID')
 EXPECTED_NEW_COMMIT=commit;short=commit[:7]
 NEW_ENGINE=ROOT/('engine-convergence-successor-'+short)
 CONFIG_DIR=ROOT/('configuration/runtime-successor-'+short)
 DROPIN=pathlib.Path('/etc/systemd/system')/(UNIT+'.d')/successor_dropin_name(short)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def pin(path,raw):return {'path':str(path),'bytes':len(raw),'sha256':digest(raw)}
def process_binding_failure(argv,expected_argv,expected_pin,expected_config_raw):
 if len(argv)!=len(expected_argv):return 'NEW_PROCESS_ARGV_LENGTH'
 for index,code in enumerate(('NEW_PROCESS_INTERPRETER','NEW_PROCESS_PYTHON_FLAG','NEW_PROCESS_ENTRY',
  'NEW_PROCESS_MODE','NEW_PROCESS_CONFIG_FLAG')):
  if argv[index]!=expected_argv[index]:return code
 try:actual_pin=json.loads(argv[5])
 except (IndexError,TypeError,ValueError):return 'NEW_PROCESS_CONFIG_JSON'
 if actual_pin!=expected_pin:return 'NEW_PROCESS_CONFIG_PIN_OBJECT'
 if argv[5]!=expected_argv[5]:return 'NEW_PROCESS_CONFIG_ARGUMENT'
 try:actual_config=pathlib.Path(expected_pin['path']).read_bytes()
 except (KeyError,OSError,TypeError):return 'NEW_PROCESS_CONFIG_FILE_MISSING'
 if actual_config!=expected_config_raw:return 'NEW_PROCESS_CONFIG_FILE_CONTENT'
 if pin(expected_pin['path'],actual_config)!=expected_pin:return 'NEW_PROCESS_CONFIG_FILE_PIN'
 return None
def interpreter_pin_failure(argv,python_pin):
 if type(python_pin) is not dict or type(python_pin.get('path')) is not str:return 'ACTIVE_INTERPRETER_PIN_INVALID'
 if not argv or argv[0]!=python_pin['path']:return 'ACTIVE_INTERPRETER_PIN_MISMATCH'
 return None
def systemd_quote(value):
 if type(value) is not str or '\n' in value or '\r' in value:raise ValueError('SYSTEMD_ARGUMENT_MULTILINE')
 return '"'+value.replace('\\','\\\\').replace('"','\\"').replace('%','%%')+'"'
def successor_dropin_name(short):return 'z'*35+'source-successor-'+short+'.conf'
def run(args,timeout=60,env=None):
 p=subprocess.run(args,capture_output=True,timeout=timeout,env=env)
 need(p.returncode==0,'COMMAND_FAILED_'+args[1] if len(args)>1 else 'COMMAND_FAILED')
 return p.stdout
def atomic_new(path,raw,mode=0o600):
 need(path.is_absolute() and path.resolve(strict=False)==path,'PATH_ALIAS')
 for parent in path.parents:need(not parent.is_symlink(),'PARENT_ALIAS')
 fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,mode)
 identity=os.fstat(fd)
 try:
  with os.fdopen(fd,'wb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
  need(path.read_bytes()==raw,'READBACK')
 except Exception:
  try:
   current=path.lstat()
   if current.st_dev==identity.st_dev and current.st_ino==identity.st_ino and stat.S_ISREG(current.st_mode):path.unlink()
  except FileNotFoundError:pass
  raise
 return pin(path,raw)
def cleanup_tree(path):
 need(path.is_absolute() and path.resolve(strict=True)==path and not path.is_symlink(),'CLEANUP_PATH_ALIAS')
 for entry in os.scandir(path):
  child=pathlib.Path(entry.path);mode=entry.stat(follow_symlinks=False).st_mode
  if stat.S_ISDIR(mode):cleanup_tree(child)
  elif stat.S_ISREG(mode):child.unlink()
  else:need(False,'CLEANUP_MEMBER_TYPE')
 path.rmdir()
def clean_abandoned_staging(engine,config,expected_files,expected_config,old_entry,old_active,actual_entry):
 need(old_active and actual_entry==old_entry,'ABANDONED_GENERATION_OWNER_CHANGED')
 if engine.exists():
  need(engine.is_dir() and not engine.is_symlink(),'ABANDONED_ENGINE_TYPE')
  found={}
  for path in engine.rglob('*'):
   need(not path.is_symlink(),'ABANDONED_ENGINE_LINK')
   if path.is_file():found[path.relative_to(engine).as_posix()]=path.read_bytes()
  need(found==expected_files,'ABANDONED_ENGINE_MISMATCH')
 if config.exists():
  need(config.is_dir() and not config.is_symlink(),'ABANDONED_CONFIG_TYPE')
  found={path.relative_to(config).as_posix():path.read_bytes() for path in config.iterdir() if path.is_file() and not path.is_symlink()}
  need(found==expected_config,'ABANDONED_CONFIG_MISMATCH')
 if engine.exists():cleanup_tree(engine)
 if config.exists():cleanup_tree(config)
def package(raw):
 need(0<len(raw)<=32*1024*1024,'PACKAGE_SIZE')
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as a:
  members=a.getmembers();names=[m.name for m in members]
  need(len(names)==148 and len(set(names))==148 and 'package.json' in names,'PACKAGE_MEMBERS')
  files={}
  for m in members:
   q=pathlib.PurePosixPath(m.name)
   need(m.isfile() and not q.is_absolute() and '..' not in q.parts and str(q)==m.name and
    not any(x in m.name for x in ('\\',':','\x00')) and 0<m.size<=16*1024*1024,'PACKAGE_PATH')
   files[m.name]=a.extractfile(m).read()
 manifest=json.loads(files.pop('package.json'))
 hashes={n:digest(b) for n,b in files.items()}
 need(manifest.get('files')==hashes and digest(canonical(hashes))==manifest.get('packageSha256'),'PACKAGE_HASH')
 need(manifest.get('variant')=='standard' and manifest.get('fileVerification') is True and
  manifest.get('payloadContentVerification') is True,'STANDARD_REQUIRED')
 need(manifest.get('successorCommit')==EXPECTED_NEW_COMMIT and manifest.get('predecessorPackageSha256')==EXPECTED_OLD_PACKAGE and
  manifest.get('changedFiles')==list(MODULES) and len(files)==147,'SUCCESSOR_LINEAGE')
 for n,b in files.items():compile(b,n,'exec')
 return files,manifest
def verify_successor_contents(old_files,new_files):
 need(set(old_files)==set(new_files),'PREDECESSOR_FILE_SET_CHANGED')
 need(len(old_files)==147,'PREDECESSOR_FILE_COUNT')
 for name,old_data in old_files.items():
  if name not in DELTA_MODULES:
   need(new_files[name]==old_data,'UNRELATED_FILE_CHANGED')
   continue
  expected=old_data
  for before,after in MODULE_TRANSFORMS[name]:
   need(expected.count(before)==1,'ROW_LIMIT_CONTEXT_'+name.replace('/','_'))
   expected=expected.replace(before,after)
  need(new_files[name]==expected,'UNEXPECTED_MODULE_CONTENT_'+name.replace('/','_'))
 return True
def runtime_snapshot():
 ids=run(['/usr/bin/docker','--host','unix:///var/run/docker.sock','ps','-aq','--no-trunc']).decode().split()
 if not ids:return {}
 rows=json.loads(run(['/usr/bin/docker','--host','unix:///var/run/docker.sock','inspect',*ids],timeout=120))
 def canon(v):return canonical(v)
 return {r['Id']:digest(canon(dict({k:r[k] for k in ('Path','Args','HostConfig','Config')},
  Mounts=sorted(r['Mounts'],key=lambda m:m['Destination'])))) for r in rows}
def protected_mounts():
 return sorted(' '.join(x.split()[1:]) for x in pathlib.Path('/proc/self/mountinfo').read_text().splitlines() if ' - cifs ' in x or 'intruoyi' in x or '/mnt/nas' in x)
def service_pid():return int(run(['systemctl','show',UNIT,'-p','MainPID','--value']).strip())
def process(pid):
 p=pathlib.Path('/proc')/str(pid);argv=[x.decode() for x in (p/'cmdline').read_bytes().split(b'\0') if x]
 env={x.split(b'=',1)[0].decode():x.split(b'=',1)[1].decode() for x in (p/'environ').read_bytes().split(b'\0') if b'=' in x}
 return argv,env
def active_config():
 pid=service_pid();argv,env=process(pid)
 need(len(argv)==6 and argv[1]=='-B' and argv[2]==str(OLD_ENGINE/'control_entry.py') and argv[3:5]==['serve','--config-pin'],'ACTIVE_CONTROL_CHANGED')
 cp=json.loads(argv[5]);raw=pathlib.Path(cp['path']).read_bytes()
 need(pin(cp['path'],raw)==cp and digest(raw)==EXPECTED_OLD_CONFIG,'ACTIVE_CONFIG_CHANGED')
 cfg=json.loads(raw);need(cfg.get('schemaVersion')=='SmallAppExecutionServiceConfig/v2' and cfg.get('engineSelectionRef')=='common-engine-minimal-unified-20261015-r1','CONTROL_SCHEMA_CHANGED')
 interpreter_failure=interpreter_pin_failure(argv,cfg.get('pythonPin'))
 need(interpreter_failure is None,interpreter_failure or 'ACTIVE_INTERPRETER_PIN_INVALID')
 need(set(cfg.get('sourceConfigurations',{}))=={SOURCE},'SOURCE_SET_CHANGED')
 op=cfg['sourceConfigurations'][SOURCE];owner_raw=pathlib.Path(op['path']).read_bytes()
 need(pin(op['path'],owner_raw)==op and op['sha256']==EXPECTED_OLD_OWNER,'OWNER_PIN_CHANGED');owner=json.loads(owner_raw)
 source=owner.get('sources',{}).get(SOURCE)
 need(type(source) is dict and type(source.get('configurationPath')) is str,'SOURCE_CAPTURE_PATH_REQUIRED')
 capture_path=pathlib.Path(source['configurationPath'])
 capture_raw=capture_path.read_bytes();capture_pin=pin(capture_path,capture_raw)
 need(capture_pin['sha256']==EXPECTED_OLD_CAPTURE,'SOURCE_CAPTURE_CHANGED')
 capture=json.loads(capture_raw)
 need(capture.get('schemaVersion')=='minimal-source-capture-config/v1' and
  capture.get('sourceConfigRef')==SOURCE and type(capture.get('limits')) is dict and
  capture['limits'].get('dataMaxRows')==50000000,'SOURCE_CAPTURE_SCHEMA_CHANGED')
 policy=cfg.get('sourceProgramPolicies',{}).get(SOURCE,{}).get('captureConfigurationPins',{}).get(SOURCE)
 need(policy==capture_pin,'SOURCE_CAPTURE_POLICY_CHANGED')
 oldm=pathlib.Path(OLD_ENGINE/'package.json').read_bytes();old=json.loads(oldm)
 need(old.get('packageSha256')==EXPECTED_OLD_PACKAGE and len(old.get('files',{}))==147,'PREDECESSOR_CHANGED')
 need(digest(canonical(old['files']))==EXPECTED_OLD_PACKAGE,'PREDECESSOR_MANIFEST')
 old_files={}
 for name,sha in old['files'].items():
  data=(OLD_ENGINE/name).read_bytes();need(digest(data)==sha,'PREDECESSOR_FILE_CHANGED');old_files[name]=data
  if name.endswith('.py'):compile(data,name,'exec')
 return pid,argv,env,cp,cfg,op,owner_raw,owner,old,capture_raw,capture,capture_pin,old_files
def assert_active_unchanged(expected):
 need(run(['systemctl','is-active',UNIT]).strip()==b'active','SERVICE_NOT_ACTIVE')
 need(active_config()==expected,'ACTIVE_GENERATION_CHANGED')
def is_source_worker_process(pid,control_pid,installer_pid,command,cwd):
 if pid==control_pid or pid==installer_pid:return False
 return str(ROOT).encode() in command or cwd==ROOT.resolve()
def assert_no_source_workers(processes,control_pid,installer_pid):
 for pid,command,cwd in processes:
  if is_source_worker_process(pid,control_pid,installer_pid,command,cwd):need(False,'ACTIVE_SOURCE_WORKER')
def no_workers(control_pid):
 installer_pid=os.getpid()
 processes=[]
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdecimal():continue
  try:
   pid=int(p.name)
   cmd=(p/'cmdline').read_bytes()
   cwd=(p/'cwd').resolve()
   processes.append((pid,cmd,cwd))
  except FileNotFoundError:pass
 assert_no_source_workers(processes,control_pid,installer_pid)
 reservation=pathlib.Path('/var/lib/spug-restore-resources/active.json')
 need(not reservation.exists(),'ACTIVE_RESTORE_RESERVATION')
def wait_listener(port,seconds=30):
 deadline=time.monotonic()+seconds
 while True:
  try:
   with socket.create_connection(('127.0.0.1',port),timeout=min(1,max(0.01,deadline-time.monotonic()))):return
  except ConnectionRefusedError:
   remaining=deadline-time.monotonic()
   if remaining<=0:raise
   time.sleep(min(0.1,remaining))
def request_selections(cfg,startup=False):
 if startup:wait_listener(int(cfg['listenPort']))
 auth=json.loads(pathlib.Path(cfg['authCredentialRef']['path']).read_bytes());headers=auth['headers']
 url='http://127.0.0.1:'+str(cfg['listenPort'])+'/selections'
 opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
 with opener.open(urllib.request.Request(url,headers=headers),timeout=90) as r:
  need(r.status==200,'SELECTIONS_HTTP');v=json.load(r)
 rows=[x for x in v.get('applications',[]) if x.get('sourceConfigRef')==SOURCE]
 need(len(rows)==1 and rows[0].get('applicationId')==SOURCE,'SOURCE_SELECTION_MISSING')
 row=rows[0]
 need(row.get('fullReady') is True and row.get('fullErrorCode') is None and
  row.get('historyErrorCode') is None,'SOURCE_NOT_READY')
 need(isinstance(row.get('parentChainRefs'),list) and isinstance(row.get('recoveryPointRefs'),list) and
  len(row['parentChainRefs'])>0 and len(row['recoveryPointRefs'])>0,'SOURCE_HISTORY_UNVERIFIED')
 return v
def move(value,old,new,files,directories):
 if type(value) is str and value.startswith(old+'/'):
  rel=value[len(old)+1:];need(rel in files or rel in directories,'UNKNOWN_ENGINE_REFERENCE');return new+'/'+rel
 if type(value) is list:return [move(x,old,new,files,directories) for x in value]
 if type(value) is dict:
  result={k:move(v,old,new,files,directories) for k,v in value.items()}
  if set(value)=={'path','bytes','sha256'} and result['path']!=value['path']:
   rel=value['path'][len(old)+1:];need(rel in files and pin(value['path'],files[rel])==value,'PROGRAM_PIN_CHANGED')
   result=pin(result['path'],files[rel])
  return result
 return value

encoded=sys.stdin.buffer.readline(48*1024*1024)
parser=argparse.ArgumentParser()
parser.add_argument('--source-commit',required=True)
parser.add_argument('--validate-package-only',action='store_true')
args=parser.parse_args()
configure_successor(args.source_commit)
need(encoded.endswith(b'\n') and not sys.stdin.buffer.read(1),'PACKAGE_INPUT')
raw=base64.b64decode(encoded.strip(),validate=True);new_files,new_manifest=package(raw)
if args.validate_package_only:
 active=active_config()
 pid,argv,env,cp,cfg,op,owner_raw,owner,old,capture_raw,capture,capture_pin,old_files=active
 need(run(['systemctl','is-active',UNIT]).strip()==b'active','SERVICE_NOT_ACTIVE')
 verify_successor_contents(old_files,new_files)
 need(service_pid()==pid,'ACTIVE_GENERATION_CHANGED')
 print(json.dumps({'status':'PASS','packageSha256':digest(raw),'manifestSha256':new_manifest['packageSha256'],
  'fileCount':len(new_files),'changedFiles':new_manifest['changedFiles'],'successorCommit':new_manifest['successorCommit'],
  'activePid':pid,'activePackageSha256':old['packageSha256'],'controlPin':cp,'ownerPin':op,'capturePin':capture_pin},separators=(',',':')))
 raise SystemExit(0)
lockfd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW);fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
active=active_config()
pid,oldargv,oldenv,oldcp,cfg,ownerpin,owner_raw,owner,oldmanifest,capture_raw,capture,old_capture_pin,old_files=active
old_control_raw=pathlib.Path(oldcp['path']).read_bytes()
need(pin(oldcp['path'],old_control_raw)==oldcp,'OLD_CONTROL_PIN_CHANGED')
verify_successor_contents(old_files,new_files)
no_workers(pid)
need(not DROPIN.exists(),'SUCCESSOR_DROPIN_EXISTS')
need(run(['systemctl','is-active',UNIT]).strip()==b'active','SERVICE_NOT_ACTIVE')
old_selections=request_selections(cfg)
before=runtime_snapshot();fstab=pin('/etc/fstab',pathlib.Path('/etc/fstab').read_bytes());mounts=protected_mounts()
need(all(digest(new_files[name])!=oldmanifest['files'][name] for name in DELTA_MODULES),'NO_SEMANTIC_CHANGE')
directories={str(x) for n in new_files for x in pathlib.PurePosixPath(n).parents if str(x)!='.'}
new_owner=move(owner,str(OLD_ENGINE),str(NEW_ENGINE),new_files,directories)
new_capture=copy.deepcopy(capture)
new_capture['limits']['dataMaxRows']=50000000
capture_path=CONFIG_DIR/'capture.json'
new_owner['sources'][SOURCE]['configurationPath']=str(capture_path)
# Rebind only the active source owner, runtime program pins, and engine import
# path. Restore target registrations and all unrelated service settings stay
# byte-for-byte equivalent as JSON values.
new_cfg=json.loads(json.dumps(cfg))
new_cfg['programPins']=move(cfg['programPins'],str(OLD_ENGINE),str(NEW_ENGINE),new_files,directories)
new_env_paths=[]
for entry in cfg['environment']['PYTHONPATH'].split(':'):
 if entry.startswith(str(OLD_ENGINE)+'/'):
  relative=entry[len(str(OLD_ENGINE))+1:];need(relative in directories,'UNKNOWN_PYTHONPATH_ENGINE_REFERENCE')
  entry=str(NEW_ENGINE)+'/'+relative
 else:need(not entry.startswith(str(OLD_ENGINE)),'UNKNOWN_OLD_ENGINE_REFERENCE')
 new_env_paths.append(entry)
new_cfg['environment']['PYTHONPATH']=':'.join(new_env_paths)
new_cfg['sourceConfigurations']={SOURCE:None} # filled after the new owner file is pinned
program_policy=new_cfg.get('sourceProgramPolicies',{}).get(SOURCE)
need(type(program_policy) is dict and type(program_policy.get('captureConfigurationPins')) is dict and
 set(program_policy['captureConfigurationPins'])=={SOURCE},'SOURCE_PROGRAM_CAPTURE_SCOPE')
program_policy['captureConfigurationPins'][SOURCE]=pin(capture_path,canonical(new_capture))
projection=json.loads(json.dumps(new_cfg));projection['programPins']=cfg['programPins']
projection['environment']['PYTHONPATH']=cfg['environment']['PYTHONPATH']
projection['sourceConfigurations']=cfg['sourceConfigurations']
projection['sourceProgramPolicies']=cfg['sourceProgramPolicies']
need(canonical(projection)==canonical(cfg),'UNEXPECTED_CONTROL_CONFIG_CHANGE')
owner_path=CONFIG_DIR/'repository-source.json';control_path=CONFIG_DIR/'control-source.json'
prospective_owner_pin=pin(owner_path,canonical(new_owner))
new_cfg['sourceConfigurations']={SOURCE:prospective_owner_pin}
expected_config={'capture.json':canonical(new_capture),'repository-source.json':canonical(new_owner),'control-source.json':canonical(new_cfg)}
expected_engine=dict(new_files);expected_engine['package.json']=canonical(new_manifest)+b'\n'
assert_active_unchanged(active)
no_workers(pid)
clean_abandoned_staging(NEW_ENGINE,CONFIG_DIR,expected_engine,expected_config,str(OLD_ENGINE/'control_entry.py'),True,oldargv[2])
created_engine=False;created_config=False;activated=False
try:
 assert_active_unchanged(active)
 no_workers(pid)
 CONFIG_DIR.mkdir(mode=0o700)
 created_config=True
 NEW_ENGINE.mkdir(mode=0o700);created_engine=True
 for name,data in sorted(new_files.items()):
  target=NEW_ENGINE/name;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True);atomic_new(target,data)
 atomic_new(NEW_ENGINE/'package.json',canonical(new_manifest)+b'\n')
 new_capture_raw=canonical(new_capture);new_capture_pin=atomic_new(capture_path,new_capture_raw)
 new_owner_raw=canonical(new_owner);new_owner_pin=atomic_new(owner_path,new_owner_raw)
 new_cfg['sourceConfigurations']={SOURCE:new_owner_pin}
 new_control_raw=canonical(new_cfg);new_control_pin=atomic_new(control_path,new_control_raw)
 new_env=dict(os.environ);new_env.update(new_cfg['environment']);new_env['PYTHONDONTWRITEBYTECODE']='1'
 for role in ('control','repository','recovery'):
  result=run([cfg['pythonPin']['path'],'-B',str(NEW_ENGINE/(role+'_entry.py')),'--check-imports'],timeout=45,env=new_env)
  need(json.loads(result).get('role')==role,'ENTRY_IMPORT_'+role)
 for name,sha in new_manifest['files'].items():need(digest((NEW_ENGINE/name).read_bytes())==sha,'STAGED_FILE_CHANGED')
 unitdir=DROPIN.parent;unitdir.mkdir(mode=0o755,parents=True,exist_ok=True)
 config_arg=json.dumps(new_control_pin,sort_keys=True,separators=(',',':'),ensure_ascii=False)
 envpath=new_env['PYTHONPATH']
 content=('[Service]\nEnvironment='+systemd_quote('PYTHONPATH='+envpath)+'\nExecStart=\nExecStart='+
  oldargv[0]+' -B '+str(NEW_ENGINE/'control_entry.py')+' serve --config-pin '+systemd_quote(config_arg)+'\n').encode()
 atomic_new(DROPIN,content,0o644);activated=True
 run(['systemctl','daemon-reload']);run(['systemctl','restart',UNIT],timeout=120)
 need(run(['systemctl','is-active',UNIT]).strip()==b'active','NEW_SERVICE_INACTIVE')
 newpid=service_pid();newargv,newprocessenv=process(newpid)
 need(newpid!=pid,'NEW_PROCESS_PID_UNCHANGED')
 expected_new_argv=[oldargv[0],'-B',str(NEW_ENGINE/'control_entry.py'),'serve','--config-pin',config_arg]
 binding_failure=process_binding_failure(newargv,expected_new_argv,new_control_pin,new_control_raw)
 need(binding_failure is None,binding_failure or 'NEW_PROCESS_BINDING')
 need(str(NEW_ENGINE/'control') in newprocessenv.get('PYTHONPATH',''),'NEW_PROCESS_ENVIRONMENT')
 need(any(x.startswith('Max open files') and x.split()[3:5]==['65536','65536'] for x in pathlib.Path('/proc/'+str(newpid)+'/limits').read_text().splitlines()),'LIVE_FD_LIMIT')
 need(request_selections(new_cfg,startup=True).get('applications'),'NEW_SELECTIONS_EMPTY')
 need(runtime_snapshot()==before and pin('/etc/fstab',pathlib.Path('/etc/fstab').read_bytes())==fstab and protected_mounts()==mounts,'BUSINESS_OR_STORAGE_CHANGED')
 receipt=dict(schemaVersion='SourceEngineSuccessorInstall/v1',status='PASS',observedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  predecessorEngine=str(OLD_ENGINE),predecessorPackageSha256=EXPECTED_OLD_PACKAGE,predecessorPid=pid,newEngine=str(NEW_ENGINE),newPid=newpid,
  packageSha256=digest(raw),fileManifestSha256=new_manifest['packageSha256'],fileCount=len(new_manifest['files']),
  fixedModuleSha256s={name:new_manifest['files'][name] for name in DELTA_MODULES},
  controlPin=new_control_pin,ownerPin=new_owner_pin,predecessorCapturePin=old_capture_pin,
  capturePin=new_capture_pin,dataMaxRows=new_capture['limits']['dataMaxRows'],dropinPin=pin(DROPIN,content),
  sourceSelectionsHttp=200,allBusinessContainersUnchanged=True,protectedMountsUnchanged=True)
 atomic_new(CONFIG_DIR/'installation.json',canonical(receipt))
 print(json.dumps(receipt,separators=(',',':')))
except Exception:
 if activated:
  actual=DROPIN.read_bytes();need(digest(actual)==digest(content),'DROPIN_REPLACED')
  DROPIN.unlink();run(['systemctl','daemon-reload']);run(['systemctl','restart',UNIT],timeout=120)
  need(run(['systemctl','is-active',UNIT]).strip()==b'active','ROLLBACK_SERVICE_INACTIVE')
  oldpid2=service_pid();argv2,env2=process(oldpid2)
  rollback_argv=[oldargv[0],'-B',str(OLD_ENGINE/'control_entry.py'),'serve','--config-pin',oldargv[5]]
  rollback_failure=process_binding_failure(argv2,rollback_argv,oldcp,old_control_raw)
  rollback_detail=rollback_failure.removeprefix('NEW_PROCESS_') if rollback_failure else 'UNKNOWN'
  need(rollback_failure is None,'ROLLBACK_BINDING_'+rollback_detail)
  need(request_selections(cfg,startup=True).get('applications'),'ROLLBACK_SELECTIONS_EMPTY')
 if created_engine and NEW_ENGINE.exists():cleanup_tree(NEW_ENGINE)
 if created_config and CONFIG_DIR.exists():cleanup_tree(CONFIG_DIR)
 raise
finally:os.close(lockfd)
