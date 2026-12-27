"""TEST58 protected object replica. Never issues a backup or starts an application."""
import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import time

ACTION = 'archive-replica'
BUCKET = 'edhr-protected-storage-20260601'
IMAGE = 'sha256:c4260bcf2c25b683e4f6e6ed6474f12c5c28dc8e375bfe0ecea7a5d3fbecbc04'
ROOT = Path('/mnt/intruoyi-data')
SOURCE = Path('/var/lib/docker/intruoyi-release-workflow/test/packages')
TARGET = ROOT / 'test58-archive'
ROUTES = {'archive-source':'test','archive-confirm':'test',
          'archive-reserve':'backup','archive-store':'backup','archive-readback':'backup'}
UTC = dt.timezone.utc
MAX_BYTES = 64 * 1024**2
LOCK = 'x-amz-object-lock-'


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def resumable(j):
    ops=j.get('remoteOperations',[])
    return (j.get('action')==ACTION and j.get('target')=='test' and j.get('status')=='failed'
            and j.get('effectsStarted') and not j.get('resolution')
            and j.get('currentStep')=='传输受保护对象和版本记录到 .59'
            and [(o['action'],o['env']) for o in ops]==(
                [('archive-confirm','test')] if j.get('payload',{}).get('originalJobId')
                else [('archive-reserve','backup'),('archive-source','test')])
            and all(re.fullmatch('OP-[a-f0-9]{20}',o['operationId']) for o in ops))


def transfer_path(root, job):
    check(re.fullmatch('JOB-[a-f0-9]{10}',job),'TRANSFER_OWNER')
    path=(root/job/'objects.private.json').as_posix()
    check(path.startswith('/'),'TRANSFER_ROOT')
    return path


def receipt(job,op,record):
    check(record.get('jobId')==job['id'] and record.get('action')==op['action']
          and record.get('operationId')==op['operationId'] and record.get('status')=='succeeded'
          and record.get('worker')=='stopped' and isinstance(record.get('result'),dict),'ARCHIVE_RECEIPT')
    return record['result']


def validate(p, current, jobs):
    check(set(p)-{'originalJobId'}=={'target','applicationId','releaseTag','confirmation','requestId'}
          and p['target']=='test' and p['applicationId']=='intruoyi'
          and p['releaseTag']==current and re.fullmatch(r'20\d\d(-\d\d){5}', current or '')
          and p['confirmation']=='ARCHIVE '+current and re.fullmatch('[a-f0-9]{32}',p['requestId']),
          '仅限测试服当前版本的隔离受保护副本')
    existing=[j for j in jobs if j['action']==ACTION and j.get('releaseTag')==current]
    if 'originalJobId' in p:
        link=p['originalJobId']
        seen=set()
        check(existing and isinstance(link,str) and link,'原任务不可续传')
        for row in existing:
            check(link and row['id']==link and link not in seen and resumable(row),'原任务不可续传')
            seen.add(link)
            link=row.get('payload',{}).get('originalJobId')
        check(link is None,'原采集任务缺失')
        return existing[-1]
    check(not existing,
          '本版本已有归档副本任务，请核对原记录')


def guard(role, host, action):
    check(ROUTES.get(action)==role and role in ('test','backup')
          and host=={'test':'172.30.30.58','backup':'172.30.30.59'}[role], 'REPLICA_SCOPE')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def now():
    return dt.datetime.now(UTC)


def write(path, raw):
    with path.open('xb') as out:
        os.chmod(path,0o600)
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def protection(headers, instant):
    until = headers.get(LOCK+'retain-until-date','')
    check(headers.get(LOCK+'mode')=='COMPLIANCE' and headers.get(LOCK+'legal-hold')=='ON'
          and until.endswith('Z'), 'SOURCE_PROTECTION')
    retention = dt.datetime.fromisoformat(until[:-1]+'+00:00')
    # MinIO rejects a date in the past. Legal hold remains ON independently.
    floor = instant.replace(microsecond=0)+dt.timedelta(hours=1)
    if retention < floor:
        until = floor.isoformat().replace('+00:00','Z')
    return {LOCK+'mode':'COMPLIANCE', LOCK+'legal-hold':'ON', LOCK+'retain-until-date':until}


def validate_entries(entries):
    seen, keys = set(),set()
    for row in entries:
        k, v = row['key'],row['versionId']
        check(row['kind']=='version' and k and v and v!='null' and (k,v) not in seen
              and row['isLatest'] is (k not in keys) and row['size']>=0, 'ARCHIVE_VERSION')
        seen.add((k,v))
        keys.add(k)
    check(entries and len(entries)<=20000 and sum(e['size'] for e in entries)<=MAX_BYTES, 'ARCHIVE_SIZE')


def listing(client):
    check(client.replica_configuration(BUCKET,'object-lock')['enabled']
          and client.replica_configuration(BUCKET,'versioning')['status']=='Enabled', 'ARCHIVE_CONFIG')
    client.multipart_empty(BUCKET)
    cursor, seen, rows = None, set(), []
    while True:
        check(cursor not in seen and len(seen)<40,'ARCHIVE_CURSOR')
        seen.add(cursor)
        page,cursor = client.versions(BUCKET,cursor)
        rows.extend(page)
        if not cursor:
            break
    validate_entries(rows)
    return rows


def fetch(client, entry):
    response, headers = client.content(BUCKET,entry['key'],entry['versionId'])
    with response:
        check(response.status==200 and headers.get('x-amz-version-id')==entry['versionId']
              and headers.get('etag')==entry['etag'] and headers.get('content-length')==str(entry['size']),
              'ARCHIVE_IDENTITY')
        raw = response.read(entry['size']+1)
    check(len(raw)==entry['size'], 'ARCHIVE_TRUNCATED')
    meta = {k:v for k,v in headers.items() if k.startswith(('x-amz-meta-',LOCK)) or k in
            ('content-type','content-encoding','content-disposition','cache-control','expires')}
    check(not any(k.startswith('x-amz-server-side-encryption') for k in headers), 'ENCRYPTED_SOURCE')
    return raw,meta


def collect(client):
    entries = listing(client)
    rows = []
    digest = hashlib.sha256()
    for e in entries:
        body, meta = fetch(client,e)
        protection(meta,now())
        content = sha(body)
        locks = {k:v for k,v in meta.items() if k.startswith(LOCK)}
        digest.update(json.dumps([e,(len(body),content),locks],sort_keys=True).encode()+b'\n')
        rows.append(dict(entry=e,meta=meta,sha256=content,body=base64.b64encode(body).decode()))
    check(entries==listing(client),'ARCHIVE_CHANGED')
    return rows,digest.hexdigest()


def source(profile,p):
    import online_backup_preflight as pf
    from formal_s3_export import ReadOnlyS3
    pf.validate_target('test',profile)
    observation, live = pf.identity(profile)
    check(observation['releaseTag']==p['tag'] and observation['images']==p['images']
          and live[-1]['Id']==profile['onlineWindowScope']['minio']
          and BUCKET in profile['minioBuckets'], 'ARCHIVE_ORIGIN')
    ip = live[-1]['NetworkSettings']['Networks'][profile['acceptanceNetwork']]['IPAddress']
    check(ip=='172.29.235.23', 'ARCHIVE_ADDRESS')
    mounts = {m['Destination']:Path(m['Source']) for m in live[-1]['Mounts'] if not m['RW']}

    def value(k):
        f = mounts['/run/recovery/minio-root-'+k]
        check(f.is_file() and not f.is_symlink(), 'ARCHIVE_MOUNT')
        return f.read_text('utf8').strip()

    client = ReadOnlyS3('http://'+ip+':9000',value('user'),value('password'))
    observed = now()
    rows, inventory = collect(client)
    check(pf.identity(profile)[0]==observation,'ARCHIVE_IDENTITY_CHANGED')
    result = dict(versions=len(rows),inventorySha256=inventory,observedAt=observed.isoformat(),
                  sourceFingerprint=sha(encode(observation)),originSha256=sha(encode(rows)))
    if p['action']=='archive-confirm':
        for k in ('inventorySha256','versions','originSha256','sourceFingerprint'):
            check(result[k]==p['capture'][k],'ARCHIVE_DRIFT')
        return result
    folder = SOURCE/'.protected-exports'/p['workflowJobId']
    check(folder.resolve()==folder and shutil.disk_usage(SOURCE).free>4*1024**3,'SOURCE_ROOT')
    folder.parent.mkdir(mode=0o700,exist_ok=True)
    folder.mkdir(mode=0o700)
    data = encode(dict(job=p['workflowJobId'],tag=p['tag'],bucket=BUCKET,rows=rows))
    check(len(data)<2*MAX_BYTES,'ARCHIVE_BUDGET')
    write(folder/'objects.private.json',data)
    return dict(result,bytes=len(data),sha256=sha(data))


def put_all(client, rows, folder):
    check(client.empty_versioned(BUCKET),'REPLICA_OCCUPIED')
    validate_entries([r['entry'] for r in rows])
    mapping = []
    for i,row in enumerate(reversed(rows)):
        e = row['entry']
        raw = base64.b64decode(row['body'],validate=True)
        check(len(raw)==e['size'] and sha(raw)==row['sha256'], 'CONTENT_CHANGED')
        headers = dict(row['meta'],**protection(row['meta'],now()))
        path = folder/('object-%06d'%i)
        write(path,raw)
        version = client.put_version(BUCKET,e['key'],path,headers,len(raw),row['sha256'])
        mapping.append(dict(key=e['key'],sourceVersionId=e['versionId'],targetVersionId=version,
                            sha256=row['sha256'],size=len(raw),latest=e['isLatest'],headers=headers))
        path.unlink()
    return list(reversed(mapping))


def verify(client, rows, mapping):
    entries = listing(client)
    check(len(entries)==len(mapping)==len(rows),'ARCHIVE_COUNT')
    for e,m,r in zip(entries,mapping,rows):
        original = r['entry']
        check(m['key']==original['key']==e['key'] and m['sourceVersionId']==original['versionId']
              and m['targetVersionId']==e['versionId'] and m['latest']==original['isLatest']==e['isLatest']
              and m['size']==e['size']==original['size'], 'VERSION_ORDER')
        raw, meta = fetch(client,e)
        check(sha(raw)==m['sha256']==r['sha256'], 'REPLICA_HASH')
        check(meta.get(LOCK+'mode')=='COMPLIANCE' and meta.get(LOCK+'legal-hold')=='ON','HOLD')
        def until(headers):
            return dt.datetime.fromisoformat(headers[LOCK+'retain-until-date'].replace('Z','+00:00'))
        check(until(meta)>=until(r['meta']) and until(meta)>=until(m['headers']) and
              all(meta.get(k)==v for k,v in r['meta'].items() if not k.startswith(LOCK)), 'REPLICA_METADATA')
    check(entries==listing(client),'REPLICA_CHANGED')
    return len(entries)

def run(*args, timeout=30):
    result = sp.run(list(args),stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,timeout=timeout)
    check(result.returncode==0, 'REPLICA_COMMAND')
    return result.stdout.decode().strip()


def target_checks(folder):
    check(ROOT.is_mount() and ROOT.resolve()==ROOT and folder.resolve()==folder
          and run('findmnt','-no','FSTYPE','-T',str(ROOT)) in ('ext4','xfs')
          and shutil.disk_usage(ROOT).free>64*1024**3, 'REPLICA_DISK')
    engine = Path(run('docker','info','--format','{{.DockerRootDir}}'))
    check(ROOT in engine.resolve().parents and engine.stat().st_dev==ROOT.stat().st_dev
          and run('docker','image','inspect','--format','{{.Id}}',IMAGE)==IMAGE, 'REPLICA_ENGINE')


def directory(path):
    info=path.stat()
    check(path.is_dir() and path.resolve()==path and info.st_uid==0 and info.st_mode&0o077==0
          and info.st_dev==ROOT.stat().st_dev,'REPLICA_DIRECTORY')


def private(path):
    info=path.stat()
    check(path.is_file() and path.resolve()==path and info.st_nlink==1 and info.st_uid==0
          and info.st_mode&0o077==0 and info.st_size<MAX_BYTES*2,'REPLICA_FILE')
    return path.read_bytes()


def launch(folder,job):
    label = 'intruoyi.replica='+job
    name = 'test58-archive-'+job.lower()
    data, keys = folder/'data',folder/'access'
    for d in (data,keys):
        d.mkdir(mode=0o700)
    for k in ('user','password'):
        write(keys/k,secrets.token_hex(16).encode())
    network = run('docker','network','create','--internal','--label',label,name)
    check(re.fullmatch('[0-9a-f]{64}',network),'NETWORK_ID')
    write(folder/'network',network.encode())
    cid=run('docker','run','-d','--pull=never','--name',name,'--label',label,'--network',name,
            '--restart','no','--memory','1g','--cpus','1','--security-opt','no-new-privileges',
            '--volume',str(data)+':/data:Z','--volume',str(keys)+':/run/replica:ro,Z',
            '--entrypoint','/bin/sh','-e','MINIO_BROWSER=off','-e','MINIO_UPDATE=off',
            IMAGE,'-ec','export MINIO_ROOT_USER="$(cat /run/replica/user)" '
            'MINIO_ROOT_PASSWORD="$(cat /run/replica/password)"; exec minio server /data')
    check(re.fullmatch('[0-9a-f]{64}',cid),'CONTAINER_ID')
    write(folder/'container',cid.encode())
    return cid


def isolated(folder,job):
    from formal_s3_export import IsolatedRestoreS3
    cid = private(folder/'container').decode()
    nid = private(folder/'network').decode()
    check(all(re.fullmatch('[a-f0-9]{64}',x) for x in (cid,nid)),'REPLICA_BINDING')
    info, = json.loads(run('docker','inspect',cid))
    network, = json.loads(run('docker','network','inspect',nid))
    n = network['Name']
    check(n=='test58-archive-'+job.lower() and network['Id']==nid and network['Internal']
          and network['Labels'].get('intruoyi.replica')==job and set(network['Containers'])=={cid}
          and info['Id']==cid and info['Name']=='/'+n and info['State']['Running']
          and info['Image']==IMAGE and info['Config']['Labels'].get('intruoyi.replica')==job
          and not info['HostConfig']['PortBindings'] and list(info['NetworkSettings']['Networks'])==[n],
          'REPLICA_ISOLATION')
    check({m['Destination']:(m['Source'],m['RW']) for m in info['Mounts']}==
          {'/data':(str(folder/'data'),True),'/run/replica':(str(folder/'access'),False)}, 'REPLICA_MOUNTS')
    endpoint=info['NetworkSettings']['Networks'][n]
    ip = endpoint['IPAddress']
    check(endpoint['NetworkID']==nid and re.fullmatch(r'[0-9.]+',ip) and
          network['Containers'][cid]['IPv4Address'].split('/')[0]==ip, 'REPLICA_IP')
    url='http://'+ip+':9000'
    keys=folder/'access'
    directory(keys)
    return IsolatedRestoreS3(url,private(keys/'user').decode(),private(keys/'password').decode(),
                             approved_endpoint=url)


def store_target(p,folder):
    job=p.get('replicaJobId',p['workflowJobId'])
    raw=private(folder/'objects.private.json')
    check(len(raw)==p['capture']['bytes'] and sha(raw)==p['capture']['sha256'],'TRANSFER_DIGEST')
    bundle=json.loads(raw)
    rows=bundle['rows']
    check(bundle['job']==job and bundle['tag']==p['tag'] and bundle['bucket']==BUCKET and
          len(rows)==p['capture']['versions'] and sha(encode(rows))==p['capture']['originSha256'],
          'PACKAGE_BINDING')
    if p['action']=='archive-store':
        cid=launch(folder,job)
        run('docker','exec',cid,'sh','-ec',
            'for i in $(seq 1 60); do if curl -fsS --max-time 1 http://127.0.0.1:9000/minio/health/ready; '
            'then exit 0; fi; sleep .5; done; exit 1',timeout=70)
        client=isolated(folder,job)
        run('docker','exec',cid,'sh','-ec',
            'export MC_HOST_isolated="http://$(cat /run/replica/user):$(cat /run/replica/password)@127.0.0.1:9000"; '
            'mc mb --with-lock isolated/'+BUCKET)
        mapping=put_all(client,rows,folder)
        write(folder/'versions.private.json',encode(mapping))
    client=isolated(folder,job)
    mapping=json.loads(private(folder/'versions.private.json'))
    checked=verify(client,rows,mapping)
    isolated(folder,job)
    proof=dict(checked=checked,versions=len(rows),mappingSha256=sha(encode(mapping)),
               inventorySha256=p['capture']['inventorySha256'],sourceSha256=p['capture']['sha256'],
               container=private(folder/'container').decode(),checkedAt=now().isoformat(),
               sourceObservedAt=p['capture']['observedAt'],job=job,releaseTag=p['tag'])
    if p['action']=='archive-store':
        write(folder/'replica-receipt.json',encode(proof))
    else:
        old=json.loads(private(folder/'replica-receipt.json'))
        check(all(v==old[k] for k,v in proof.items() if k!='checkedAt'),'RECEIPT_DRIFT')
    return proof


def dispatch(p):
    profile, action, job = p['profile'],p['action'],p['workflowJobId']
    guard(profile['environment'],profile['host'],action)
    addresses = re.findall(r'\sinet\s+([0-9.]+)/\d+\s',run('ip','-o','-4','addr'))
    check(profile['host'] in addresses and re.fullmatch('JOB-[0-9a-f]{10}',job)
          and re.fullmatch(r'20\d\d(-\d\d){5}',p['tag']), 'REPLICA_HOST')
    if profile['environment']=='test':
        check(Path(profile['stagingRoot'])==SOURCE,'ARCHIVE_STAGE')
        return source(profile,p)
    check(Path(profile['stagingRoot'])==ROOT/'intruoyi-release-workflow/backup/packages','REPLICA_STAGE')
    if 'replicaJobId' in p:
        check(action in ('archive-store','archive-readback') and
              re.fullmatch('JOB-[0-9a-f]{10}',p['replicaJobId']), 'INVALID_REPLICA_ID')
        job=p['replicaJobId']
    folder=TARGET/job
    target_checks(folder)
    if action=='archive-reserve':
        TARGET.mkdir(mode=0o700,exist_ok=True)
        directory(TARGET)
        folder.mkdir(mode=0o700)
        write(folder/'owner',encode([job,p['tag']]))
        return dict(reserved=True,freeBytes=shutil.disk_usage(ROOT).free)
    directory(TARGET)
    directory(folder)
    check(private(folder/'owner')==encode([job,p['tag']]),'REPLICA_OWNER')
    return store_target(p,folder)


def verify_fresh(source,captured,stored,fresh):
    protected=source['protected']
    identity={k:source[k] for k in ('releaseTag','sourceCommit','containers','images','started')}
    check(sha(encode(identity))==captured['sourceFingerprint'] and source['releaseTag']==stored['releaseTag']
          and captured['sha256']==stored['sourceSha256']
          and protected['inventorySha256']==captured['inventorySha256']==stored['inventorySha256']
          and not protected['deleteMarkers'] and protected['held']==protected['versions']==captured['versions']
          ==stored['checked']==stored['versions'] and stored['versions']>0
          and set(fresh)==set(stored) and all(fresh[k]==v for k,v in stored.items() if k!='checkedAt'),
          '归档源、版本映射或隔离副本与原任务不一致')


def bind_readback(executor,result):
    source=result['source']
    tag=source['releaseTag']
    jobs=[j for j in executor.state['jobs'] if j['action']==ACTION and j.get('releaseTag')==tag]
    if not jobs or jobs[0]['status']!='succeeded':
        return
    owner=jobs[0]
    proof=owner['result']
    origin=jobs[-1]
    check(proof['job']==origin['id'] and proof['recoveryPointIssued'] is False and
          all(j['target']=='test' for j in jobs) and
          all(j['status']=='failed' and j['resolution']['jobId']==owner['id'] for j in jobs[1:]),
          'ARCHIVE_JOBS')
    ops=[(j,o) for j in reversed(jobs) for o in j['remoteOperations']]
    expected=['archive-reserve','archive-source']+['archive-confirm']*(len(jobs)-1)+['archive-store','archive-confirm']
    check([op['action'] for j,op in ops]==expected and
          all(ROUTES[op['action']]==op['env'] for j,op in ops) and
          ops[1][0] is origin and ops[-2][0] is owner and ops[-1][0] is owner,'ARCHIVE_STEPS')
    rt=executor.runtime
    records=[receipt(j,op,rt.call(op['env'],'inspect-operation',originalOperationId=op['operationId'],
                     originalJobId=j['id'])) for j,op in ops]
    capture=records[1]
    stored=records[-2]
    check(records[0]['reserved'] is True and all(proof[k]==v for k,v in stored.items())
          and all(records[-1][k]==capture[k] for k in
                  ('versions','inventorySha256','originSha256','sourceFingerprint')), 'ARCHIVE_PROOF')
    fresh=rt.call('backup','archive-readback',tag=tag,replicaJobId=origin['id'],capture=capture)
    verify_fresh(source,capture,stored,fresh)
    result['archiveReadback']=dict(jobId=owner['id'],originalJobId=origin['id'],**fresh)
    result['blockers'].remove('ARCHIVE_REPLICA_UNPROVEN')


def receiver_command(target,identity,tag):
    import shlex
    exe=target['python']
    check(re.fullmatch('/[a-zA-Z0-9_./-]+',exe),'RECEIVER_PYTHON')
    dst=transfer_path(TARGET,identity)
    receiver = ("import pathlib,sys,shutil,os; os.umask(0o077); "
                "p=pathlib.Path(sys.argv[1]); d=p.parent; a=d.stat(); "
                "ok=(d.resolve()==d and a.st_uid==0 and not a.st_mode&0o077 and "
                "set(d.iterdir())=={d/'owner'} and not (d/'owner').is_symlink() and "
                "(d/'owner').read_bytes()==sys.argv[2].encode()); "
                "ok or sys.exit(9); f=p.open('xb'); shutil.copyfileobj(sys.stdin.buffer,f); "
                "f.flush(); os.fsync(f.fileno()); f.close()")
    return (exe+' -B -c '+shlex.quote(receiver)+' '+shlex.quote(dst)+' '+
            shlex.quote(encode([identity,tag]).decode()))


def run_job(executor,job):
    from blue_green import baseline
    from intruoyi_rehearsal import stream_commands
    import shlex
    runtime=executor.runtime
    env=executor.state['environments']['test']
    tag=job['releaseTag']
    previous=validate(job['payload'],env['releaseTag'],[r for r in executor.state['jobs'] if r['id']!=job['id']])
    origin=baseline(env,tag)
    images=[origin[k] for k in ('frontend','backend')]
    source_profile, target=runtime.profile('test'),runtime.profile('backup')
    for cfg,action in [(source_profile,'archive-source'),(target,'archive-reserve')]:
        guard(cfg['environment'],cfg['host'],action)
    identity=job['id']
    check(re.fullmatch('JOB-[0-9a-f]{10}',identity),'REPLICA_JOB')
    start=time.monotonic()
    timings={}
    def step(action,label,**args):
        executor.step(job,label,effects=True)
        since=time.monotonic()
        result=runtime.call(ROUTES[action],action,tag=tag,images=images,**args)
        metric='archive-confirm-before-transfer' if action=='archive-confirm' and 'transfer' not in timings else action
        timings[metric]=round(1000*(time.monotonic()-since))
        return result

    if previous:
        identity=previous['id']
        executor.step(job,'核对原任务两端完成回执')
        records=[receipt(previous,op,runtime.call(op['env'],'inspect-operation',
                 originalOperationId=op['operationId'],originalJobId=identity)) for op in previous['remoteOperations']]
        check(records[0].get('reserved') is True, 'RESERVATION_MISSING')
        capture=records[1]
        for prior in executor.state['jobs']:
            if prior['id'] in (identity,job['id']) or prior['action']!=ACTION or prior.get('releaseTag')!=tag:
                continue
            op,=prior['remoteOperations']
            proof=receipt(prior,op,runtime.call('test','inspect-operation',
                          originalOperationId=op['operationId'],originalJobId=prior['id']))
            check(all(proof[k]==capture[k] for k in ('inventorySha256','versions','originSha256','sourceFingerprint')),
                  'RESUME_PROOF')
        step('archive-confirm','复核续传源与原归档一致',capture=capture)
    else:
        step('archive-reserve','核对 .59 数据盘并为本任务保留隔离目录')
        capture=step('archive-source','从 .58 逐版本读取受保护归档')
    executor.step(job,'传输受保护对象和版本记录到 .59',effects=True)
    since=time.monotonic()
    src=transfer_path(SOURCE/'.protected-exports',identity)
    stream_commands(runtime,source_profile,target,'cat -- '+shlex.quote(src),
                    receiver_command(target,identity,tag))
    timings['transfer']=round(1000*(time.monotonic()-since))
    result=step('archive-store','在 .59 隔离存储建立法律保留并逐一回读',capture=capture,replicaJobId=identity)
    confirmed=step('archive-confirm','确认 .58 归档内容、版本和保留状态未变化',capture=capture)
    check(result['versions']==result['checked']==confirmed['versions'] and
          result['inventorySha256']==confirmed['inventorySha256'], 'REPLICA_INCOMPLETE')
    job['result']=dict(result,elapsedMs=round(1000*(time.monotonic()-start)),timings=timings,
                       confirmedAt=confirmed['observedAt'],recoveryPointIssued=False)
