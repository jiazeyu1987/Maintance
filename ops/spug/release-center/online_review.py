"""TEST58 → isolated .59 evidence review. No seal, candidate, or restore authority."""
import base64
import json
import os
import re
import subprocess
import tarfile
import time

from online_acquisition import TARGET, encode, need, sha

ACTION = 'online-review'
SOURCE = 'epoch-review-source'
DEST = 'epoch-review-target'
DIGESTS = ('sourceFingerprint', 'indexSha256', 'manifestSha256', 'packageSha256')


def digest(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value)


def check_receipt(expected, actual):
    fields = DIGESTS + ('job','state','backupKind','releaseTag','verifiedFiles','fileCount','recoveryPointIssued')
    need(all(expected[k] == actual[k] for k in fields) and all(digest(actual[k]) for k in DIGESTS)
         and actual['state']=='UNSEALED' and actual['recoveryPointIssued'] is False
         and actual['verifiedFiles']==actual['fileCount']>0 and actual['backupKind']=='FULL'
         and digest(actual['objects']['inventorySha256'])
         and actual['objects']['inventorySha256']==expected['objects']['inventorySha256'], 'REVIEW_RECEIPT')


def validate(request, tag, jobs):
    need(set(request)=={'captureJobId','applicationId','target','releaseTag','backupKind','requestId'}
         and all(isinstance(s,str) for s in request.values()) and request['applicationId']=='intruoyi'
         and request['target']=='test' and request['releaseTag']==tag and request['backupKind']=='FULL'
         and re.fullmatch('20[0-9]{2}(-[0-9]{2}){5}',tag)
         and re.fullmatch('JOB-[a-f0-9]{10}',request['captureJobId'])
         and re.fullmatch('[a-f0-9]{32}',request['requestId']), '核对范围必须为当前测试服全量采集')
    rows=[j for j in jobs if j['action']=='online-acquire' and j.get('releaseTag')==tag and j.get('target')=='test']
    need(len(rows)==1 and rows[0]['id']==request['captureJobId'] and rows[0]['status']=='succeeded',
         '当前版本没有唯一成功的全量采集任务')
    receipt=rows[0]['result']
    check_receipt(receipt,receipt)
    need(receipt['job']==request['captureJobId'] and receipt['releaseTag']==tag,'REVIEW_JOB')
    return receipt


def metadata(archives, signatures, waves):
    missing=[]
    versions={}
    records=[]
    files=[]
    for line in archives:
        i, state, size, key, events = line.split('\t')
        need(state in ('MISSING','DELETED') and digest(key) and int(size)>0,'ARCHIVE_RECORD')
        missing.append(dict(archiveId=int(i),state=state,expectedBytes=int(size),sha256=key,events=int(events)))
    for line in signatures:
        i, version, evidence, algorithm = line.split('\t')
        need(digest(version) and digest(evidence) and algorithm=='HMAC_SHA256','SIGNATURE_RECORD')
        versions[version]=versions.get(version,0)+1
        records.append([int(i),version,evidence,algorithm])
    need(records and len(records)==len({r[0] for r in records}),'SIGNATURE_SET')
    for line in waves:
        i, path, size=line.split('\t')
        need(digest(path) and int(size)>=0,'WAVE_RECORD')
        files.append(dict(fileId=int(i),pathDigest=path,size=int(size)))
    return dict(missing=missing,waves=files,signatureCount=len(records),versions=versions,
                collectionSha256=sha(encode(records)))


def signature_links(rows, signatures):
    # Keep missing joins in the denominator. Only send digests and expected sizes.
    result=[]
    parts=[line.split('\t') for line in rows]
    need([row[0] for row in parts]==[s.split('\t',1)[0] for s in signatures], 'REVIEW_SIGNATURE_SCOPE')
    for row in parts:
        need(len(row)==17, 'REVIEW_SIGNATURE_LINK')
        links={}
        for role,offset in (('source',1),('image',5),('copy',9)):
            path,key,size,config=row[offset:offset+4]
            valid=config=='28' and digest(path) and digest(key) and size.isdigit() and int(size)>0
            if role=='copy':
                valid=valid and row[13:15]==['1','1'] and row[16]=='SHA256'
            if role=='source':
                valid=valid and row[15]=='SHA-256'
            if valid:
                links[role]=[path,key,int(size)]
        result.append(links)
    return result


def observe_source(p,api):
    import live_pair
    from window_clients import sql
    import archive_exceptions
    profile=p['profile']
    current=api['observe'](profile)
    live_pair.check_observation(current,p['origin'])
    need(current['releaseTag']==p['tag'] and current['fingerprint']==p['fingerprint'],'REVIEW_ORIGIN')
    # Only metadata goes over the gateway. Names, raw keys and signature values stay on TEST.
    query="""USE `ruoyi-vue-pro`;
    START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY;
    """ + archive_exceptions.SQL.replace("SELECT ", "SELECT 'A', ", 1) + """;

    SELECT 'S', id, SHA2(NULLIF(evidence_key_version,''),256), SHA2(NULLIF(evidence_hash,''),256), evidence_hash_algorithm
      FROM dcc_controlled_file_signature WHERE deleted=0 AND evidence_status='VALID' ORDER BY id;
    SELECT 'L',s.id,
      SHA2(f.path,256),LOWER(s.source_file_hash),f.size,f.config_id,
      SHA2(i.path,256),LOWER(s.signature_image_sha256),s.signature_image_file_size,i.config_id,
      SHA2(c.path,256),LOWER(b.controlled_copy_sha256),c.size,c.config_id,
      BINARY b.original_evidence_hash=BINARY s.evidence_hash, BINARY b.controlled_copy_object_key=BINARY c.path,
      s.source_file_hash_algorithm,b.controlled_copy_hash_algorithm
      FROM dcc_controlled_file_signature s
      LEFT JOIN infra_file f ON f.id=s.source_file_id AND f.deleted=0
      LEFT JOIN infra_file i ON i.id=s.signature_image_file_id AND i.deleted=0
      LEFT JOIN dcc_controlled_file_signature_binding b ON b.signature_id=s.id AND b.controlled_file_id=s.controlled_file_id AND b.tenant_id=s.tenant_id AND b.deleted=0
      LEFT JOIN infra_file c ON c.id=b.controlled_copy_file_id AND c.deleted=0
      WHERE s.deleted=0 AND s.evidence_status='VALID' ORDER BY s.id;
    SELECT 'W', id, SHA2(path,256), size FROM infra_file
      WHERE deleted=0 AND config_id=28 AND path LIKE 'showroom/%' AND LOWER(path) LIKE '%.wav' ORDER BY id;
    COMMIT;"""
    groups={'A':[], 'S':[], 'L':[], 'W':[]}
    for line in sql(profile['onlineWindowScope']['database'],query).splitlines():
        key, row=line.split('\t',1)
        groups[key].append(row)
    facts = archive_exceptions.facts(groups['A'])
    archives = []
    for line in groups['A']:
        fields = line.split('\t')
        archives.append('\t'.join(fields[i] for i in (0,5,3,4,11)))
    return dict(metadata(archives,groups['S'],groups['W']), archiveFacts=facts,
                signatureLinks=signature_links(groups['L'],groups['S']))


def wave_status(raw):
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE':
        return 'NOT_WAVE'
    def size(i):
        return int.from_bytes(raw[i:i+4],'little')
    if size(4)+8!=len(raw):
        return 'INVALID'
    i=12
    found=set()
    while i+8<=len(raw):
        found.add(raw[i:i+4])
        length=size(i+4)
        i+=8+length+(length%2)
    return 'CONSISTENT' if i==len(raw) and {b'fmt ',b'data'}<=found else 'INVALID'


def read_object(tar,obj):
    key=obj['sha256']
    need(digest(key),'REVIEW_OBJECT')
    item=tar.getmember('media/objects/sha256/'+key[:2]+'/'+key+'.bin')
    need(item.isreg() and item.size==obj['size'] and item.size<=64*1024**2,'REVIEW_OBJECT_SIZE')
    data=tar.extractfile(item).read()
    need(sha(data)==key,'REVIEW_OBJECT_HASH')
    return data


def signature_files(tar,live,links):
    summary=dict(signatures=len(links),source=0,image=0,copy=0,complete=0)
    checked=set()
    for row in links:
        count=0
        for role in ('source','image','copy'):
            if role not in row:
                continue
            path,key,size=row[role]
            obj=live.get(path)
            if not obj or obj['sha256']!=key or obj['size']!=size:
                continue
            if (key,size) not in checked:
                read_object(tar,obj)
                checked.add((key,size))
            summary[role]+=1
            count+=1
        summary['complete']+=int(count==3)
    return summary


def inspect_waves(tar,live,paths):
    counts=dict(total=0,unregistered=0,invalid=0,consistent=0,notWave=0,registeredInvalid=0,headerLonger=0)
    statuses={}
    for path,obj in live.items():
        if path not in paths and not (obj['key'].startswith('showroom/') and obj['key'].lower().endswith('.wav')):
            continue
        data=read_object(tar,obj)
        status=wave_status(data)
        statuses[path]=status
        counts['total']+=1
        counts['unregistered']+=int(path not in paths)
        counts[{'CONSISTENT':'consistent','INVALID':'invalid','NOT_WAVE':'notWave'}[status]]+=1
        if status=='INVALID':
            counts['registeredInvalid']+=int(path in paths)
            counts['headerLonger']+=int(int.from_bytes(data[4:8],'little')+8>len(data))
    return statuses,counts


def compare(tar, source, receipt):
    member=tar.getmember('media/versions.jsonl')
    need(member.isreg() and 0<member.size<=16*1024**2,'REVIEW_INDEX')
    raw=tar.extractfile(member).read()
    objects=receipt['objects']
    need(sha(raw)==objects['inventorySha256'],'REVIEW_INVENTORY')
    versions=[json.loads(row) for row in raw.splitlines()]
    need(len(versions)==objects['versionCount'] and all(v['kind']=='version' for v in versions),'REVIEW_COUNT')
    live={sha(v['key'].encode()):v for v in versions if v['bucket']=='yudao' and v['isLatest']}
    missing=[]
    for row in source['missing']:
        matches=sum(v['size']==row['expectedBytes'] and v['sha256']==row['sha256'] for v in versions)
        missing.append(dict({k:v for k,v in row.items() if k!='sha256'},matches=matches))
    paths={}
    for row in source['waves']:
        paths.setdefault(row['pathDigest'],[]).append(row)
    statuses,counts=inspect_waves(tar,live,paths)
    files=signature_files(tar,live,source['signatureLinks'])
    issues=[]
    for path,refs in paths.items():
        obj=live.get(path)
        if obj and any(r['size']==obj['size'] for r in refs):
            continue
        issue=dict(fileIds=[r['fileId'] for r in refs],registeredBytes=sorted({r['size'] for r in refs}),
                   status='MISSING',bytes=None)
        if obj:
            issue.update(status=statuses[path],bytes=obj['size'])
        issues.append(issue)
    return dict(missing=missing,waveIssues=issues,wavePaths=len(paths),versionsChecked=len(versions),
                waveInventory=counts,signatureFiles=files)


def observe_target(p):
    import online_replica as replica
    cap=p['capture']
    need(re.fullmatch('JOB-[a-f0-9]{10}',cap['job']) and cap['releaseTag']==p['tag'],'REVIEW_JOB')
    folder=TARGET/cap['job']
    replica.target_checks(folder)
    replica.directory(folder)
    need(replica.private(folder/'owner')==encode([cap['job'],p['tag']]),'REVIEW_OWNER')
    receipt=json.loads(replica.private(folder/'unsealed.json'))
    check_receipt(cap,receipt)
    f=folder/'payload.tar'
    stat=f.stat()
    need(f.resolve()==f and f.is_file() and stat.st_size==receipt['tarBytes']==cap['tarBytes']
         and stat.st_uid==0 and stat.st_nlink==1 and not stat.st_mode&0o077,'REVIEW_FILE')
    with tarfile.open(f,'r:') as tar:
        result=compare(tar,p['source'],receipt)
    after=f.stat()
    need((stat.st_ino,stat.st_mtime_ns,stat.st_size)==(after.st_ino,after.st_mtime_ns,after.st_size),'REVIEW_CHANGED')
    return result

_VERIFY = """
const c=require('node:crypto')
const [der,data,sig]=JSON.parse(require('node:fs').readFileSync(0,'utf8')).map(s=>Buffer.from(s,'base64'))
const pub=c.createPublicKey({key:der,type:'spki',format:'der'})
if(pub.asymmetricKeyType!=='ed25519'||!pub.export({type:'spki',format:'der'}).equals(der)||
   !c.verify(null,data,pub,sig))process.exit(1)
"""


def attestation(base,node,request,now):
    # Only the external custodian signs. The locally pinned key is never supplied by the browser.
    job=request['captureJobId']
    need(re.fullmatch('JOB-[a-f0-9]{10}',job),'REVIEW_JOB')
    files=[base/name for name in ('authority.spki',job+'.json',job+'.sig')]
    if not any(os.path.lexists(f) for f in files[1:]):
        return dict(state='ABSENT')
    def read(f,limit):
        need(f.resolve()==f.absolute() and f.is_file() and f.stat().st_nlink==1 and
             0<f.stat().st_size<=limit,'托管材料路径、大小或文件不完整')
        return f.read_bytes()
    key,raw,sig=[read(f,limit) for f,limit in zip(files,[44,16384,64])]
    args=[base64.b64encode(b).decode() for b in (key,raw,sig)]
    proc=subprocess.run([node,'-e',_VERIFY],input=encode(args),stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,timeout=10)
    need(proc.returncode==0,'未通过独立托管报告签名核对')
    def unique(pairs):
        need(len(dict(pairs))==len(pairs),'托管报告包含重复字段')
        return dict(pairs)
    doc=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    refs={'owner','custodyRef','verificationRef'}
    need(set(doc)==refs|{'binding','issuedAt','expiresAt','independent','isolated','verified'}
         and encode(doc['binding'])==encode(request) and doc['isolated'] is doc['independent'] is True
         and type(doc['verified']) is int and doc['verified']==request['signatureCount']>0
         and all(type(doc[k]) is int for k in ('issuedAt','expiresAt'))
         and doc['issuedAt']<=now<doc['expiresAt']<=doc['issuedAt']+86400
         and all(isinstance(doc[k],str) and re.fullmatch('[A-Za-z0-9_.-]{1,96}',doc[k]) for k in refs),
         '托管报告有效期、隔离范围、引用或签名集合不符')
    return dict(state='SIGNED',reportSha256=sha(raw),authoritySha256=sha(key),expiresAt=doc['expiresAt'])


def run_job(executor,job):
    import live_pair
    start=time.monotonic()
    env=executor.state['environments']['test']
    cap=validate(job['payload'],env['releaseTag'],executor.state['jobs'])
    tag=cap['releaseTag']
    package,_=executor.package(tag)
    need(all(package[k]==cap[k] for k in ('manifestSha256','packageSha256')),'发布包与采集版本不符')
    executor.step(job,'对照 .58 当前签名版本、档案记录和展厅音频登记')
    source=executor.runtime.call('test',SOURCE,tag=tag,backupKind='FULL',
                                 origin=live_pair.slot(env),fingerprint=cap['sourceFingerprint'],
                                 captureJobId=cap['job'])
    from archive_exceptions import classify
    review = classify('TEST58', source.pop('archiveFacts'), executor.root.parent/'private'/'archive-review',
                      executor.c['loginVerification']['nodePath'])
    need([r['archiveId'] for r in review] == [r['archiveId'] for r in source['missing']], 'ARCHIVE_SCOPE')
    binding=dict({k:cap[k] for k in DIGESTS},captureJobId=cap['job'],releaseTag=tag,
                 source='TEST58',target='ISOLATED59',inventorySha256=cap['objects']['inventorySha256'],
                 signatureCount=source['signatureCount'],collectionSha256=source['collectionSha256'],
                 versions=source['versions'])
    executor.step(job,'核对 .59 原始回执、附件库存和差异文件')
    proof=executor.runtime.call('backup',DEST,tag=tag,backupKind='FULL',capture=cap,source=source,
                                captureJobId=cap['job'])
    need(proof['signatureFiles']['signatures']==source['signatureCount'], 'REVIEW_SIGNATURE_SCOPE')
    executor.step(job,'核对独立托管报告与验签范围')
    auth=attestation(executor.root.parent/'private'/'recovery-evidence',
                     executor.c['loginVerification']['nodePath'],binding,int(time.time()))
    job['result']=dict(proof,state='BLOCKED',archiveReview=review,captureJobId=cap['job'],binding=binding,
                       bindingSha256=sha(encode(binding)),signatureCount=source['signatureCount'],
                       versionCount=len(source['versions']),attestation=auth,
                       recoveryPointIssued=False,elapsedMs=round(1000*(time.monotonic()-start)))
