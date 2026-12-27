"""Signed TEST58 data-only rehearsal. Never a production or application recovery point."""
import base64
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import time

import online_acquisition as ac
from online_acquisition import encode, sha, need
import online_review as review

PREVIEW='data-preview'
RESTORE='data-restore'
ROUTES={'epoch-'+op:'backup' for op in (PREVIEW,RESTORE)}
SCOPE='TEST58_DATA_ONLY'
BUCKETS=['edhr-protected-storage','edhr-protected-storage-20260601','yudao']
IMAGES={'database':'sha256:f5da8fc4b539c8ff9005b316b41b09d99b6ef6cdf55b5abbfcfd40dd3547f845',
        'redis':'sha256:487efc0616382465781b8fdc3d6d1db449e6fd80ae23bf48432a2da6b6929908',
        'minio':'sha256:c4260bcf2c25b683e4f6e6ed6474f12c5c28dc8e375bfe0ecea7a5d3fbecbc04'}


def check_epoch(cap):
    review.check_receipt(cap,cap)
    w,s,m,r,o=[cap[k] for k in ('window','storage','mysql','redis','objects')]
    need(re.fullmatch('JOB-[a-f0-9]{10}',cap['job']) and cap['releaseTag']==w['releaseTag']
         and w['storage']==s and w['drained'] is w['reopened'] is True and 0<w['elapsedMs']<29000
         and s['outcome']=='released' and s['writers']==5 and s['migrationRows']>0
         and o['buckets']==BUCKETS and o['deleteMarkerCount']==0 and o['versionCount']>0
         and o['state']=='S3_EXPORTED_PENDING_RESTORE_PROOF' and m['tables']>0
         and r['databases']>0 and cap['fileCount']==o['uniqueContentCount']+len(ac.STATIC)
         and set(cap['blockers'])<=ac.ALLOWED,'DATA_WINDOW')
    def instant(value):
        v=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
        need(v.utcoffset()==dt.timedelta(0),'DATA_TIME')
        return v
    stamps=list(map(instant,[o['startedAt'],o['finishedAt'],w['issuedAt'],w['drainedAt'],s['startedAt'],
                             o['firstComparedAt'],m['startedAt'],m['pinnedAt'],r['startedAt'],r['finishedAt'],
                             o['lastComparedAt'],s['readAt'],s['releasedAt'],w['reopenedAt']]))
    need(stamps==sorted(stamps) and stamps[-1]<min(instant(s['expiresAt']),instant(w['expiresAt']))
         and (stamps[-1]-stamps[2]).total_seconds()<29
         and instant(m['pinnedAt'])<=instant(m['finishedAt'])<instant(cap['readbackAt']),'DATA_TIME')


def validate(action,payload,tag,jobs):
    need(action in (PREVIEW,RESTORE),'DATA_ACTION')
    extra={'previewJobId','candidateId','confirmation'} if action==RESTORE else set()
    need(extra<=payload.keys(),'DATA_PREVIEW_REQUIRED')
    cap=review.validate({k:v for k,v in payload.items() if k not in extra},tag,jobs)
    check_epoch(cap)
    related=[j for j in jobs if j['action'] in (PREVIEW,RESTORE) and j.get('releaseTag')==tag]
    need(not any(j['action']==RESTORE and j['status'] in ('running','succeeded','interrupted')
                 for j in related),'本版已有数据恢复任务，请核对原任务')
    if action==PREVIEW:
        return cap,None
    need(related and related[0]['action']==PREVIEW and related[0]['status']=='succeeded'
         and related[0]['target']=='test' and related[0]['id']==payload['previewJobId']
         and payload['confirmation']=='RESTORE '+related[0]['id'],'DATA_PREVIEW_MISMATCH')
    signed=related[0]['result']
    m=signed['manifest']
    need(m['scope']==SCOPE and m['captureJobId']==cap['job'] and m['previewJobId']==related[0]['id']
         and m['candidateId']==payload['candidateId'] and m['captureDigest']==sha(encode(cap))
         and m['expiresAt']>time.time(),'DATA_CANDIDATE_CHANGED')
    return cap,signed


def candidate(cap,job,proof,now):
    check_epoch(cap)
    need(re.fullmatch('JOB-[a-f0-9]{10}',job) and
         all(review.digest(proof[k]) for k in ('schemaDigest','dccDigest','targetFingerprint'))
         and proof['freeBytes']>=proof['requiredBytes']>0,'DATA_PREVIEW')
    manifest=dict(scope=SCOPE,kind='REHEARSAL',target='ISOLATED59',source='TEST58',backupKind='FULL',
                  captureJobId=cap['job'],previewJobId=job,releaseTag=cap['releaseTag'],
                  captureDigest=sha(encode(cap)),sourceFingerprint=cap['sourceFingerprint'],
                  images=IMAGES,buckets=BUCKETS,manifestDigest=cap['indexSha256'],
                  chainDigest=sha(encode([cap['indexSha256'],cap['sourceFingerprint'],cap['manifestSha256']])),
                  issuedAt=now,expiresAt=now+1800,tables=cap['mysql']['tables'],keys=cap['redis']['keys'],
                  versions=cap['objects']['versionCount'],**proof)
    return dict(manifest,candidateId=sha(encode(manifest)))


# The executor signs only its own preview. A separate key prevents technical
# rehearsal approval from being used as a custodian signature.
_SIGN="""
const fs=require('node:fs'),c=require('node:crypto')
const path=process.argv[1]
if(!fs.existsSync(path)){
 const pair=c.generateKeyPairSync('ed25519')
 fs.writeFileSync(path,pair.privateKey.export({type:'pkcs8',format:'der'}),{flag:'wx',mode:0o600})
}
const k=c.createPrivateKey({key:fs.readFileSync(path),type:'pkcs8',format:'der'})
if(k.asymmetricKeyType!=='ed25519') process.exit(1)
const data=fs.readFileSync(0)
if(process.argv[2]==='sign')process.stdout.write(c.sign(null,data,k).toString('base64'))
else if(!c.verify(null,data,c.createPublicKey(k),Buffer.from(process.argv[2],'base64')))process.exit(1)
"""


def _signature(manifest,node,base,mode):
    path=base/'test58-data-rehearsal.pk8'
    need(base.is_dir() and base.resolve()==base and not path.is_symlink()
         and ((mode=='sign' and not os.path.lexists(path)) or
              (path.is_file() and path.resolve()==path and path.stat().st_nlink==1)),'DATA_SIGNER')
    result=subprocess.run([node,'-e',_SIGN,str(path),mode],input=encode(manifest),
                          capture_output=True,timeout=15)
    need(result.returncode==0,'DATA_SIGNING')
    return result.stdout.decode('ascii')


def sign(manifest,node,base):
    signed=dict(manifest=manifest,signature=_signature(manifest,node,base,'sign'))
    verify(signed,node,base)
    return signed


def verify(signed,node,base):
    m=signed['manifest']
    need(m['scope']==SCOPE and m['kind']=='REHEARSAL' and m['target']=='ISOLATED59'
         and m['issuedAt']<=time.time()<m['expiresAt']==m['issuedAt']+1800
         and sha(encode({k:v for k,v in m.items() if k!='candidateId'}))==m['candidateId']
         and re.fullmatch('[A-Za-z0-9+/]{86}==',signed['signature']),'DATA_SIGNATURE')
    _signature(m,node,base,signed['signature'])


def records(rows,databases):
    values=[]
    seen=set()
    for row in rows:
        index=row['database']
        key,value=[base64.b64decode(row[k],validate=True) for k in ('key','value')]
        need(row['expires'] is None and type(index) is int and 0<=index<databases
             and (index,key) not in seen and value,'DATA_REDIS_ROW')
        seen.add((index,key))
        values.append((index,key,value))
    return values


def run_job(executor,job):
    action=job['action']
    cap,signed=validate(action,job['payload'],executor.state['environments']['test']['releaseTag'],
                        [row for row in executor.state['jobs'] if row['id']!=job['id']])
    tag=cap['releaseTag']
    package,manifest=executor.package(tag)
    need(all(package[k]==cap[k] for k in ('manifestSha256','packageSha256'))
         and manifest['releaseTag']==tag,'DATA_RELEASE')
    node=executor.c['loginVerification']['nodePath']
    base=executor.root.parent/'private'
    args=dict(tag=tag,backupKind='FULL',captureJobId=cap['job'],capture=cap)
    if action==PREVIEW:
        executor.step(job,'核对 .59 原包全部文件、数据库结构、引擎和目标空间')
        proof=executor.runtime.call('backup','epoch-'+action,previewJobId=job['id'],**args)
        import isolated_app
        proof['tableCase']=isolated_app.source_case(executor.state['environments']['test']['databaseIdentity'])
        job['result']=sign(candidate(cap,job['id'],proof,int(time.time())),node,base)
    else:
        verify(signed,node,base)
        m=signed['manifest']
        import isolated_app
        need(m.get('tableCase')==isolated_app.source_case(executor.state['environments']['test']['databaseIdentity']),
             '请重新预览并核对数据库表名规则')
        executor.step(job,'在 .59 独立空目录恢复并回读三项数据，保留原有环境',effects=True)
        result=executor.runtime.call('backup','epoch-'+action,previewJobId=m['previewJobId'],manifest=m,**args)
        need(result['job']==job['id'] and result['candidateId']==m['candidateId']
             and result['state']=='DATA_VERIFIED' and result['isolated'] is True
             and result['recoveryPointIssued'] is False
             and all(result[k]==m[k] for k in ('tables','keys','versions','targetFingerprint','chainDigest',
                                                'sourceFingerprint','manifestDigest')),'DATA_RESULT')
        job['result']=result
