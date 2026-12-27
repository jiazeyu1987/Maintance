"""Run only the application copy inside a shared, loopback-only network namespace."""
import base64
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import tarfile
import time
import online_data_agent as agent
import isolated_app as app
from online_acquisition import need,encode,sha,GIB,hash_stream
from online_replica import private,write,directory,run,now,isolated

ROLES=('minio','database','redis','backend','frontend')
NGINX="""server {
  listen unix:/run/ingress/app.sock;
  server_name localhost;
  root /usr/share/nginx/html;
  add_header Referrer-Policy no-referrer always;
  add_header Content-Security-Policy "connect-src 'self' ws://127.0.0.1:18085; img-src 'self' data: blob:; frame-src 'self' blob:; media-src 'self' blob:; form-action 'self'; object-src 'none'" always;
  location /admin-api/ {
    proxy_pass http://127.0.0.1:48081;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-Proto http;
    proxy_set_header X-Real-IP 127.0.0.1;
    proxy_read_timeout 100s;
  }
  location /yudao/ {
    limit_except GET { deny all; }
    proxy_pass http://127.0.0.1:48081/admin-api/infra/file/28/get/;
  }
  location / { try_files $uri $uri/ /index.html; }
}
"""


def check_images(items,images,tag):
    need(set(images)=={'frontend','backend'} and re.fullmatch(r'20\d\d(-\d\d){5}',tag)
         and all(re.fullmatch('sha256:[0-9a-f]{64}',v) for v in images.values()),'APP_DIGESTS')
    required={('intruoyi-'+k+':'+tag,'blobs/sha256/'+v[7:]) for k,v in images.items()}
    need(len(items)==2 and all(len(i['RepoTags'])==1 for i in items)
         and {(i['RepoTags'][0],i['Config']) for i in items}==required,'APP_TAR_BINDING')


def isolation(host,role,anchor):
    need(role in ROLES and re.fullmatch('[a-f0-9]{64}',anchor)
         and host['NetworkMode']==('none' if role=='minio' else 'container:'+anchor)
         and not host['Privileged'] and not host['PortBindings'] and not host['PublishAllPorts'],
         'APP_NETWORK')


def dispatch(p):
    start=time.monotonic()
    owner=app.identity(p['workflowJobId'])
    key=p['previewJobId']
    m=p['manifest']
    copy=p['copyReport']
    folder=agent.BASE/key
    directory(folder)
    need(key!=p['report']['previewJobId'] and
         private(folder/'binding.json')==encode(dict(manifest=m,job=copy['job'])) and
         private(folder/'verified.json')==encode(copy) and
         sha(private(folder/'rows.private.json'))==copy['rowCountsSha256'] and
         sha(private(folder/'mapping.private.jsonl'))==copy['mappingSha256'],'APP_VOLUME')
    root=folder/('application-'+owner)
    archive=root/'images.tar'
    tag=p['tag']
    images=m['appImages']
    need(re.fullmatch('[a-f0-9]{64}',p['imageSha256']) and 0<p['imageBytes']<4*GIB
         and folder.stat().st_dev==agent.ac.ROOT.stat().st_dev and
         shutil.disk_usage(folder).free>32*GIB and
         int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text('ascii'))[1])>7*1024**2,
         'APP_CAPACITY')
    if p['action']=='epoch-app-retry':
        return launch(p,root,start)
    if p['action'] in ('epoch-app-rebuild','epoch-app-resume'):
        return rebuild(p,root,start)
    # The finished DATA_ONLY target is never selected. Match each temporary engine by immutable ID and mount.
    engines={k:agent.check_server(folder,key,k) for k in ('database','redis')}
    isolated(folder,key)
    engines['minio']=private(folder/'container').decode()
    plan=encode(dict(owner=owner,copy=copy['job'],digest=p['imageSha256'],size=p['imageBytes'],
                     candidate=m['candidateId'],engines=engines,images=images))
    if p['action']=='epoch-app-stage':
        need(not os.path.lexists(root) and not os.path.lexists(folder/'activation'),'APP_OCCUPIED')
        root.mkdir(mode=0o700)
        directory(root)
        write(root/'plan.json',plan)
        return dict(owner=owner,path=str(archive),copy=copy['job'])
    directory(root)
    need(p['action']=='epoch-app-start' and private(root/'plan.json')==plan and
         archive.resolve()==archive and archive.is_file() and archive.stat().st_uid==0
         and archive.stat().st_nlink==1 and archive.stat().st_size==p['imageBytes'],'APP_STAGE')
    archive.chmod(0o600)
    with archive.open('rb') as src:
        need(hash_stream(src)==(p['imageBytes'],p['imageSha256']),'APP_IMAGE_BYTES')
    with tarfile.open(archive,'r:') as tar:
        check_images(json.load(tar.extractfile('manifest.json')),images,tag)
    existing=run('docker','image','ls','--no-trunc','--format','{{.Repository}}:{{.Tag}} {{.ID}}')
    previous=dict(x.split() for x in existing.splitlines())
    for role,image in images.items():
        name='intruoyi-'+role+':'+tag
        need(name not in previous or previous[name]==image,'APP_IMAGE_COLLISION')
    run('docker','image','load','--input',str(archive),timeout=900)
    for role,image in images.items():
        need(run('docker','image','inspect','--format','{{.Id}}','intruoyi-'+role+':'+tag)==image,'APP_IMPORTED')
    write(root/'images.ready',now().isoformat().encode())
    for role in ('database','redis'):
        need(agent.check_server(folder,key,role)==engines[role],'APP_ENGINE_CHANGED')
    isolated(folder,key)
    write(folder/'activation',plan)
    # Stop only this new copy's writers before re-opening their dedicated directories.
    for role in ('database','redis','minio'):
        cid=engines[role]
        need(run('docker','stop','--time','180',cid,timeout=210)==cid,'APP_STOP')
        need(run('docker','inspect','--format','{{.State.Status}} {{.State.ExitCode}}',cid)=='exited 0',
             'APP_SHUTDOWN_'+role.upper())
    write(root/'closed',now().isoformat().encode())
    return launch(p,root,start)


def properties(password,redis):
    result={
        'server.address':'127.0.0.1','server.port':'48081',
        'spring.data.redis.host':'127.0.0.1','spring.data.redis.port':'6379',
        'spring.data.redis.password':redis,'spring.data.redis.database':'1',
        'spring.quartz.properties.org.quartz.scheduler.instanceId':'drill'+secrets.token_hex(8),
        'spring.quartz.scheduler-name':'isolatedApp',
        'spring.quartz.properties.org.quartz.scheduler.instanceName':'isolatedApp',
        'spring.quartz.auto-startup':'false','spring.task.scheduling.enabled':'false',
        'spring.boot.admin.client.enabled':'false','yudao.captcha.enable':'false',
        'yudao.web.admin-ui.url':'http://127.0.0.1:18085',
        'showroom.release.public-website-origin':'http://127.0.0.1:18085',
        'dcc.signature.evidence.hmac-secret':secrets.token_hex(32),
        'dcc.signature.evidence.key-version':'isolated-'+secrets.token_hex(8),
        'yudao.dcc.viewer-token.hmac-secret':secrets.token_hex(32),
        'yudao.dcc.preview.onlyoffice.jwt-secret':secrets.token_hex(32),
        'yudao.dcc.download.encryption.policy-version':'isolated-v1',
        'yudao.dcc.download.encryption.key-id':'isolated-'+secrets.token_hex(8),
        'yudao.dcc.download.encryption.base64-key':base64.b64encode(secrets.token_bytes(32)).decode(),
        'yudao.dcc.download.encryption.artifact-directory':'/tmp/isolated-download',
        'yudao.dcc.project-code-recognition.version':'isolated-v1',
        'logging.file.name':'/tmp/isolated.log',
        'spring.flyway.enabled':'false','spring.liquibase.enabled':'false'}
    for kind in ('master','slave'):
        prefix='spring.datasource.dynamic.datasource.'+kind+'.'
        result[prefix+'url']='jdbc:mysql://127.0.0.1:3306/ruoyi-vue-pro?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=Asia/Shanghai'
        result[prefix+'username']='appdrill'
        result[prefix+'password']=password
    for setting in ('startup-sync','dcc-batch-recognition','dcc-nas-transfer','dcc-nas-permission-restore',
                    'showroom-release-auto-publish','showroom-product-cover-batch-resume',
                    'showroom-product-batch-narration-audio-auto-check','showroom-product-batch-narration-script-auto-check'):
        result['yudao.local-job-control.'+setting+'-enabled']='false'
    return ''.join(k+'='+v+'\n' for k,v in result.items()).encode()


def probe(cid,command,limit,reason):
    for _ in range(limit):
        status=run('docker','inspect','--format','{{.State.Running}}',cid)
        need(status=='true',reason+'_EXIT')
        result=sp.run(['docker','exec',cid,'sh','-ec',command],capture_output=True,timeout=12)
        if result.returncode==0:
            return result.stdout
        time.sleep(2)
    raise ValueError(reason+'_TIMEOUT')


def mysql(cid,statement):
    result=sp.run(['docker','exec','-i',cid,'mysql','--defaults-extra-file=/run/drill/client.cnf','-NB'],
                  input=statement.encode(),capture_output=True,timeout=60)
    need(result.returncode==0,'APP_SQL')
    return result.stdout.decode().strip()


def verify_role(root,role,cid,anchor,image,mounts,job):
    info,=json.loads(run('docker','inspect',cid))
    isolation(info['HostConfig'],role,anchor)
    need(info['Id']==cid and info['State']['Running'] and info['RestartCount']==0 and
         info['Image']==image and info['Config']['Labels'].get('intruoyi.app')==job and
         info['Name']=='/test58-app-'+job.lower()+'-'+role and
         {x['Destination']:(x['Source'],x['RW']) for x in info['Mounts']}==
         {dest:(str(path),rw) for dest,(path,rw) in mounts.items()},'APP_RUNTIME_'+role.upper())
    pid=info['State']['Pid']
    need(pid>1 and Path('/proc/'+str(pid)+'/ns/net').readlink()!=Path('/proc/1/ns/net').readlink(),
         'APP_HOST_NET')
    return Path('/proc/'+str(pid)+'/ns/net').readlink()


def activation_request(state,tag):
    need(state['protocol']=='intruoyi-quiescent-start-v2' and state['releaseTag']==tag
         and state['maintenance'] is True and state['startupReady'] is True
         and state['activationState']=='closed' and state['gxpAuditMode']=='DEVELOPMENT_DISABLED'
         and re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',state['instanceId']),
         'APP_ACTIVATION')
    return dict(instanceId=state['instanceId'],releaseTag=tag)


def launch(p,root,start):
    import http.client
    import socket
    folder=root.parent
    job=app.identity(p['workflowJobId'])
    images={**agent.IMAGES,**p['manifest']['appImages']}
    ids={}
    volumes={}
    settings=root/'settings'
    ingress=root/'ingress'
    control=root/'control'
    prior_job=job
    # All five processes use the same private loopback. No gateway or Docker DNS.
    def create(role,mounts,args,command):
        network='none' if role=='minio' else 'container:'+ids['minio']
        name='test58-app-'+job.lower()+'-'+role
        docker=['docker','run','-d','--pull=never','--label','intruoyi.app='+job,'--name',name,
                '--network',network,'--restart','no','--security-opt','no-new-privileges',
                '--memory',dict(minio='1g',database='7g',redis='512m',backend='5g',frontend='512m')[role],
                '--cpus','4' if role in ('database','backend') else '1',
                '--cap-drop','NET_RAW','--log-opt','max-size=20m','--log-opt','max-file=2']
        for dest,(path,rw) in mounts.items():
            need(path.resolve()==path and folder in path.parents and path.exists(),'APP_MOUNT')
            docker+=['--volume',str(path)+':'+dest+(':Z' if rw else ':ro,Z')]
        try:
            cid=run(*docker,*args,images[role],*command,timeout=100)
        except ValueError:
            raise ValueError('APP_CREATE_'+role.upper()) from None
        need(re.fullmatch('[a-f0-9]{64}',cid),'APP_ID')
        write(root/role,cid.encode())
        ids[role]=cid
        volumes[role]=mounts
        verify_role(root,role,cid,ids['minio'],images[role],mounts,job)
        return cid

    def check_all():
        namespaces={verify_role(root,k,cid,ids['minio'],images[k],volumes[k],prior_job if k in agent.IMAGES else job) for k,cid in ids.items()}
        info,=json.loads(run('docker','inspect',ids['minio']))
        path=Path('/proc')/str(info['State']['Pid'])/'net'
        devices={s.split(':',1)[0].strip() for s in (path/'dev').read_text().splitlines()[2:]}
        need(devices=={'lo'} and len(namespaces)==1 and not (path/'route').read_text().splitlines()[1:],
             'APP_ROUTING')
    if p['action']=='epoch-app-retry':
        prior_job=app.identity(p['resumeJobId'])
        prior=folder/('application-'+prior_job)
        db_folder=folder/('application-'+app.identity(p['rebuildJobId']))/'rebuild'
        for d in (prior,db_folder,prior/'settings',prior/'control'):
            directory(d)
        plan=json.loads(private(prior/'previous.json'))
        proof=json.loads(private(prior/'verified.json'))
        need(plan['copy']==p['copyJobId'] and plan['owner']==p['originalJobId']
             and plan['candidate']==p['manifest']['candidateId'] and plan['images']==p['manifest']['appImages']
             and plan['digest']==p['imageSha256'] and private(folder/'activation')==encode(plan)
             and all(proof[k]==p['copyReport'][k] for k in ('rows','tables','rowCountsSha256'))
             and sha(private(db_folder/'rows.private.json'))==proof['rowCountsSha256']
             and not os.path.lexists(prior/'frontend') and not os.path.lexists(prior/'ready.json')
             and not any((prior/'control').iterdir()) and not os.path.lexists(root)
             and shutil.disk_usage(folder).free>activation_budget(p['stagingMinimum'],p['dockerMinimum']),
             'APP_RETRY_PLAN')
        old=private(prior/'backend').decode()
        need(re.fullmatch('[a-f0-9]{64}',old),'APP_BACKEND_ID')
        failed,=json.loads(run('docker','inspect',old))
        need(failed['State']['Status']=='exited' and failed['State']['ExitCode']==1 and
             failed['Image']==images['backend'] and failed['Config']['Labels'].get('intruoyi.app')==prior_job
             and failed['Name']=='/test58-app-'+prior_job.lower()+'-backend','APP_BACKEND_OWNER')
        root.mkdir(mode=0o700)
        for d in (settings,ingress,control):
            d.mkdir(mode=0o700)
        grants=prior/'settings/grants'
        directory(grants)
        volumes.update({
          'minio':{'/data':(folder/'data',True),'/run/keys':(folder/'access',False),'/run/grants':(grants,False)},
          'database':{'/var/lib/mysql':(db_folder/'database-data',True),'/run/drill':(db_folder/'database-access',False)},
          'redis':{'/data':(folder/'redis-data',True),'/run/redis.conf':(prior/'settings/redis.conf',False)}})
        for k in volumes:
            ids[k]=private(prior/k).decode()
            need(re.fullmatch('[a-f0-9]{64}',ids[k]),'APP_RETRY_ID')
            write(root/k,ids[k].encode())
        check_all()
        storage=ids['minio']
        table_case=p['tableCase']
        need(mysql(ids['database'],'SELECT @@lower_case_table_names,@@event_scheduler;')=='1\tOFF',
             'APP_RETRY_SQL')
        prefix='drill'+prior_job[4:]
        config=settings/'application.properties'
        original=private(prior/'settings/application.properties').decode().splitlines()
        db_pass,=[x.split('=',1)[1] for x in original if x.startswith('spring.datasource.dynamic.datasource.master.password=')]
        redis_pass,=[x.split('=',1)[1] for x in original if x.startswith('spring.data.redis.password=')]
        need(all(re.fullmatch('[a-f0-9]{48}',s) for s in (db_pass,redis_pass)),'APP_CONFIG')
        write(config,properties(db_pass,redis_pass))
        write(settings/'nginx.conf',NGINX.encode())
    else:
        for d in (settings,ingress,control):
            d.mkdir(mode=0o700)
        db_pass,redis_pass,files_pass,edhr_pass=[secrets.token_hex(24) for _ in range(4)]
        config=settings/'application.properties'
        write(config,properties(db_pass,redis_pass))
        write(settings/'redis.conf',('bind 127.0.0.1\nport 6379\nrequirepass '+redis_pass+'\nsave ""\n').encode())
        (settings/'redis.conf').chmod(0o444)
        write(settings/'nginx.conf',NGINX.encode())
        grants=settings/'grants'
        grants.mkdir(mode=0o700)
        write(grants/'files',files_pass.encode())
        write(grants/'edhr',edhr_pass.encode())
        storage=create('minio',{'/data':(folder/'data',True),'/run/keys':(folder/'access',False),
                                '/run/grants':(grants,False)},
                       ['--add-host','host.docker.internal:127.0.0.1','--entrypoint','/bin/sh',
                        '-e','MINIO_BROWSER=off','-e','MINIO_UPDATE=off'],
                       ['-ec','export MINIO_ROOT_USER="$(cat /run/keys/user)" '
                        'MINIO_ROOT_PASSWORD="$(cat /run/keys/password)"; '
                        'exec minio server --address 127.0.0.1:9000 /data'])
        check_all()
        probe(storage,'curl -fsS --max-time 4 http://127.0.0.1:9000/minio/health/ready',45,'APP_STORAGE')
        prefix='drill'+job[4:]
        run('docker','exec',storage,'sh','-ec',
            'prefix='+prefix+'; export MC_HOST_copy="http://$(cat /run/keys/user):$(cat /run/keys/password)@127.0.0.1:9000"; '
            'for u in files edhr; do mc admin user add copy "$prefix$u" "$(cat /run/grants/$u)"; '
            'mc admin policy attach copy readonly --user "$prefix$u"; done; '
            'mc stat copy/yudao; mc stat copy/edhr-protected-storage-20260601')
        rebuilt=p['action'] in ('epoch-app-rebuild','epoch-app-resume')
        db_folder=database_folder(p,folder,root) if rebuilt else folder
        table_case=p['tableCase'] if rebuilt else p['manifest']['tableCase']
        database=create('database',{'/var/lib/mysql':(db_folder/'database-data',True),
                                    '/run/drill':(db_folder/'database-access',False)},[],
                       [agent.case_option(table_case),'--bind-address=127.0.0.1','--mysqlx=OFF','--skip-log-bin','--event-scheduler=OFF',
                        '--local-infile=OFF','--secure-file-priv=NULL','--max-allowed-packet=1G',
                        '--innodb-buffer-pool-size=3G','--innodb-redo-log-capacity=2G'])
        probe(database,'test "$(cat /proc/1/comm)" = mysqld && mysqladmin --defaults-extra-file=/run/drill/client.cnf ping',
              100,'APP_MYSQL')
        need(mysql(database,'SELECT @@lower_case_table_names;')==str(table_case),'APP_TABLE_CASE')
        schema=chr(96)+agent.DATABASE+chr(96)
        need(mysql(database,"SELECT @@super_read_only,@@event_scheduler,(SELECT COUNT(*) FROM information_schema.tables "
                   "WHERE table_schema='ruoyi-vue-pro' AND table_type='BASE TABLE');")==
             '0\tOFF\t'+str(p['copyReport']['tables']),'APP_SQL_SETTINGS')
        columns=mysql(database,'USE '+schema+'; DESCRIBE infra_file_config;')
        need({'config','id','deleted'}<={row.split()[0] for row in columns.splitlines()},'APP_CONFIG_SCHEMA')
        need(mysql(database,'USE '+schema+"; SELECT COUNT(*) FROM infra_file_config WHERE id=28 AND deleted=0 "
             "AND JSON_UNQUOTE(JSON_EXTRACT(config,'$.endpoint'))='http://host.docker.internal:9000' "
             "AND JSON_UNQUOTE(JSON_EXTRACT(config,'$.bucket'))='yudao';")=='1','APP_FILE_ORIGIN')
        mysql(database,"CREATE USER 'appdrill'@'127.0.0.1' IDENTIFIED BY '"+db_pass+"'; "
              "GRANT SELECT,INSERT,UPDATE,DELETE ON "+schema+".* TO 'appdrill'@'127.0.0.1';")
        redis=create('redis',{'/data':(folder/'redis-data',True),'/run/redis.conf':(settings/'redis.conf',False)},
                     [],['redis-server','/run/redis.conf'])
        probe(redis,'redis-cli ping | grep -q NOAUTH',45,'APP_REDIS')
        check_all()
    env=['INTRUOYI_RELEASE_CHECKPOINT_TARGET=test58','INTRUOYI_CHECKPOINT_FILES_USER='+prefix+'files',
         'INTRUOYI_RELEASE_MAINTENANCE=true','EDHR_S3_ENDPOINT=http://127.0.0.1:9000',
         'EDHR_S3_BUCKET=edhr-protected-storage-20260601','EDHR_S3_REGION=us-east-1',
         'EDHR_S3_RETENTION_MODE=COMPLIANCE','EDHR_S3_RETAIN_UNTIL_DAYS=7','EDHR_S3_REQUIRE_LEGAL_HOLD=true',
         'EDHR_S3_ACCESS_KEY='+prefix+'edhr','DCC_WORKFLOW_ZONE_ID=Asia/Shanghai','TZ=Asia/Shanghai']
    args=['--entrypoint','/bin/sh']+[item for e in env for item in ('-e',e)]
    backend=create('backend',{'/yudao-server/.release':(control,True),
                              '/run/app.properties':(config,False),'/run/grants':(grants,False)},args,
                   ['-ec','export INTRUOYI_CHECKPOINT_FILES_SECRET="$(cat /run/grants/files)" '
                    'EDHR_S3_SECRET_KEY="$(cat /run/grants/edhr)"; '
                    'exec java -Xms512m -Xmx3072m -Duser.timezone=Asia/Shanghai -jar app.jar '
                    '--spring.profiles.active=dev --spring.config.additional-location=file:/run/app.properties'])
    check_all()
    need('127.0.0.1' in [line.split()[0] for line in run('docker','exec',backend,'cat','/etc/hosts').splitlines()
                         if 'host.docker.internal' in line.split()[1:]],'APP_OBJECT_HOST')
    request=None
    deadline=time.monotonic()+600
    while time.monotonic()<deadline:
        need(run('docker','inspect','--format','{{.State.Running}}',backend)=='true','APP_BACKEND_EXIT')
        resp=sp.run(['docker','exec',storage,'curl','-fsS','--max-time','6',
                     'http://127.0.0.1:48081/actuator/release'],capture_output=True,timeout=12)
        if resp.returncode==0:
            state=json.loads(resp.stdout)
            need(state['releaseTag']==p['tag'] and state.get('activationState')!='failed','APP_BACKEND_VERSION')
            if state['startupReady'] is True:
                if request is None:
                    request=activation_request(state,p['tag'])
                    check_all()
                    path=control/('activate-'+request['instanceId']+'.json')
                    write(control/'request.tmp',encode(request))
                    os.link(control/'request.tmp',path)
                elif state['maintenance'] is False:
                    need(state['activationState']=='enabled' and state['instanceId']==request['instanceId']
                         and state['gxpAuditMode']=='DEVELOPMENT_DISABLED' and state.get('checkpoint'),
                         'APP_ACTIVATION_RESULT')
                    break
        time.sleep(3)
    else:
        raise ValueError('APP_BACKEND_TIMEOUT')
    health=json.loads(probe(storage,'curl -fsS --max-time 6 http://127.0.0.1:48081/actuator/health',40,'APP_HEALTH'))
    need(health['status']=='UP','APP_NOT_UP')
    frontend=create('frontend',{'/etc/nginx/conf.d/default.conf':(settings/'nginx.conf',False),
                                '/run/ingress':(ingress,True)},['--entrypoint','nginx'],['-g','daemon off;'])
    sock=ingress/'app.sock'
    for _ in range(60):
        if sock.is_socket():
            break
        time.sleep(.5)
    need(sock.is_socket() and sock.resolve()==sock and sock.stat().st_uid==0,'APP_INGRESS')
    sock.chmod(0o600)
    def get(path):
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as link:
            link.settimeout(10)
            link.connect(str(sock))
            link.sendall(('GET '+path+' HTTP/1.1\r\nHost: 127.0.0.1:18085\r\nConnection: close\r\n\r\n').encode())
            with http.client.HTTPResponse(link) as response:
                response.begin()
                need(response.status==200,'APP_HTTP')
                return response.read(65536)
    need(b'<html' in get('/').lower() and json.loads(get('/release-info.json'))['releaseTag']==p['tag'],
         'APP_FRONTEND_VERSION')
    check_all()
    report=dict(job=job,scope=app.SCOPE,tableCase=table_case,rowCountsSha256=p['copyReport']['rowCountsSha256'],copyJobId=p['copyJobId'],previewJobId=p['previewJobId'],
                releaseTag=p['tag'],images=p['manifest']['appImages'],isolated=True,publishedPorts=0,
                state='APP_READY',recoveryPointIssued=False,frontend=200,backend='UP',
                elapsedMs=round(1000*(time.monotonic()-start)),finishedAt=now().isoformat())
    write(root/'ready.json',encode(report))
    return report


def database_folder(p,folder,root):
    if p['action']=='epoch-app-resume':
        return folder/('application-'+app.identity(p['rebuildJobId']))/'rebuild'
    return root/'rebuild'


def activation_budget(staging,docker):
    need(type(staging) is int and type(docker) is int and min(staging,docker)>0,'APP_MINIMUM')
    return max(staging,32*GIB)+max(docker,4*GIB)


def confirm_database(new,key,copy):
    directory(new)
    cid=agent.check_server(new,key,'database')
    info,=json.loads(run('docker','inspect',cid))
    need(info['RestartCount']==0 and mysql(cid,'SELECT @@super_read_only,@@lower_case_table_names,@@event_scheduler;')
         =='1\t1\tOFF','APP_RESUME_READONLY')
    rows=json.loads(private(new/'rows.private.json'))
    need(sha(encode(rows))==copy['rowCountsSha256'] and len(rows)==copy['tables']
         and sum(rows.values())==copy['rows'],'APP_RESUME_DIGEST')
    quote=chr(96)
    db=quote+agent.DATABASE+quote
    tables=mysql(cid,"SELECT table_name FROM information_schema.tables WHERE table_schema='ruoyi-vue-pro' "
                     "AND table_type='BASE TABLE' ORDER BY table_name;").splitlines()
    need(sorted(tables)==sorted(rows) and all(re.fullmatch('[a-zA-Z0-9_]+',t) for t in tables),'APP_TABLES')
    for i in range(0,len(tables),20):
        batch=tables[i:i+20]
        nums=mysql(cid,'USE '+db+'; '+''.join('SELECT COUNT(*) FROM '+quote+t+quote+';' for t in batch))
        need(list(map(int,nums.splitlines()))==[rows[t] for t in batch],'APP_RESUME_ROWS')
    return {k:copy[k] for k in ('tables','rows','rowCountsSha256')}


def rebuild(p,root,start):
    # Only the previous, unactivated application copy is eligible. Never attach the data-only source.
    folder=root.parent
    owner=app.identity(p['originalJobId'])
    prior=folder/('application-'+owner)
    directory(prior)
    directory(prior/'control')
    plan=json.loads(private(prior/'plan.json'))
    copy=p['copyReport']
    images=p['manifest']['appImages']
    need(p['tableCase']==1 and 'tableCase' not in p['manifest'] and
         plan['owner']==owner and plan['copy']==copy['job'] and plan['digest']==p['imageSha256']
         and plan['candidate']==copy['candidateId'] and plan['images']==images and
         private(folder/'activation')==encode(plan) and not os.path.lexists(root),'APP_REBUILD_PLAN')
    def verify_old():
        need(not any((prior/'control').iterdir()) and not os.path.lexists(prior/'ready.json')
             and not os.path.lexists(prior/'frontend'),'APP_PREVIOUSLY_OPEN')
        ids={k:private(prior/k).decode() for k in ROLES if k!='frontend'}
        need(all(re.fullmatch('[a-f0-9]{64}',x) for x in ids.values()),'APP_REBUILD_ID')
        info,=json.loads(run('docker','inspect',ids['backend']))
        need(info['Name']=='/test58-app-'+owner.lower()+'-backend' and info['Image']==images['backend']
             and info['Config']['Labels'].get('intruoyi.app')==owner and info['State']['Status']=='exited'
             and info['State']['ExitCode']==1 and not info['State']['OOMKilled'],'APP_REBUILD_STATE')
        settings=prior/'settings'
        volumes={
          'minio':{'/data':(folder/'data',True),'/run/keys':(folder/'access',False),
                   '/run/grants':(settings/'grants',False)},
          'database':{'/var/lib/mysql':(folder/'database-data',True),'/run/drill':(folder/'database-access',False)},
          'redis':{'/data':(folder/'redis-data',True),'/run/redis.conf':(settings/'redis.conf',False)}}
        for k in volumes:
            verify_role(prior,k,ids[k],ids['minio'],agent.IMAGES[k],volumes[k],owner)
        need(mysql(ids['database'],'SELECT @@lower_case_table_names;')=='0','APP_CASE_SAME')
        for image in images.values():
            need(run('docker','image','inspect','--format','{{.Id}}',image)==image,'APP_IMAGE_CHANGED')
        return ids
    ids=verify_old()
    cap=p['capture']
    budget=activation_budget(p['stagingMinimum'],p['dockerMinimum'])
    resume=p['action']=='epoch-app-resume'
    new=database_folder(p,folder,root)
    key=app.identity(p['rebuildJobId']) if resume else p['workflowJobId']
    drive=agent.ac.ROOT
    engine=Path(run('docker','info','--format','{{.DockerRootDir}}'))
    need(drive.is_mount() and drive.resolve()==drive and run('findmnt','-no','FSTYPE','-T',str(drive)) in ('ext4','xfs')
         and drive in engine.resolve().parents and engine.stat().st_dev==drive.stat().st_dev,'APP_DRIVE')
    if resume:
        directory(new.parent)
        need(private(new.parent/'previous.json')==encode(plan) and not os.path.lexists(new.parent/'closed')
             and not os.path.lexists(new/'verified.json'),'APP_RESUME_PHASE')
    else:
        need(shutil.disk_usage(folder).free>cap['dataBytes']+cap['indexBytes']+budget+8*GIB,'APP_REBUILD_SPACE')
    need(shutil.disk_usage(folder).free>budget,'APP_ACTIVATION_SPACE')
    path,stamp=agent.archive_identity(cap) if resume else agent.payload(cap)
    with tarfile.open(path,'r:') as tar,tar.extractfile('recovery.sql.gz') as src:
        need(hash_stream(src)==(cap['mysql']['bytes'],cap['mysql']['sha256']),'APP_SQL_DIGEST')
    root.mkdir(mode=0o700)
    directory(root)
    write(root/'previous.json',encode(plan))
    if resume:
        verified=confirm_database(new,key,copy)
    else:
        new.mkdir(mode=0o700)
        write(new/'started',now().isoformat().encode())
        verified=agent.database(new,key,path,dict(p['manifest'],tableCase=1))
    need(all(verified[k]==copy[k] for k in ('tables','rows','rowCountsSha256'))
         and agent.archive_identity(cap)[1]==stamp and verify_old()==ids
         and shutil.disk_usage(folder).free>budget,'APP_REBUILD_VERIFY')
    cid=agent.check_server(new,key,'database')
    write(root/'verified.json',encode(dict(verified,finishedAt=now().isoformat())))
    for item in [cid,ids['database'],ids['redis'],ids['minio']]:
        need(run('docker','stop','--time','300',item,timeout=330)==item and
             run('docker','inspect','--format','{{.State.Status}} {{.State.ExitCode}}',item)=='exited 0',
             'APP_REBUILD_STOP')
    write(root/'closed',now().isoformat().encode())
    return launch(p,root,start)
