"""No business writes. Storage readiness checks for a timed TEST58 drill."""
import datetime as dt
import hashlib
import json
import queue
import re
import secrets
import subprocess as sp
import threading
import time

from checkpoint import Window, object_policy, mysql_lock, redis_pause
from online_storage import mc_run, BUCKETS

DB = '\x60ruoyi-vue-pro\x60'
TABLE = DB + '.infra_release_migration'
BUCKET_SCOPE = sorted(list(BUCKETS.values())+['edhr-protected-storage'])
CACHE_PROBE = ('EVAL','return 17','0')


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def object_writers(cid):
    groups = mc_run(cid, 'mc admin group list admin --json', b'')
    check(all(json.loads(line)=={'status':'success'} for line in groups.splitlines()),'S3_GROUP')
    rows = mc_run(cid, 'mc admin user list admin --json', b'')
    result = {}
    for line in rows.splitlines():
        row = json.loads(line)
        user = row['accessKey']
        check(row['status']=='success' and row['userStatus']=='enabled' and user not in result
              and re.fullmatch('[A-Za-z0-9_.-]{3,100}',user)
              and re.fullmatch('[A-Za-z0-9_.-]{1,128}',row['policyName'])
              and not row.get('memberOf'), 'WRITER_LIST')
        result[user] = row['policyName']
    return result


def fingerprint(writers):
    return hashlib.sha256(json.dumps(writers, sort_keys=True).encode()).hexdigest()


def check_registry(writers, accounts, expected):
    check(len(writers)==5 and fingerprint(writers)==expected and
          all(writers.get(accounts[role]['user']) == accounts[role]['user'] for role in BUCKETS),
          'WRITER_MISMATCH')


def probe_s3(cid, accounts, denied):
    # UploadPart never initiates a multipart upload. Unknown upload ID cannot create an object.
    for role,bucket in BUCKETS.items():
        account = accounts[role]
        check(re.fullmatch('test58-'+role+'-[0-9a-f]{16}',account['user'])
              and re.fullmatch('[0-9a-f]{40}',account['secret']), 'S3_ACCOUNT')
        options = ('user = "'+account['user']+':'+account['secret']+'"\n').encode()
        key = 'checkpoint-probe-'+secrets.token_hex(16)
        url = 'http://127.0.0.1:9000/'+bucket+'/'+key+'?partNumber=1&uploadId='+secrets.token_hex(24)
        raw = mc_run(cid, '''
curl --disable --silent --max-time 2 --noproxy "*" --aws-sigv4 aws:amz:us-east-1:s3 \
--config - --request PUT --data-binary "" --write-out "%{response_code}" "'''+url+'"', options)
        if denied:
            check(raw.endswith(b'403') and b'<Code>AccessDenied</Code>' in raw, 'S3_NOT_DENIED')
        else:
            check(raw.endswith(b'404') and b'<Code>NoSuchUpload</Code>' in raw, 'S3_BASELINE_'+str(raw[-3:]))


def restrict_s3(cid, writers, job, window):
    check(re.fullmatch('JOB-[a-f0-9]{10}',job) and writers and writers==object_writers(cid),
          'WRITER_DRIFT')
    policy = 'checkpoint-'+job.lower()+'-'+secrets.token_hex(8)
    packet = (policy+'\n'+'\n'.join(sorted(writers))+'\n').encode()
    doc = object_policy(BUCKET_SCOPE,dt.datetime.now(dt.timezone.utc),window.end)
    mc_run(cid, '''
read -r name
cat > "$MC_CONFIG_DIR/deny.json"
mc admin policy list admin --json > "$MC_CONFIG_DIR/policies"
case "$(cat "$MC_CONFIG_DIR/policies")" in *"$name"*) exit 1 ;; esac
mc admin policy create admin "$name" "$MC_CONFIG_DIR/deny.json"
''', (policy+'\n'+json.dumps(doc)).encode())

    def restore():
        mc_run(cid, '''
read -r name
while read -r user; do
    mc admin user info admin "$user" --json > "$MC_CONFIG_DIR/user"
    case "$(cat "$MC_CONFIG_DIR/user")" in
      *"$name"*) mc admin policy detach admin "$name" --user "$user" </dev/null ;;
    esac
done
mc admin policy rm admin "$name"
''',packet)
        check(writers==object_writers(cid),'WRITERS_NOT_RESTORED')
    window.on_release('objects',restore)
    mc_run(cid, '''
read -r name
while read -r user; do
    mc admin policy attach admin "$name" --user "$user" </dev/null
    mc admin user info admin "$user" --json > "$MC_CONFIG_DIR/user"
    case "$(cat "$MC_CONFIG_DIR/user")" in *"$name"*) ;; *) exit 1 ;; esac
done
''',packet)
    check(window.seconds()>4,'S3_BUDGET')


def mysql(cid):
    return ['docker','exec','-i',cid,'mysql','--defaults-extra-file=/run/recovery/mysql-client.cnf',
            '--unbuffered','--skip-reconnect','--raw','-NB']


def sql(cid, statement, denied=False):
    result = sp.run(mysql(cid), input=statement.encode(),stdout=sp.PIPE,stderr=sp.PIPE,timeout=5)
    if denied:
        check(result.returncode!=0 and b'ERROR 1205' in result.stderr,'MYSQL_NOT_DENIED')
    else:
        check(result.returncode==0,'MYSQL_COMMAND')
    return result.stdout.decode().strip()


def probe_mysql(cid, denied):
    sql(cid,'SET SESSION lock_wait_timeout=1; START TRANSACTION; UPDATE '+TABLE+
        ' SET id=id WHERE 0; ROLLBACK;',denied)


def restrict_mysql(cid, window):
    check(sql(cid,'SELECT COUNT(*) FROM information_schema.innodb_trx')=='0','MYSQL_ACTIVE')
    proc = sp.Popen(mysql(cid),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL)
    rows=queue.Queue()

    def release():
        try:
            proc.stdin.close()
            check(proc.wait(timeout=3)==0,'MYSQL_RELEASE')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3)
            proc.stdout.close()

    window.on_release('mysql',release)
    check(window.seconds()>8,'MYSQL_BUDGET')
    proc.stdin.write((mysql_lock(window.seconds())+'\n').encode())
    proc.stdin.flush()
    thread=threading.Thread(target=lambda:rows.put(proc.stdout.readline()),daemon=True)
    thread.start()
    check(rows.get(timeout=3).strip().isdigit() and proc.poll() is None,'MYSQL_LOCK')
    check(sql(cid,'SELECT COUNT(*) FROM information_schema.innodb_trx')=='0','MYSQL_NOT_DRAINED')


class Redis:
    def __init__(self,cid,password):
        check(password and '\n' not in password and '\r' not in password,'REDIS_AUTH')
        self.auth=(password+'\n').encode()
        self.args=['docker','exec','-i',cid,'sh','-ec',
                   'read -r REDISCLI_AUTH; export REDISCLI_AUTH; exec redis-cli --raw "$@"','sh']

    def run(self,*args):
        result=sp.run(self.args+list(args),input=self.auth,stdout=sp.PIPE,stderr=sp.PIPE,timeout=4)
        check(result.returncode==0 and not result.stderr,'REDIS_CALL')
        return result.stdout.decode().strip()

    def pause(self,window):
        check(self.run(*CACHE_PROBE)=='17' and window.seconds()>7,'REDIS_BASELINE')
        self.start=time.monotonic()
        check(self.run(*redis_pause(4))=='OK','REDIS_PAUSE')
        # Do not issue global CLIENT UNPAUSE, which could cancel another owner's pause.
        window.on_release('redis', self.reopened)

    def check_pause(self):
        self.pending=sp.Popen(self.args+list(CACHE_PROBE),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL)
        self.pending.stdin.write(self.auth)
        self.pending.stdin.close()
        time.sleep(.25)
        check(self.pending.poll() is None and self.run('PING')=='PONG' and
              time.monotonic()-self.start<3,'REDIS_NOT_PAUSED')

    def reopened(self):
        if hasattr(self,'pending'):
            try:
                check(self.pending.wait(timeout=6)==0 and self.pending.stdout.read().strip()==b'17'
                      and time.monotonic()-self.start>=3.9,'REDIS_REOPEN')
            finally:
                if self.pending.poll() is None:
                    self.pending.kill()
                    self.pending.wait(timeout=3)
                self.pending.stdout.close()
        check(self.run(*CACHE_PROBE)=='17','REDIS_UNAVAILABLE')


def buckets(cid):
    listing = mc_run(cid, 'mc ls --json admin', b'')
    keys = [json.loads(line)['key'] for line in listing.splitlines()]
    check(sorted(keys)==sorted(name+'/' for name in BUCKET_SCOPE), 'BUCKET_DRIFT')


def policy_digest(cid, writers):
    policies = {}
    for name in sorted(set(writers.values())):
        doc = mc_run(cid, '''read -r policy
mc admin policy info admin "$policy" --policy-file "$MC_CONFIG_DIR/pol" >/dev/null
cat "$MC_CONFIG_DIR/pol"
''', (name+'\n').encode())
        policy = json.loads(doc)
        for statement in policy['Statement']:
            for field in ('Action', 'Resource'):
                statement[field] = sorted(statement[field])
        policies[name] = policy
    return fingerprint(policies)


class Drill:
    def __init__(self, db, cache, cid, accounts, expected, policies):
        self.policies = policies
        self.db, self.cache, self.cid = db, cache, cid
        self.accounts, self.expected = accounts, expected

    def baseline(self):
        buckets(self.cid)
        self.writers = object_writers(self.cid)
        check_registry(self.writers, self.accounts, self.expected)
        check(policy_digest(self.cid, self.writers)==self.policies, 'POLICY_DRIFT')
        probe_mysql(self.db, False)
        probe_s3(self.cid, self.accounts, False)
        check(self.cache.run(*CACHE_PROBE)=='17', 'CACHE_PROBE')

    def exercise(self, job, read, *, capture=None):
        cache = self.cache
        with Window(21) as window:
            restrict_s3(self.cid, self.writers, job, window)
            restrict_mysql(self.db, window)
            probe_mysql(self.db, True)
            probe_s3(self.cid, self.accounts, True)
            if capture:
                capture.pin(window)
            cache.pause(window)
            cache.check_pause()
            if capture:
                capture.capture(cache,window)
            rows = sql(self.db, 'SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ; '
                       'START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY; '
                       'SELECT COUNT(*) FROM '+TABLE+'; COMMIT;')
            check(rows.isdigit() and int(rows)>0 and cache.run('DBSIZE').isdigit(), 'READ_FAILED')
            buckets(self.cid)
            read()
            check(cache.pending.poll() is None and time.monotonic()-cache.start<3.8 and
                  window.seconds()>3, 'NO_OVERLAP')
            window.record.update(migrationRows=int(rows), writers=len(self.writers),
                                 readAt=dt.datetime.now(dt.timezone.utc).isoformat())
        return window.record


def members(containers, backend):
    active=[key for key,item in containers.items() if item.get('IPv4Address','').split('/')[0]=='172.29.235.27']
    others=[item.get('IPv4Address','').split('/')[0] for item in containers.values()
            if re.fullmatch(r'172\.29\.235\.(26|28|29|30|31|32)',item.get('IPv4Address','').split('/')[0])]
    check(active==[backend] and others in ([],['172.29.235.28']),'WRITER_NETWORK')
    return bool(others)


def prepare(profile, remote, address, opener):
    import online_storage
    from intruoyi_rehearsal_agent import source_redis_auth
    online_storage.validate(profile)
    scope = profile['onlineWindowScope']
    check(address=='172.29.235.27', 'ACTIVE_ADDRESS')
    for role, suffix in [('database','22'), ('minio','23'), ('redis','24')]:
        info = remote.inspect(profile[role])
        networks = info['NetworkSettings']['Networks']
        check(info['Id']==scope[role] and info['State']['Running'] and
              not info['NetworkSettings']['Ports'] and list(networks)==[profile['acceptanceNetwork']]
              and networks[profile['acceptanceNetwork']]['IPAddress']=='172.29.235.'+suffix,
              'STORAGE_DRIFT')
    network,=json.loads(remote.run(['docker','network','inspect',profile['acceptanceNetwork']]))
    present=members(network['Containers'],remote.inspect(profile['backend'])['Id'])
    if present:
        with opener.open('http://172.29.235.28:48081/actuator/release', timeout=2) as response:
            standby = json.load(response)
        check(standby.get('maintenance') is True and standby.get('activationState')=='closed'
              and standby.get('schedulingDisabled') is True and standby.get('consumersDisabled') is True,
              'STANDBY_ACTIVE')
    db = scope['database']
    allowed="('172.29.235.27','172.29.235.28')" if present else "('172.29.235.27')"
    check(sql(db, "SELECT COUNT(*) FROM information_schema.processlist WHERE id<>connection_id() "
                  "AND (substring_index(host,':',1) NOT IN "+allowed+" OR command<>'Sleep')")=='0',
          'UNEXPECTED_DB_CLIENT')
    check(sql(db, "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ruoyi-vue-pro' "
                  "AND table_type='BASE TABLE' AND engine<>'InnoDB'")=='0', 'NON_TRANSACTIONAL')
    cache = Redis(scope['redis'], source_redis_auth(profile, remote)['password'])
    # configure(..., allow_create=False) has just verified the protected file and live application.
    document = json.loads(online_storage.accounts_path(profile).read_text('utf-8'))
    check(document['minio']==scope['minio'], 'OBJECT_STORE_CHANGED')
    drill = Drill(db, cache, scope['minio'], document['accounts'], scope['writers'], scope['policies'])
    drill.baseline()
    return drill
