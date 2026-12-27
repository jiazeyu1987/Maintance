"""Data-only TEST58 rehearsal runtime. Installed by the operation gateway on .59."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import tarfile
import time

import online_acquisition as ac
import online_replica as replica
from online_data import IMAGES,BUCKETS,SCOPE,check_epoch,records,ROUTES
from online_acquisition import encode,sha,need,GIB
from online_replica import run,write,private

BASE=ac.ROOT/'test58-data-drills'
DATABASE='ruoyi-vue-pro'


def payload(cap):
    replica.target_checks(ac.TARGET/cap['job'])
    return archive_identity(cap)


def archive_identity(cap):
    folder=ac.TARGET/cap['job']
    replica.directory(folder)
    need(private(folder/'owner')==encode([cap['job'],cap['releaseTag']]),'DATA_OWNER')
    receipt=json.loads(private(folder/'unsealed.json'))
    need(encode(receipt)==encode({k:v for k,v in cap.items() if k not in ('elapsedMs','timings')}),
         'DATA_RECEIPT')
    f=folder/'payload.tar'
    st=f.stat()
    need(f.resolve()==f and f.is_file() and st.st_size==cap['tarBytes'] and st.st_uid==0
         and st.st_nlink==1 and not st.st_mode&0o077,'DATA_ARCHIVE')
    return f,[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns]


def inspect_target(cap,preview):
    need(re.fullmatch('JOB-[a-f0-9]{10}',preview),'DATA_PREVIEW_ID')
    f,identity=payload(cap)
    if os.path.lexists(BASE):
        replica.directory(BASE)
    need(not os.path.lexists(BASE/preview),'DATA_TARGET_OCCUPIED')
    names=set(run('docker','ps','-a','--format','{{.Names}}').splitlines())
    networks=set(run('docker','network','ls','--format','{{.Name}}').splitlines())
    need(not any(name in names|networks for name in resource_names(preview)),'DATA_RESOURCE_EXISTS')
    for image in IMAGES.values():
        need(run('docker','image','inspect','--format','{{.Id}}',image)==image,'DATA_ENGINE')
    available=int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text('ascii'))[1])
    need(available>10*1024**2,'DATA_RAM')
    free=shutil.disk_usage(f).free
    required=max(cap['minimumFreeBytes'],2*(cap['dataBytes']+cap['indexBytes'])+
                 2*cap['mediaBytes']+40*GIB)
    need(free>required,'DATA_CAPACITY')
    fingerprint=sha(encode(['ISOLATED59',preview,str(BASE),identity,IMAGES,
                            run('docker','info','--format','{{.ID}}'),run('findmnt','-no','SOURCE','-T',str(f))]))
    return dict(targetFingerprint=fingerprint,freeBytes=free,requiredBytes=required)


def resource_names(preview):
    need(re.fullmatch('JOB-[a-f0-9]{10}',preview),'DATA_RESOURCE_ID')
    return [prefix+preview.lower() for prefix in ('test58-sql-','test58-cache-','test58-archive-')]


def indexes(cap,f):
    entries=ac.read_tar(f)
    need(sha(encode(entries))==cap['indexSha256'] and len(entries)==cap['fileCount']
         and sum(x[1] for x in entries)==cap['payloadBytes'],'DATA_CHECKSUM')
    byname={row[0]:row[1:] for row in entries}
    for name,key in [('redis.jsonl','redis'),('recovery.sql.gz','mysql')]:
        need(byname[name]==[cap[key]['bytes'],cap[key]['sha256']],'DATA_PAYLOAD_DRIFT')
    with tarfile.open(f,'r:') as tar:
        data=tar.extractfile('media/versions.jsonl').read()
        need(sha(data)==cap['objects']['inventorySha256'],'DATA_INVENTORY')
        files=[json.loads(x) for x in data.splitlines()]
        need(len(files)==cap['objects']['versionCount'] and
             sum(v['size'] for v in files)==cap['objects']['totalVersionBytes'],'DATA_VOLUME')
        keys=set()
        protected=[]
        for item in files:
            key=item['sha256']
            name='media/objects/sha256/'+key[:2]+'/'+key+'.bin'
            need(item['kind']=='version' and item['bucket'] in BUCKETS[1:] and
                 'media/'+item['repositoryPath']==name and byname[name]==[item['size'],key],
                 'DATA_OBJECT')
            if item['bucket']==replica.BUCKET:
                replica.protection(item['headers'],replica.now())
                protected.append(item)
            else:
                need(item['versionId']=='null' and item['isLatest'] is True and
                     item['key'] not in keys and set(item['headers'])<={'content-type'},'DATA_VERSION')
                keys.add(item['key'])
        replica.validate_entries(protected)
        lines=tar.extractfile('redis.jsonl').read().splitlines()
        values=records([json.loads(line) for line in lines],cap['redis']['databases'])
        need(len(values)==cap['redis']['keys'],'DATA_REDIS_KEYS')
    return files,values


# mysqldump lists writable columns explicitly for tables with generated columns.
INSERT=re.compile(rb'^INSERT INTO `([A-Za-z0-9_]+)`(?: \(`[^`\x00\r\n]+`(?:, ?`[^`\x00\r\n]+`)*\))? VALUES \(')


def insert_table(line):
    match=INSERT.match(line)
    need(match and line.endswith((b');\n',b');\r\n',b');')),'DATA_INSERT')
    return match[1]


def schema(f,cap):
    # Read DDL and the command boundary of every mysqldump INSERT; no data or SQL in the report.
    with tarfile.open(f,'r:') as tar, gzip.GzipFile(fileobj=tar.extractfile('recovery.sql.gz')) as sql:
        structures={}
        counts={}
        table=None
        last=b''
        for line in sql:
            last=line
            if line.startswith(b'CREATE TABLE '):
                name=re.match(rb'^CREATE TABLE ' + bytes([96]) + rb'([A-Za-z0-9_]+)' + bytes([96]),line)
                need(name and table is None,'DATA_TABLE')
                table=name[1].decode('ascii')
                need(table not in structures,'DATA_DUPLICATE_TABLE')
                structures[table]=hashlib.sha256()
                counts[table]=0
            if table is not None:
                structures[table].update(line)
                if line.startswith(b')') and line.rstrip().endswith(b';'):
                    table=None
            if line.startswith(b'INSERT INTO '):
                name=insert_table(line).decode('ascii')
                need(name in counts,'DATA_INSERT')
                counts[name]+=1
        need(table is None and len(structures)==cap['mysql']['tables'] and last.startswith(b'-- Dump completed on '),
             'DATA_SCHEMA')
    ddl={k:v.hexdigest() for k,v in structures.items()}
    dcc={k:v for k,v in ddl.items() if k.startswith('dcc_')}
    need('dcc_controlled_file_signature' in dcc and 'infra_file' in ddl,'DATA_DCC')
    return dict(schemaDigest=sha(encode(ddl)),dccDigest=sha(encode([dcc,cap['mysql']['sha256'],
                cap['objects']['inventorySha256']])),insertDigest=sha(encode(counts)),
                tablesWithData=sum(v>0 for v in counts.values())),counts


def dispatch(p):
    cap=p['capture']
    action=p['action']
    need(action in ROUTES and p['profile']['environment']=='backup' and p['tag']==cap['releaseTag']
         and p['captureJobId']==cap['job'],'DATA_SCOPE')
    check_epoch(cap)
    preview=p['previewJobId']
    f,identity=payload(cap)
    target=inspect_target(cap,preview)
    if action=='epoch-data-preview':
        need(preview==p['workflowJobId'],'DATA_PREVIEW_ID')
        indexes(cap,f)
        shape,_=schema(f,cap)
        fresh=inspect_target(cap,preview)
        need(fresh['targetFingerprint']==target['targetFingerprint'] and payload(cap)[1]==identity,'DATA_DRIFT')
        return dict(fresh,**shape)
    manifest=p['manifest']
    need(manifest['scope']==SCOPE and manifest['previewJobId']==preview
         and manifest['captureDigest']==sha(encode(cap)) and manifest['expiresAt']>time.time()
         and manifest['targetFingerprint']==target['targetFingerprint']
         and manifest['images']==IMAGES and manifest['buckets']==BUCKETS,'DATA_BINDING')
    files,values=indexes(cap,f)
    need(payload(cap)[1]==identity and manifest['expiresAt']>time.time(),'DATA_PREVIEW_EXPIRED')
    return perform(p,cap,f,identity,files,values)


def resp(*args):
    def encoded(x):
        return b'$'+str(len(x)).encode()+b'\r\n'+x+b'\r\n'
    return b'*'+str(len(args)).encode()+b'\r\n'+b''.join(map(encoded,args))


def replies(data):
    out=[]
    offset=0
    while offset<len(data):
        end=data.index(b'\r\n',offset)
        kind,body=data[offset:offset+1],data[offset+1:end]
        offset=end+2
        if kind==b'+':
            out.append(body)
        elif kind==b':':
            out.append(int(body))
        else:
            need(kind==b'$' and body.isdigit(),'DATA_REDIS_PROTOCOL')
            n=int(body)
            need(data[offset+n:offset+n+2]==b'\r\n','DATA_REDIS_LENGTH')
            out.append(data[offset:offset+n])
            offset+=n+2
    return out


def check_server(folder,preview,role):
    cid=private(folder/role).decode()
    need(re.fullmatch('[a-f0-9]{64}',cid),'DATA_CONTAINER')
    info,=json.loads(run('docker','inspect',cid))
    name,location={'database':(resource_names(preview)[0],'/var/lib/mysql'),
                   'redis':(resource_names(preview)[1],'/data')}[role]
    host=info['HostConfig']
    need(info['Id']==cid and info['Name']=='/'+name and info['Image']==IMAGES[role]
         and info['Config']['Labels'].get('intruoyi.data')==preview and info['State']['Running']
         and host['NetworkMode']=='none' and not host['Privileged'] and not host['PortBindings']
         and not host['PublishAllPorts'] and list(info['NetworkSettings']['Networks'])==['none']
         and {m['Destination']:(m['Source'],m['RW']) for m in info['Mounts']}==
         {location:(str(folder/(role+'-data')),True),'/run/drill':(str(folder/(role+'-access')),False)},
         'DATA_ISOLATION')
    return cid


def case_option(value):
    need(type(value) is int and value in (0,1),'DATA_MYSQL_CASE')
    return '--lower-case-table-names='+str(value)


def engine(folder,preview,role,table_case=None):
    data=folder/(role+'-data')
    access=folder/(role+'-access')
    data.mkdir(mode=0o700)
    access.mkdir(mode=0o700)
    password=secrets.token_hex(32)
    mysql=role=='database'
    name=resource_names(preview)[0 if mysql else 1]
    volume='/var/lib/mysql' if mysql else '/data'
    args=['docker','run','-d','--pull=never','--name',name,'--label','intruoyi.data='+preview,
          '--network','none','--restart','no','--memory','7g' if mysql else '512m','--cpus','4' if mysql else '1',
          '--security-opt','no-new-privileges','-v',str(data)+':'+volume+':Z','-v',str(access)+':/run/drill:ro,Z']
    if mysql:
        write(access/'client.cnf',('[client]\nuser=root\npassword='+password+'\n').encode())
        write(access/'init',password.encode())
        # Files are accessible to the official entrypoint's mysql user inside this
        # one container. The host parent stays 0700 and never enters the archive.
        (access/'init').chmod(0o444)
        access.chmod(0o755)
        args+=['-e','MYSQL_ROOT_PASSWORD_FILE=/run/drill/init','-e','MYSQL_ROOT_HOST=localhost',
               IMAGES[role],case_option(table_case),'--skip-networking','--mysqlx=OFF','--skip-log-bin','--event-scheduler=OFF',
               '--local-infile=OFF','--secure-file-priv=NULL','--max-allowed-packet=1G',
               '--innodb-buffer-pool-size=3G','--innodb-redo-log-capacity=2G']
    else:
        write(access/'redis.conf',('port 0\nunixsocket /data/cache.sock\nunixsocketperm 700\nrequirepass '+password+'\nsave ""\n').encode())
        (access/'redis.conf').chmod(0o444)
        access.chmod(0o755)
        args+=[IMAGES[role],'redis-server','/run/drill/redis.conf']
    cid=run(*args,timeout=90)
    need(re.fullmatch('[a-f0-9]{64}',cid),'DATA_CREATE')
    write(folder/role,cid.encode())
    check_server(folder,preview,role)
    for _ in range(180):
        probe=(['sh','-ec','test "$(cat /proc/1/comm)" = mysqld && mysqladmin --defaults-extra-file=/run/drill/client.cnf ping']
               if mysql else ['sh','-ec','redis-cli -s /data/cache.sock ping | grep -q NOAUTH'])
        if sp.run(['docker','exec',cid]+probe,timeout=8,capture_output=True).returncode==0:
            return check_server(folder,preview,role),password
        time.sleep(1)
    raise ValueError('DATA_ENGINE_READY_'+role.upper())


def cache(folder,preview,values,databases):
    cid,password=engine(folder,preview,'redis')
    import socket
    sock=folder/'redis-data'/'cache.sock'
    need(sock.resolve()==sock and sock.is_socket(),'DATA_CACHE_SOCKET')
    def exchange(request):
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as link:
            link.settimeout(30)
            link.connect(str(sock))
            link.sendall(resp(b'AUTH',password.encode())+request+resp(b'QUIT'))
            with link.makefile('rb') as stream:
                data=stream.read(16*1024**2)
        rows=replies(data)
        need(rows[0]==rows[-1]==b'OK','DATA_CACHE_SESSION')
        return rows[1:-1]
    def select(db):
        return resp(b'SELECT',str(db).encode())
    def sizes():
        return exchange(b''.join(select(db)+resp(b'DBSIZE') for db in range(databases)))
    need(sizes()==[b'OK',0]*databases,'DATA_CACHE_EMPTY')
    request=b''.join(select(db)+resp(b'RESTORE',k,b'0',v) for db,k,v in values)
    need(exchange(request)==[b'OK',b'OK']*len(values),'DATA_CACHE_WRITE')
    back=exchange(b''.join(select(db)+resp(b'DUMP',k)+resp(b'PTTL',k) for db,k,v in values))
    need(back==[x for db,k,v in values for x in (b'OK',v,-1)],'DATA_CACHE_READBACK')
    need(sizes()==[x for i in range(databases) for x in (b'OK',sum(db==i for db,k,v in values))],
         'DATA_CACHE_COUNT')
    need(exchange(resp(b'SAVE'))==[b'OK'],'DATA_CACHE_SAVE')
    check_server(folder,preview,'redis')
    return len(values)


def compare_rows(tables,inserts,observed,manifest):
    expected=dict.fromkeys(tables,0)
    statements=expected.copy()
    for line in inserts:
        table,num=line.split('\t')
        need(table in expected and num.isdigit() and int(num)>0,'DATA_MYSQL_COUNT')
        expected[table]+=int(num)
        statements[table]+=1
    need(expected==observed and sha(encode(statements))==manifest['insertDigest']
         and sum(n>0 for n in observed.values())==manifest['tablesWithData'],'DATA_MYSQL_ROWS')
    return sum(observed.values())


def database(folder,preview,f,manifest):
    cid,_=engine(folder,preview,'database',manifest['tableCase'])
    cmd=['docker','exec','-i',cid,'mysql','--defaults-extra-file=/run/drill/client.cnf',
         '--max-allowed-packet=1G','--binary-mode','--local-infile=0','--skip-reconnect','-NB']
    def query(statement):
        result=sp.run(cmd,input=statement.encode(),capture_output=True,timeout=3600)
        need(result.returncode==0 and not result.stderr,'DATA_MYSQL_QUERY')
        return result.stdout.decode().splitlines()
    need(query("SELECT @@event_scheduler,@@skip_networking,(SELECT COUNT(*) FROM information_schema.schemata "
               "WHERE schema_name='ruoyi-vue-pro');")==['OFF\t1\t0'],'DATA_MYSQL_EMPTY')
    need(query('SELECT @@lower_case_table_names;')==[str(manifest['tableCase'])],'DATA_CASE_MISMATCH')
    counts=folder/'counts.private.tsv'
    with tarfile.open(f,'r:') as tar, gzip.GzipFile(fileobj=tar.extractfile('recovery.sql.gz')) as sql,\
            counts.open('xb') as output:
        os.chmod(counts,0o600)
        proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=output,stderr=sp.DEVNULL)
        deadline=time.monotonic()+16200
        total=0
        try:
            with proc.stdin:
                for line in sql:
                    proc.stdin.write(line)
                    total+=len(line)
                    if line.startswith(b'INSERT INTO '):
                        table=insert_table(line)
                        proc.stdin.write(b"SELECT '"+table+b"',ROW_COUNT();\n")
                    if total>256*1024**2:
                        need(shutil.disk_usage(folder).free>32*GIB and time.monotonic()<deadline,'DATA_SQL_BUDGET')
                        total=0
            need(proc.wait(timeout=600)==0,'DATA_MYSQL_IMPORT')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    check_server(folder,preview,'database')
    tables=query("SELECT table_name FROM information_schema.tables WHERE table_schema='ruoyi-vue-pro' "
                 "AND table_type='BASE TABLE' ORDER BY table_name;")
    need(len(tables)==manifest['tables'] and all(re.fullmatch('[a-zA-Z0-9_]+',t) for t in tables),
         'DATA_MYSQL_TABLES')
    quote=chr(96)
    observed={}
    for i in range(0,len(tables),30):
        batch=tables[i:i+30]
        nums=query('USE '+quote+DATABASE+quote+';\n'+
                   '\n'.join('SELECT COUNT(*) FROM '+quote+t+quote+';' for t in batch))
        need(len(nums)==len(batch),'DATA_MYSQL_SAMPLES')
        observed.update(zip(batch,map(int,nums)))
    rows=compare_rows(tables,private(counts).decode().splitlines(),observed,manifest)
    write(folder/'rows.private.json',encode(observed))
    query('SET GLOBAL super_read_only=ON;')
    need(query('SELECT @@global.super_read_only;')==['1'],'DATA_MYSQL_PROTECTION')
    return dict(rows=rows,tables=len(tables),rowCountsSha256=sha(encode(observed)))


def verify_inventory(files,mapping,observed):
    need(len(files)==len(mapping) and mapping==observed,'DATA_VERSION_LIST')
    return len(files)


def media(folder,preview,f,files):
    cid=replica.launch(folder,preview)
    run('docker','exec',cid,'sh','-ec',
        'for i in $(seq 1 60); do if curl -fsS --max-time 1 http://127.0.0.1:9000/minio/health/ready; '
        'then exit 0; fi; sleep .5; done; exit 1',timeout=70)
    client=replica.isolated(folder,preview)
    # Empty versioned targets receive new version IDs. Never touch or unhold a source object.
    for name in BUCKETS:
        run('docker','exec',cid,'sh','-ec',
            'export MC_HOST_isolated="http://$(cat /run/replica/user):$(cat /run/replica/password)@127.0.0.1:9000"; '
            'mc mb --with-lock isolated/'+name)
        need(client.empty_versioned(name),'DATA_BUCKET_NOT_EMPTY')
    mapping={}
    mapping_file=folder/'mapping.private.jsonl'
    with mapping_file.open('xb') as log,tarfile.open(f,'r:') as tar:
        os.chmod(mapping_file,0o600)
        for i,row in enumerate(reversed(files)):
            if i%128==0:
                need(shutil.disk_usage(folder).free>32*GIB,'DATA_MEDIA_CAPACITY')
                replica.isolated(folder,preview)
            bucket,key,size=row['bucket'],row['key'],row['size']
            path=folder/'upload'
            with tar.extractfile('media/'+row['repositoryPath']) as src,path.open('xb') as dest:
                os.chmod(path,0o600)
                shutil.copyfileobj(src,dest,1024**2)
            headers=row['headers'].copy()
            if bucket==replica.BUCKET:
                headers.update(replica.protection(headers,replica.now()))
            version=client.put_version(bucket,key,path,headers,size,row['sha256'])
            identity=(bucket,key,version)
            need(identity not in mapping,'DATA_VERSION_DUPLICATE')
            mapping[identity]=row['isLatest']
            log.write(encode([bucket,key,row['versionId'],version,row['isLatest'],row['sha256']])+b'\n')
            log.flush()
            response,meta=client.content(bucket,key,version)
            with response:
                need(response.status==200 and meta.get('x-amz-version-id')==version and
                     meta.get('content-length')==str(size) and ac.hash_stream(response)==(size,row['sha256']),
                     'DATA_MEDIA_HASH')
            for name,value in headers.items():
                if name==replica.LOCK+'retain-until-date':
                    need(replica.dt.datetime.fromisoformat(meta[name])>=replica.dt.datetime.fromisoformat(value),
                         'DATA_RETENTION')
                else:
                    need(meta.get(name)==value,'DATA_MEDIA_METADATA')
            path.unlink()
        os.fsync(log.fileno())
    observed={}
    for name in BUCKETS:
        client.multipart_empty(name)
        cursor,seen=None,set()
        while True:
            need(cursor not in seen and len(seen)<512,'DATA_MEDIA_CURSOR')
            seen.add(cursor)
            batch,cursor=client.versions(name,cursor)
            for row in batch:
                key=(name,row['key'],row['versionId'])
                need(row['kind']=='version' and key not in observed,'DATA_MEDIA_VERSION')
                observed[key]=row['isLatest']
            if cursor is None:
                break
    replica.isolated(folder,preview)
    return dict(versions=verify_inventory(files,mapping,observed),mappingSha256=sha(private(mapping_file)))


def perform(p,cap,f,identity,files,values):
    import concurrent.futures
    preview=p['previewJobId']
    manifest=p['manifest']
    started=time.monotonic()
    target=inspect_target(cap,preview)
    need(target['targetFingerprint']==manifest['targetFingerprint'] and
         manifest['candidateId']==sha(encode({k:v for k,v in manifest.items() if k!='candidateId'}))
         and manifest['kind']=='REHEARSAL' and manifest['target']=='ISOLATED59'
         and manifest['manifestDigest']==cap['indexSha256'] and manifest['expiresAt']>time.time(),'DATA_PREVIEW_CHANGED')
    BASE.mkdir(mode=0o700,exist_ok=True)
    replica.directory(BASE)
    folder=BASE/preview
    folder.mkdir(mode=0o700)
    replica.directory(folder)
    write(folder/'binding.json',encode(dict(manifest=manifest,job=p['workflowJobId'])))
    def step(name,fn,*args):
        start=time.monotonic()
        write(folder/(name+'.started'),replica.now().isoformat().encode())
        try:
            result=fn(folder,preview,*args)
            report=dict(result=result,elapsedMs=round((time.monotonic()-start)*1000),
                        finishedAt=replica.now().isoformat())
            write(folder/(name+'.json'),encode(report))
            return report
        except Exception as exc:
            reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[A-Z0-9_]{3,90}',str(exc)) else type(exc).__name__
            write(folder/(name+'.failed'),encode(dict(reason=reason,time=replica.now().isoformat())))
            raise ValueError('DATA_'+name.upper()+'_FAILED') from None
    # Separate volumes, credentials and namespaces. Always join both workers, including on failure.
    cache_result=step('cache',cache,values,cap['redis']['databases'])
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        db=pool.submit(step,'sql',database,f,manifest)
        objects=pool.submit(step,'objects',media,f,files)
        sql=db.result()
        storage=objects.result()
    for role in ('database','redis'):
        check_server(folder,preview,role)
    replica.isolated(folder,preview)
    need(payload(cap)[1]==identity,'DATA_INPUT_CHANGED')
    report=dict(job=p['workflowJobId'],captureJobId=cap['job'],previewJobId=preview,isolated=True,
                state='DATA_VERIFIED',recoveryPointIssued=False,keys=cache_result['result'],
                scope=manifest['scope'],releaseTag=cap['releaseTag'],elapsedMs=round((time.monotonic()-started)*1000),
                timings=dict(mysql=sql['elapsedMs'],redis=cache_result['elapsedMs'],minio=storage['elapsedMs']),
                **{k:manifest[k] for k in ('targetFingerprint','chainDigest','sourceFingerprint',
                                          'manifestDigest','candidateId')},**sql['result'],**storage['result'])
    write(folder/'verified.json',encode(report))
    return report
