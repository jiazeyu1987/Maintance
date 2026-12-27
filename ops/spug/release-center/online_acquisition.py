"""Spug TEST58 full acquisition. Never seals or issues a restore candidate."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import tarfile
import time

ACTION = 'online-acquire'
BASE = Path('/var/lib/docker/intruoyi-release-workflow/test/packages')
SOURCE = BASE/'.captured-epochs'
ROOT = Path('/mnt/intruoyi-data')
TARGET = ROOT/'test58-epochs'
ROUTES = {'epoch-source':'test','epoch-reserve':'backup','epoch-verify':'backup',
          'epoch-review-source':'test','epoch-review-target':'backup',
          'epoch-data-preview':'backup','epoch-data-restore':'backup',
          'epoch-app-preview':'backup','epoch-app-copy':'backup',
          'epoch-app-stage':'backup','epoch-app-start':'backup','epoch-app-rebuild':'backup','epoch-app-resume':'backup','epoch-app-retry':'backup'}
GIB = 1024**3
ALLOWED = {'COMMON_SNAPSHOT_UNPROVEN','BUCKET_SCOPE','UNVERSIONED_BUCKET',
           'SOURCE_SIZE_MISMATCH','BATCH_ARCHIVE','SIGNATURE_RECOVERY_UNPROVEN'}
STATIC = {'recovery.sql.gz','redis.jsonl','media/versions.jsonl',
          'media/multipart-observations.json','media/export-receipt.json'}


def need(test, why):
    if not test:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':')).encode()


def validate(payload,tag,jobs):
    need(set(payload)=={'applicationId','target','releaseTag','confirmation','requestId','backupKind','preflightJobId'}
         and all(isinstance(v,str) for v in payload.values()) and payload['applicationId']=='intruoyi'
         and payload['target']=='test' and tag==payload['releaseTag'] and re.fullmatch(r'20\d\d(-\d\d){5}',tag)
         and payload['confirmation']=='FULL '+tag and payload['backupKind']=='FULL'
         and re.fullmatch('[0-9a-f]{32}',payload['requestId']),'请明确选择测试服当前版本的全量采集')
    scoped=[j for j in jobs if j.get('releaseTag')==tag and j.get('target')=='test']
    need(not any(j['action']==ACTION for j in scoped),'请核对同版本原采集任务')
    pre=next((j for j in scoped if j['action']=='backup-preflight'),None)
    need(pre and pre['id']==payload['preflightJobId'] and pre['status']=='succeeded','需要当前版本最新预检')
    result=pre['result']
    proof=result.get('archiveReadback') or {}
    source=result['source']
    prior=next((j for j in scoped if j['action']=='archive-replica'),None)
    need(source['releaseTag']==tag and prior and prior['status']=='succeeded' and prior['id']==proof.get('jobId')
         and source['protected']['versions']==source['protected']['held']==proof['checked']>0
         and proof['inventorySha256']==source['protected']['inventorySha256']==prior['result']['inventorySha256']
         and prior['result']['recoveryPointIssued'] is False and result['recoveryPointIssued'] is False
         and set(result['blockers'])<=ALLOWED,'预检或归档证据不满足采集条件')
    return result


def check_route(profile,action):
    env=profile['environment']
    need(env in ('test','backup') and ROUTES.get(action)==env and
         profile['host']=={'test':'172.30.30.58','backup':'172.30.30.59'}[env]
         and Path(profile['stagingRoot'])==(BASE if env=='test' else ROOT/'intruoyi-release-workflow/backup/packages'),
         'EPOCH_SCOPE')


def clean_name(name):
    need(name in STATIC or re.fullmatch(r'media/objects/sha256/[0-9a-f]{2}/[0-9a-f]{64}\.bin',name),'EPOCH_FILE')


def hash_stream(stream):
    digest=hashlib.sha256()
    length=0
    for data in iter(lambda:stream.read(1024**2),b''):
        digest.update(data)
        length+=len(data)
    return length,digest.hexdigest()


def read_tar(path):
    entries={}
    with tarfile.open(path,'r|',bufsize=1024**2) as archive:
        for part in archive:
            if part.isdir():
                need(part.name in ('media','media/objects','media/objects/sha256') or
                     re.fullmatch('media/objects/sha256/[a-f0-9]{2}',part.name),'EPOCH_DIR')
                continue
            clean_name(part.name)
            need(part.isreg() and not part.linkname and part.name not in entries,'EPOCH_ENTRY')
            with archive.extractfile(part) as data:
                size,digest=hash_stream(data)
            need(size==part.size,'EPOCH_TRUNCATED')
            entries[part.name]=[part.name,size,digest]
    need(STATIC<=entries.keys(),'EPOCH_INCOMPLETE')
    return sorted(entries.values())


def inventory(folder,result):
    entries = {}
    for name in STATIC:
        path=folder/name
        need(path.resolve()==path and path.is_file(),'EPOCH_PATH')
        with path.open('rb') as data:
            entries[name]=[name,*hash_stream(data)]
    for name,proof in [('recovery.sql.gz',result['mysql']),('redis.jsonl',result['redis'])]:
        need(entries[name][1:]==[proof['bytes'],proof['sha256']],'EPOCH_LOGICAL_DRIFT')
    media=result['objects']
    need(entries['media/versions.jsonl'][2]==media['inventorySha256'] and
         entries['media/multipart-observations.json'][2]==media['multipartObservationsSha256'],'EPOCH_MEDIA_DRIFT')
    for line in (folder/'media/versions.jsonl').read_bytes().splitlines():
        row=json.loads(line)
        name='media/'+row['repositoryPath']
        clean_name(name)
        need(name=='media/objects/sha256/'+row['sha256'][:2]+'/'+row['sha256']+'.bin'
             and (folder/name).resolve()==folder/name and (folder/name).stat().st_size==row['size'],'EPOCH_OBJECT')
        entries[name]=[name,row['size'],row['sha256']]
    need(len(entries)==len(STATIC)+media['uniqueContentCount'],'EPOCH_COUNT')
    return sorted(entries.values())


def directory(path):
    need(path.is_dir() and path.resolve()==path and path.stat().st_uid==0 and
         not path.stat().st_mode&0o077,'EPOCH_DIRECTORY')


def prepare(base,p):
    from online_replica import write
    need(base.resolve()==base,'EPOCH_BASE')
    base.mkdir(mode=0o700,exist_ok=True)
    directory(base)
    folder=base/p['workflowJobId']
    folder.mkdir(mode=0o700)
    write(folder/'owner',encode([p['workflowJobId'],p['tag']]))
    return folder


def collect(p,api):
    import online
    import online_replica as replica
    import live_pair
    import window_clients as clients
    import logical_capture as cap
    from formal_s3_export import ReadOnlyS3
    profile=p['profile']
    current=api['observe'](profile)
    live_pair.check_observation(current,p['origin'])
    need(current['releaseTag']==p['tag'] and current['backendHealth']['status']=='UP'
         and current['frontendHttpStatus']==200,'EPOCH_VERSION')
    scope=profile['onlineWindowScope']
    cid=scope['database']
    size=clients.sql(cid,"SELECT COALESCE(SUM(DATA_LENGTH),0),COALESCE(SUM(INDEX_LENGTH),0) "
                     "FROM information_schema.tables WHERE table_schema='ruoyi-vue-pro'")
    data,index=map(int,size.split())
    need(data>0 and clients.sql(cid,"SELECT @@global.gtid_mode,@@global.event_scheduler,@@performance_schema")
         .split()==['OFF','OFF','1'],'EPOCH_MYSQL_CONFIG')
    need(clients.sql(cid,"SELECT COUNT(*) FROM information_schema.innodb_trx")=='0','MYSQL_ACTIVE')
    container=api['remote'].inspect(profile['minio'])
    need(container['Id']==scope['minio'] and
         container['NetworkSettings']['Networks'][profile['acceptanceNetwork']]['IPAddress']=='172.29.235.23',
         'EPOCH_STORAGE')
    mounts={m['Destination']:Path(m['Source']) for m in container['Mounts'] if not m['RW']}
    def value(k):
        f=mounts['/run/recovery/minio-root-'+k]
        need(f.is_file() and not f.is_symlink(),'EPOCH_MOUNT')
        return f.read_text('utf8').strip()
    client=ReadOnlyS3('http://172.29.235.23:9000',value('user'),value('password'),timeout=10)
    folder=prepare(SOURCE,p)
    owner=encode([p['workflowJobId'],p['tag']])
    def guard():
        directory(folder)
        need(replica.private(folder/'owner')==owner and
             shutil.disk_usage(folder).free>32*GIB,'EPOCH_OWNER_OR_DISK')
    stage=cap.StagedObjects(client,folder,p['archiveSha256'],guard)
    totals=stage.observe()
    volume=sum(e['size'] for entries in totals.values() for e in entries)
    budget=2*data+volume+40*GIB
    need(shutil.disk_usage(folder).free>budget and p['targetFreeBytes']>budget+data+index+volume,'EPOCH_DISK')
    stage.prepare()
    need(stage.inventory==totals,'EPOCH_MEDIA_CHANGED')
    with cap.LogicalWindow(cid,folder,stage) as export:
        evidence=online.exercise_drain(api,profile,p,capture=export)
        need(evidence['drained'] and evidence['reopened'] and evidence['elapsedMs']<29000,'EPOCH_APP')
        replica.write(folder/'window.json',encode(evidence))
        result=export.finish(evidence['storage'])
    live_pair.check_observation(api['observe'](profile),p['origin'])
    rows=inventory(folder,result)
    result.update(job=p['workflowJobId'],releaseTag=p['tag'],backupKind='FULL',window=evidence,
                  indexSha256=sha(encode(rows)),fileCount=len(rows),payloadBytes=sum(r[1] for r in rows),
                  dataBytes=data,indexBytes=index,mediaBytes=volume,minimumFreeBytes=budget,
                  packageSha256=p['packageSha256'],manifestSha256=p['manifestSha256'],
                  blockers=p['blockers'],sourceFingerprint=current['fingerprint'])
    replica.write(folder/'unsealed.json',encode(result))
    return result

def dispatch(p,api):
    import online_replica as replica
    action,profile,job=p['action'],p['profile'],p['workflowJobId']
    check_route(profile,action)
    need(p.get('backupKind')=='FULL' and re.fullmatch('JOB-[0-9a-f]{10}',job)
         and re.fullmatch(r'20\d\d(-\d\d){5}',p['tag']),'EPOCH_REQUEST')
    need(profile['host'] in re.findall(r'\sinet\s+([0-9.]+)/\d+\s',replica.run('ip','-o','-4','addr')),
         'EPOCH_HOST')
    if action.startswith('epoch-app-'):
        import isolated_app
        return isolated_app.remote(p)
    if action.startswith('epoch-data-'):
        import online_data_agent
        return online_data_agent.dispatch(p)
    if action.startswith('epoch-review-'):
        import online_review
        need(re.fullmatch('JOB-[a-f0-9]{10}',p['captureJobId']),'REVIEW_JOB')
        if action==online_review.SOURCE:
            return online_review.observe_source(p,api)
        need(action==online_review.DEST and p['capture']['job']==p['captureJobId'],'REVIEW_SCOPE')
        return online_review.observe_target(p)
    if action=='epoch-source':
        return collect(p,api)
    folder=TARGET/job
    replica.target_checks(folder)
    if action=='epoch-reserve':
        prepare(TARGET,p)
        return dict(job=job,releaseTag=p['tag'],freeBytes=shutil.disk_usage(ROOT).free)
    directory(folder)
    need(replica.private(folder/'owner')==encode([job,p['tag']]),'EPOCH_OWNER')
    result=p['capture']
    need(result['job']==job and result['releaseTag']==p['tag'] and result['state']=='UNSEALED'
         and result['recoveryPointIssued'] is False and result['backupKind']=='FULL','EPOCH_BINDING')
    path=folder/'payload.tar'
    info=path.stat()
    need(path.is_file() and path.resolve()==path and info.st_uid==0 and info.st_nlink==1 and not info.st_mode&0o077
         and result['payloadBytes']<info.st_size<result['payloadBytes']+GIB and info.st_size%10240==0,'EPOCH_PAYLOAD')
    entries=read_tar(path)
    need(sha(encode(entries))==result['indexSha256'] and len(entries)==result['fileCount']
         and sum(r[1] for r in entries)==result['payloadBytes'] and path.stat().st_mtime_ns==info.st_mtime_ns and path.stat().st_ino==info.st_ino,'EPOCH_READBACK')
    receipt=dict(result,verifiedFiles=len(entries),tarBytes=info.st_size,readbackAt=replica.now().isoformat())
    replica.write(folder/'unsealed.json',encode(receipt))
    return receipt


def transfer_commands(job,tag):
    need(re.fullmatch('JOB-[0-9a-f]{10}',job) and re.fullmatch(r'20\d\d(-\d\d){5}',tag),'EPOCH_ID')
    def check(base):
        path=(base/job).as_posix()
        need(path.startswith('/'),'EPOCH_PATH')
        return ('set -euC; umask 077; cd '+shlex.quote(path)+'; test "$(pwd -P)" = '+shlex.quote(path)+
                '; test "$(cat owner)" = '+shlex.quote(encode([job,tag]).decode())+'; ')
    return (check(SOURCE)+'test -f unsealed.json; exec tar -cf - -- recovery.sql.gz redis.jsonl media',
            check(TARGET)+'test ! -e payload.tar; test ! -L payload.tar; exec dd of=payload.tar bs=1M conv=excl,fsync status=none')


def run_job(executor,job):
    from intruoyi_rehearsal import stream_commands
    from blue_green import baseline
    import online_storage
    import live_pair
    rt=executor.runtime
    env=executor.state['environments']['test']
    tag=job['releaseTag']
    before=validate(job['payload'],env['releaseTag'],[j for j in executor.state['jobs'] if j['id']!=job['id']])
    source,target=rt.profile('test'),rt.profile('backup')
    check_route(source,'epoch-source')
    check_route(target,'epoch-reserve')
    images=baseline(env,tag)
    package,manifest=executor.package(tag)
    need(online_storage.enabled(source,manifest['gitCommit']) and before['source']['sourceCommit']==manifest['gitCommit']
         and images=={k:manifest['images'][k]['id'] for k in ('frontend','backend')},'测试服版本或应用限写登记不一致')
    timings={}
    def step(action,name,**kwargs):
        executor.step(job,name,effects=True)
        started=time.monotonic()
        result=rt.call(ROUTES[action],action,tag=tag,backupKind='FULL',**kwargs)
        timings[action]=round(1000*(time.monotonic()-started))
        return result
    start=time.monotonic()
    dest=step('epoch-reserve','预留 .59 独立目录并核对容量')
    need(dest['job']==job['id'] and dest['releaseTag']==tag,'EPOCH_RESERVATION')
    capture=step('epoch-source','预拷贝附件、短暂限写并在开放后完成数据导出',
                 targetFreeBytes=dest['freeBytes'],origin=live_pair.slot(env),commit=manifest['gitCommit'],
                 archiveSha256=before['archiveReadback']['inventorySha256'],blockers=before['blockers'],
                 packageSha256=package['packageSha256'],manifestSha256=package['manifestSha256'])
    need(capture['job']==job['id'] and capture['releaseTag']==tag and capture['window']['reopened']
         and not capture['recoveryPointIssued'] and capture['payloadBytes']+65*GIB<dest['freeBytes'],'EPOCH_SOURCE')
    executor.step(job,'已开放测试服，向 .59 传输未封存文件',effects=True)
    since=time.monotonic()
    stream_commands(rt,source,target,*transfer_commands(job['id'],tag))
    timings['transfer']=round(1000*(time.monotonic()-since))
    result=step('epoch-verify','逐文件回读 .59 全量载荷并核对大小及内容摘要',capture=capture)
    need(result['verifiedFiles']==capture['fileCount'] and all(result[k]==v for k,v in capture.items()),'EPOCH_VERIFY')
    job['result']=dict(result,timings=timings,elapsedMs=round(1000*(time.monotonic()-start)))
