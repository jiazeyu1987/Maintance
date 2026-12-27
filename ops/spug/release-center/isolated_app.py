"""Verified TEST58 online data to a dedicated application drill on .59."""
import re
import time
from pathlib import Path

import online_data as data
import online_review
from online_acquisition import encode, need, sha

PREVIEW='app-preview'
COPY='app-copy'
START='app-start'
REBUILD='app-rebuild'
RESUME='app-resume'
RETRY='app-retry'
ACTIONS=(PREVIEW,COPY,START,REBUILD,RESUME,RETRY)
SCOPE='TEST58_APP_COPY'


def identity(value):
    need(isinstance(value,str) and re.fullmatch('JOB-[0-9a-f]{10}',value),'APP_JOB')
    return value


def binding(cap,original,report):
    data.check_epoch(cap)
    identity(report['job'])
    identity(report['previewJobId'])
    need(original['scope']==data.SCOPE and original['target']=='ISOLATED59'
         and original['candidateId']==sha(encode({k:v for k,v in original.items() if k!='candidateId'}))
         and original['captureDigest']==sha(encode(cap)) and report['captureJobId']==cap['job']
         and report['state']=='DATA_VERIFIED' and report['isolated'] is True
         and report['recoveryPointIssued'] is False and report['rows']>0 and
         all(report[k]==original[k] for k in ('candidateId','previewJobId','captureJobId','releaseTag',
             'scope','manifestDigest','chainDigest','sourceFingerprint','targetFingerprint','tables','keys','versions')),
         'APP_RESTORE_PROOF')


def source_case(identity):
    parts=identity.split('\t')
    need(len(parts)==4 and parts[0]=='ruoyi-vue-pro' and parts[1] and parts[2]=='8.0.39'
         and parts[3] in ('0','1'),'APP_MYSQL_SOURCE')
    return int(parts[3])


def can_rebuild(row,request):
    return (row.get('action')==START and row.get('target')=='test' and row.get('status')=='failed'
            and row.get('id')==request.get('originalJobId') and row.get('error')=='APP_BACKEND_EXIT'
            and row.get('effectsStarted') and not row.get('resolution')
            and request.get('confirmation')=='REBUILD '+row['id']
            and all(row['payload'][k]==request[k] for k in ('captureJobId','restoreJobId','copyJobId',
                                                             'previewJobId','releaseTag','target','backupKind'))
            and [(x['env'],x['action']) for x in row['remoteOperations']]==
                [('backup','epoch-app-stage'),('backup','epoch-app-start')])


def can_resume(row,request):
    return (row.get('action')==REBUILD and row.get('target')=='test' and row.get('status')=='failed'
            and row['id']==request.get('rebuildJobId') and row.get('error')=='REPLICA_DISK'
            and row.get('effectsStarted') and not row.get('resolution')
            and request.get('confirmation')=='RESUME '+row['id']
            and all(request[k]==row['payload'][k] for k in ('copyJobId','previewJobId','restoreJobId',
                'captureJobId','originalJobId','releaseTag','target','backupKind'))
            and [(x['env'],x['action']) for x in row['remoteOperations']]==[('backup','epoch-app-rebuild')])


def can_restart(row,request):
    return (row.get('action')==RESUME and row.get('target')=='test' and row.get('status')=='failed'
            and row['id']==request.get('resumeJobId') and row.get('error')=='APP_BACKEND_EXIT'
            and row.get('effectsStarted') and not row.get('resolution')
            and request.get('confirmation')=='RETRY '+row['id']
            and all(request[k]==row['payload'][k] for k in ('copyJobId','previewJobId','restoreJobId',
                'captureJobId','originalJobId','rebuildJobId','releaseTag','target','backupKind'))
            and [(x['env'],x['action']) for x in row['remoteOperations']]==[('backup','epoch-app-resume')])


def recovery_owner(action,row,request):
    if action==RETRY:
        return can_restart(row,request) or recovery_owner(RESUME,row,
               dict(request,confirmation='RESUME '+request['rebuildJobId']))
    if action==REBUILD:
        return can_rebuild(row,request)
    if action==RESUME:
        return can_resume(row,request) or can_rebuild(row,dict(request,confirmation='REBUILD '+request['originalJobId']))
    return False


def validate(action,request,tag,jobs):
    need(action in ACTIONS,'APP_ACTION')
    extra={'restoreJobId'}
    if action==RETRY:
        identity(request.get('resumeJobId'))
        extra.add('resumeJobId')
    if action in (RETRY,RESUME):
        extra.add('rebuildJobId')
    if action in (REBUILD,RESUME,RETRY):
        extra.add('originalJobId')
    if action in (START,REBUILD,RESUME,RETRY):
        extra.update(('confirmation','copyJobId','previewJobId'))
    if action==COPY:
        extra.update(('confirmation','previewJobId','candidateId'))
    need(extra<=request.keys(),'APP_REQUEST')
    cap=online_review.validate({k:v for k,v in request.items() if k not in extra},tag,jobs)
    history=[j for j in jobs if j.get('releaseTag')==tag and j.get('target')=='test']
    def find(op,key):
        found=[j for j in history if j['action']==op and j['id']==identity(key)]
        need(len(found)==1 and found[0]['status']=='succeeded','APP_HISTORY')
        return found[0]['result']
    report=find(data.RESTORE,request['restoreJobId'])
    original=find(data.PREVIEW,report['previewJobId'])
    binding(cap,original['manifest'],report)
    need(request['restoreJobId']==report['job'],'APP_JOB')
    relevant=[j for j in history if j['action'] in ACTIONS]
    if action in (START,REBUILD,RESUME,RETRY):
        key=identity(request['copyJobId'])
        if action==RETRY:
            need(relevant and can_restart(relevant[0],request),'APP_RETRY_OWNER')
            relevant=relevant[1:]
        if action in (RETRY,RESUME):
            need(relevant and relevant[0]['action']==REBUILD and recovery_owner(action,relevant[0],request),'APP_RESUME_OWNER')
            relevant=relevant[1:]
        if action in (REBUILD,RESUME,RETRY):
            need(relevant and relevant[0]['action']==START and recovery_owner(action,relevant[0],request),'APP_FAILED_OWNER')
            relevant=relevant[1:]
        else:
            need(request['confirmation']=='START '+key,'APP_START_CONFIRM')
        need(relevant and relevant[0]['action']==COPY and relevant[0]['id']==key,'APP_COPY_BINDING')
        result=find(COPY,key)
        signed=find(PREVIEW,request['previewJobId'])
        m=signed['manifest']
        need(m['scope']==SCOPE and m['restoreJobId']==report['job']
             and m['previewJobId']==request['previewJobId'] and m['reportDigest']==sha(encode(report)),'APP_COPY')
        check_copy(result,report,m,key)
        return cap,original,report,(signed,result)
    need(not any(j['action']==COPY for j in relevant),'已有副本任务，请核实原结果')
    if action==PREVIEW:
        return cap,original,report,None
    key=request['previewJobId']
    need(relevant and relevant[0]['id']==key and request['confirmation']=='COPY '+identity(key),'APP_CONFIRM')
    signed=find(PREVIEW,key)
    m=signed['manifest']
    need(m['scope']==SCOPE and m['previewJobId']==key and m['restoreJobId']==report['job']
         and m['candidateId']==request['candidateId'] and m['expiresAt']>time.time(),'APP_EXPIRED')
    return cap,original,report,signed


def signature(signed,executor,scope):
    # Historical signatures authenticate provenance only. COPY needs its own live approval.
    m=signed['manifest']
    need(m['scope']==scope and m['candidateId']==sha(encode({k:v for k,v in m.items() if k!='candidateId'}))
         and re.fullmatch('[A-Za-z0-9+/]{86}==',signed['signature']),'APP_SIGNATURE')
    data._signature(m,executor.c['loginVerification']['nodePath'],executor.root.parent/'private',signed['signature'])


def run_job(executor,job):
    action=job['action']
    env=executor.state['environments']['test']
    cap,origin,report,signed=validate(action,job['payload'],env['releaseTag'],
        [j for j in executor.state['jobs'] if j['id']!=job['id']])
    signature(origin,executor,data.SCOPE)
    tag=cap['releaseTag']
    package,manifest=executor.package(tag)
    images={k:manifest['images'][k]['id'] for k in ('frontend','backend')}
    need(images==env['images'] and manifest['releaseTag']==tag and
         all(package[k]==cap[k] for k in ('manifestSha256','packageSha256')),'APP_PACKAGE')
    args=dict(tag=tag,backupKind='FULL',captureJobId=cap['job'],capture=cap,
              original=origin['manifest'],report=report)
    if action==PREVIEW:
        executor.step(job,'核对已恢复数据、应用包和独立空目录')
        proof=executor.runtime.call('backup','epoch-'+action,previewJobId=job['id'],**args)
        proof['tableCase']=source_case(env['databaseIdentity'])
        m=data.candidate(cap,job['id'],proof,int(time.time()))
        del m['candidateId']
        m.update(scope=SCOPE,restoreJobId=report['job'],reportDigest=sha(encode(report)),appImages=images)
        m['candidateId']=sha(encode(m))
        signed=dict(manifest=m,signature=data._signature(m,executor.c['loginVerification']['nodePath'],
                                                        executor.root.parent/'private','sign'))
        signature(signed,executor,SCOPE)
        job['result']=signed
        return
    if action in (START,REBUILD,RESUME,RETRY):
        return start_application(executor,job,args,package,manifest,images,*signed)
    signature(signed,executor,SCOPE)
    m=signed['manifest']
    need(m.get('tableCase')==source_case(env['databaseIdentity']),'请重新预览数据库表名规则')
    need(m['appImages']==images and m['reportDigest']==sha(encode(report)) and
         m['issuedAt']<=time.time()<m['expiresAt']==m['issuedAt']+1800,'APP_IMAGES')
    executor.step(job,'在 .59 从同一数据包复原独立应用副本，核对逐表行数和对象版本',effects=True)
    result=executor.runtime.call('backup','epoch-'+action,previewJobId=m['previewJobId'],manifest=m,**args)
    check_copy(result,report,m,job['id'])
    job['result']=result


def check_copy(result,report,m,job):
    need(result['job']==job and result['candidateId']==m['candidateId'] and
         result['previewJobId']==m['previewJobId']!=report['previewJobId']
         and result['state']=='DATA_VERIFIED' and result['scope']==SCOPE and
         all(result[k]==report[k] for k in ('tables','keys','versions','rows','rowCountsSha256',
            'isolated','chainDigest','sourceFingerprint','manifestDigest','captureJobId','releaseTag',
            'recoveryPointIssued')),'APP_DATA_DIFFERENCE')


def remote(p):
    import online_data_agent as agent
    cap,original,report=p['capture'],p['original'],p['report']
    binding(cap,original,report)
    source=agent.BASE/report['previewJobId']
    agent.replica.directory(source)
    need(agent.private(source/'verified.json')==encode(report) and
         agent.private(source/'binding.json')==encode(dict(manifest=original,job=report['job'])) and
         sha(agent.private(source/'rows.private.json'))==report['rowCountsSha256'] and
         sha(agent.private(source/'mapping.private.jsonl'))==report['mappingSha256'],'APP_ORIGINAL')
    for role in ('database','redis'):
        agent.check_server(source,report['previewJobId'],role)
    agent.replica.isolated(source,report['previewJobId'])
    key=identity(p['previewJobId'])
    need(key!=report['previewJobId'] and p['captureJobId']==cap['job'] and p['tag']==cap['releaseTag'],'APP_ORIGIN')
    if p['action'] in ('epoch-app-stage','epoch-app-start','epoch-app-rebuild','epoch-app-resume','epoch-app-retry'):
        import isolated_app_agent
        m=p['manifest']
        need(m['scope']==SCOPE and m['previewJobId']==key and m['restoreJobId']==report['job'] and
             m['reportDigest']==sha(encode(report)) and m['captureDigest']==sha(encode(cap)) and
             m['candidateId']==sha(encode({k:v for k,v in m.items() if k!='candidateId'})),'APP_BINDING')
        check_copy(p['copyReport'],report,m,identity(p['copyJobId']))
        return isolated_app_agent.dispatch(p)
    target=agent.inspect_target(cap,key)
    proof=dict(target,**{k:original[k] for k in ('schemaDigest','dccDigest','insertDigest','tablesWithData')})
    if p['action']=='epoch-'+PREVIEW:
        need(p['workflowJobId']==key,'APP_PREVIEW')
        return proof
    m=p['manifest']
    need(p['action']=='epoch-'+COPY and m['previewJobId']==key and m['scope']==SCOPE
         and m['reportDigest']==sha(encode(report)) and m['restoreJobId']==report['job']
         and m['captureDigest']==sha(encode(cap)) and m['expiresAt']>time.time()
         and all(m[k]==v for k,v in proof.items() if k!='freeBytes'),'APP_PLAN')
    path,stamp=agent.payload(cap)
    files,values=agent.indexes(cap,path)
    need(agent.payload(cap)[1]==stamp,'APP_INPUT_DRIFT')
    result=agent.perform(p,cap,path,stamp,files,values)
    check_copy(result,report,m,p['workflowJobId'])
    return result


def start_application(executor,job,args,package,manifest,images,signed,result):
    import subprocess
    import online_acquisition as ac
    signature(signed,executor,SCOPE)
    m=signed['manifest']
    need(m['appImages']==images and manifest['releaseSettings']['gxpAuditMode']=='DEVELOPMENT_DISABLED'
         and manifest['maintenanceProtocol']=='intruoyi-quiescent-start-v2',
         'APP_RELEASE_CONTRACT')
    archive=Path(package['directory']).resolve()/'images.tar'
    expected,=[f['sha256'] for f in manifest['files'] if f['name']=='images.tar']
    need(archive.is_file() and archive.resolve()==archive and archive.stat().st_nlink==1,'APP_BUNDLE')
    with archive.open('rb') as stream:
        size,digest=ac.hash_stream(stream)
    need(expected==digest and 0<size<4*ac.GIB,'APP_ARCHIVE')
    rt=executor.runtime
    key=identity(m['previewJobId'])
    owner=identity(job['id'])
    args.update(previewJobId=key,manifest=m,copyJobId=result['job'],copyReport=result,
                imageSha256=digest,imageBytes=size)
    table_case=source_case(executor.state['environments']['test']['databaseIdentity'])
    if job['action'] in (REBUILD,RESUME,RETRY):
        if job['action']==RETRY:
            args['resumeJobId']=identity(job['payload']['resumeJobId'])
        if job['action'] in (RETRY,RESUME):
            args['rebuildJobId']=identity(job['payload']['rebuildJobId'])
        cfg=executor.c['targets']['backup']
        args.update(stagingMinimum=cfg['minimumStagingFreeBytes'],dockerMinimum=cfg['minimumDockerFreeBytes'])
        need(table_case==1 and 'tableCase' not in m,'APP_CASE_REQUIRED')
        executor.step(job,'核对未开放的副本并重试应用进程' if job['action']==RETRY else
                      '复核只读新库并续启应用' if job['action']==RESUME else
                      '以源端表名规则重建独立数据库，逐表核对后续启应用',effects=True)
        report=rt.call('backup','epoch-'+job['action'],originalJobId=identity(job['payload']['originalJobId']),
                       tableCase=table_case,**args)
        need(report['tableCase']==table_case and report['rowCountsSha256']==result['rowCountsSha256'],
             'APP_REBUILT_ROWS')
        return finish(job,owner,report,images,result,args)
    need(m.get('tableCase')==table_case,'APP_CASE_REQUIRED')
    executor.step(job,'核实应用副本归属，预留独立应用目录',effects=True)
    stage=rt.call('backup','epoch-app-stage',**args)
    path=ac.ROOT/'test58-data-drills'/key/('application-'+owner)/'images.tar'
    need(stage==dict(owner=owner,path=path.as_posix(),copy=result['job']),'APP_STAGE')
    ac.check_route(rt.profile('backup'),'epoch-app-start')
    executor.step(job,'传输原包镜像，保持服务版本不变',effects=True)
    sent=subprocess.run(['scp',*rt.ssh_options(),str(archive),'root@172.30.30.59:'+path.as_posix()],
                        capture_output=True,timeout=1200)
    need(sent.returncode==0,'APP_UPLOAD')
    executor.step(job,'启动专用副本及前后端，核对隔离、镜像、版本和健康',effects=True)
    report=rt.call('backup','epoch-app-start',**args)
    finish(job,owner,report,images,result,args)


def finish(job,owner,report,images,result,args):
    need(report['job']==owner and report['copyJobId']==result['job'] and report['images']==images
         and report['scope']==SCOPE and report['isolated'] is True and report['state']=='APP_READY'
         and report['frontend']==200 and report['backend']=='UP' and report['releaseTag']==args['tag']
         and report['recoveryPointIssued'] is False and report['publishedPorts']==0,'APP_RESULT')
    job['result']=report
