"""Online TEST logical exports. Payloads remain unsealed until verified by the caller."""
import base64
import datetime as dt
import gzip
import hashlib
import json
import os
import queue
import re
import subprocess as sp
import threading
import time

from window_clients import check, sql


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def exclusive(path):
    return os.fdopen(os.open(str(path), os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600), 'wb')


def persist(path, content):
    with exclusive(path) as out:
        out.write(content)
        out.flush()
        os.fsync(out.fileno())


# Explicit ceilings prevent a long single-threaded Redis scan in a write window.
_READ = """local n=redis.call('DBSIZE')
if n>2048 then return redis.error_reply('key limit') end
local rows={}
local cursor='0'
local bytes=0
repeat
 local batch=redis.call('SCAN',cursor,'COUNT',128)
 cursor=batch[1]
 for _,k in ipairs(batch[2]) do
  local v=redis.call('DUMP',k)
  local expiry=redis.call('PEXPIRETIME',k)
  if not v or expiry==-2 then return redis.error_reply('expired') end
  bytes=bytes+#k+#v
  if bytes>4194304 or #rows>=2048 then return redis.error_reply('byte limit') end
  table.insert(rows,{k,v,expiry})
 end
until cursor=='0'
return {n,rows}"""


def cache_snapshot(cache, path, window):
    def active():
        check(window.record.get('outcome')=='active' and window.seconds()>2 and
              cache.pending.poll() is None and time.monotonic()-cache.start<3.6, 'REDIS_WINDOW')
    active()
    count = cache.run('CONFIG','GET','databases').splitlines()
    check(len(count)==2 and count[0]=='databases' and 0<int(count[1])<=64,'REDIS_DATABASES')
    size = cache.run('INFO','memory')
    memory = re.search(r'(?m)^used_memory:(\d+)\r?$',size)
    check(memory and int(memory[1])<16*1024**2,'REDIS_SIZE')
    start = stamp()
    commands = ''.join('SELECT %d\nEVAL_RO %s 0\n' % (i,json.dumps(_READ)) for i in range(int(count[1])))
    reply = sp.run(cache.args+['--json'],input=cache.auth+commands.encode('ascii'),
                   stdout=sp.PIPE,stderr=sp.PIPE,timeout=2)
    active()
    raw = reply.stdout.splitlines()
    check(reply.returncode==0 and not reply.stderr and len(raw)==int(count[1])*2,'REDIS_CAPTURE')
    rows = []
    for index in range(int(count[1])):
        check(raw[2*index]==b'"OK"','REDIS_SELECT')
        data = json.loads(raw[2*index+1].decode('latin1'))
        check(isinstance(data,list) and len(data)==2 and data[0]==len(data[1]),'REDIS_INVENTORY')
        seen = set()
        for key, value, expires in data[1]:
            check(key not in seen and value and type(expires) is int and expires>=-1,'REDIS_RECORD')
            seen.add(key)
            rows.append(dict(database=index,key=base64.b64encode(key.encode('latin1')).decode(),
                             value=base64.b64encode(value.encode('latin1')).decode(),
                             expires=None if expires==-1 else expires/1000))
    content = b''.join(json.dumps(item,sort_keys=True).encode('ascii')+b'\n' for item in rows)
    active()
    persist(path,content)
    active()
    return dict(startedAt=start,finishedAt=stamp(),databases=int(count[1]),keys=len(rows),
                sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))


class DatabaseDump:
    """Block the export stream until the caller has witnessed its live read view."""
    def __init__(self, cid, path):
        self.cid, self.path = cid, path
        self.proc = None
        self.ready = queue.Queue()
        self.resume = threading.Event()
        self.done = threading.Event()
        self.complete = False
        self.cancelled = False

    def __enter__(self):
        self.file = exclusive(self.path)
        return self

    def _stream(self):
        try:
            with gzip.GzipFile(fileobj=self.file,mode='wb',compresslevel=1,mtime=0,filename='') as output:
                prefix = b''
                first = True
                tail = b''
                while True:
                    data = self.proc.stdout.read1(256*1024)
                    if not data:
                        break
                    if first:
                        prefix = (prefix+data)
                        if b'\nINSERT INTO ' in prefix:
                            first = False
                            self.ready.put(True)
                            self.resume.wait(60)
                            check(self.resume.is_set() and not self.cancelled,'DUMP_NOT_RELEASED')
                        prefix = prefix[-32:]
                    output.write(data)
                    tail = (tail+data)[-512:]
            check(not first and re.search(rb'\n-- Dump completed on [0-9: -]+\s*$',tail),'DUMP_INCOMPLETE')
            self.file.flush()
            os.fsync(self.file.fileno())
            self.complete = True
        except Exception as exc:
            self.error = exc
            self.ready.put(False)
        finally:
            self.done.set()

    def pin(self, window):
        check(self.proc is None and window.seconds()>=4,'DUMP_WINDOW')
        self.started = stamp()
        count = sql(self.cid, "SELECT COUNT(*), COALESCE(SUM(ENGINE='InnoDB'),0) "
                    "FROM information_schema.tables WHERE table_schema='ruoyi-vue-pro'")
        total,innodb = map(int,count.split())
        check(total>0 and total==innodb,'DUMP_ENGINE')
        self.tables = total
        self.proc = sp.Popen(['docker','exec',self.cid,'mysqldump',
             '--defaults-extra-file=/run/recovery/mysql-client.cnf','--single-transaction',
             '--max-allowed-packet=1G','--quick','--skip-lock-tables','--no-tablespaces','--set-gtid-purged=OFF','--hex-blob',
             '--triggers','--routines','--events','--comments','--dump-date',
             '--default-character-set=utf8mb4','--databases','ruoyi-vue-pro'],
             stdout=sp.PIPE,stderr=sp.DEVNULL)
        self.worker = threading.Thread(target=self._stream,daemon=True)
        self.worker.start()
        check(self.ready.get(timeout=3),'DUMP_STREAM')
        query = """SELECT t.PROCESSLIST_ID, e.EVENT_ID
            FROM performance_schema.threads t JOIN performance_schema.events_transactions_current e
              ON e.THREAD_ID=t.THREAD_ID
            JOIN information_schema.innodb_trx x ON x.trx_mysql_thread_id=t.PROCESSLIST_ID
            JOIN performance_schema.session_connect_attrs a ON a.PROCESSLIST_ID=t.PROCESSLIST_ID
            WHERE e.STATE='ACTIVE' AND e.ISOLATION_LEVEL='REPEATABLE READ'
              AND a.ATTR_NAME='program_name' AND a.ATTR_VALUE='mysqldump'
              AND t.PROCESSLIST_HOST='localhost' AND t.PROCESSLIST_DB='ruoyi-vue-pro'"""
        pairs = sql(self.cid,query).split()
        check(len(pairs)==2 and self.proc.poll() is None and not self.done.is_set()
              and window.seconds()>2,'DUMP_READ_VIEW')
        self.proof = dict(startedAt=self.started,pinnedAt=stamp(),connection=int(pairs[0]),
                          transaction=int(pairs[1]),tables=self.tables)
        return self.proof.copy()

    def finish(self):
        check(hasattr(self,'proof') and not self.resume.is_set(),'DUMP_NOT_PINNED')
        self.resume.set()
        check(self.done.wait(14400),'DUMP_TIMEOUT')
        if hasattr(self,'error'):
            raise self.error
        check(self.proc.wait(timeout=10)==0 and self.complete,'DUMP_EXIT')
        self.file.close()
        digest = hashlib.sha256()
        with self.path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024**2),b''):
                digest.update(chunk)
        return dict(self.proof,finishedAt=stamp(),sha256=digest.hexdigest(),bytes=self.path.stat().st_size)

    def __exit__(self, exc_type, exc_value, traceback):
        self.cancelled = True
        self.resume.set()
        try:
            if self.proc:
                if self.proc.poll() is None:
                    self.proc.kill()
                self.proc.wait(timeout=5)
                self.worker.join(timeout=5)
                check(not self.worker.is_alive(),'DUMP_CLEANUP')
                self.proc.stdout.close()
        finally:
            self.file.close()


class StagedObjects:
    """Bind the pre-copy to both the protected replica and the in-window listings."""
    def __init__(self, client, folder, archive_digest, guard):
        self.client, self.guard = client, guard
        self.target = folder/'media'
        self.archive_digest = archive_digest
        self.receipt = None

    def observe(self):
        from window_clients import BUCKET_SCOPE
        from online_storage import ARCHIVE
        import xml.etree.ElementTree as ET
        self.guard()
        files = {}
        with self.client._get('') as response:
            names = [n.text for n in ET.fromstring(response.read()).iter() if n.tag.endswith('}Name')]
        check(sorted(names)==BUCKET_SCOPE,'BUCKET_DRIFT')
        for name in BUCKET_SCOPE:
            self.client.multipart_empty(name)
            with self.client._get(name,params=[('versioning','')]) as response:
                versioning = [n.text for n in ET.fromstring(response.read()).iter() if n.tag.endswith('}Status')]
            check(versioning==([] if name=='yudao' else ['Enabled']),'BUCKET_MODE')
            cursor, cursors, entries = None, set(), []
            while True:
                self.guard()
                check(cursor not in cursors and len(cursors)<512,'OBJECT_CURSOR')
                cursors.add(cursor)
                batch,cursor = self.client.versions(name,cursor)
                entries.extend(batch)
                if cursor is None:
                    break
            if name==ARCHIVE:
                check(self.client.replica_configuration(name,'object-lock')['enabled'] and entries,'ARCHIVE_LOCK')
            elif name=='yudao':
                check(entries and all(e['kind']=='version' and e['versionId']=='null' and
                                      e['isLatest'] for e in entries),'ORDINARY_VERSION')
            else:
                check(not entries,'LEGACY_BUCKET_NOT_EMPTY')
            files[name] = entries
        self.guard()
        return files

    def prepare(self):
        from formal_s3_export import export_s3_versions
        from online_storage import ARCHIVE
        from window_clients import BUCKET_SCOPE
        if os.path.lexists(self.target):
            raise FileExistsError('MEDIA_EXISTS')
        self.started = stamp()
        self.inventory = self.observe()
        result = export_s3_versions(self.client,BUCKET_SCOPE,self.target,guard=self.guard)
        raw = (self.target/'versions.jsonl').read_bytes()
        check(hashlib.sha256(raw).hexdigest()==result['inventorySha256'],'INVENTORY_CHANGED')
        rows = {name:[] for name in BUCKET_SCOPE}
        digest = hashlib.sha256()
        for line in raw.splitlines():
            item = json.loads(line)
            entry = {k:item[k] for k in ('kind','key','versionId','isLatest','lastModified','etag','size')}
            rows[item['bucket']].append(entry)
            check(not any(k.startswith('x-amz-server-side-encryption') for k in item['headers']),
                  'UNSUPPORTED_ENCRYPTION')
            if item['bucket']==ARCHIVE:
                locks = {k:v for k,v in item['headers'].items() if k.startswith('x-amz-object-lock-')}
                check(locks.get('x-amz-object-lock-legal-hold')=='ON' and
                      locks.get('x-amz-object-lock-mode')=='COMPLIANCE','HOLD_CHANGED')
                digest.update(json.dumps([entry,(entry['size'],item['sha256']),locks],sort_keys=True).encode()+b'\n')
        check(rows==self.inventory and digest.hexdigest()==self.archive_digest,'OBJECT_DRIFT')
        self.receipt = dict(result,archiveSha256=digest.hexdigest(),startedAt=self.started,finishedAt=stamp())

    def compare(self):
        check(self.receipt and self.observe()==self.inventory,'OBJECT_DRIFT')
        return stamp()


class LogicalWindow:
    def __init__(self, db, folder, stage):
        self.dump = DatabaseDump(db,folder/'recovery.sql.gz')
        self.redis_path = folder/'redis.jsonl'
        self.stage = stage
        self.window = None

    def __enter__(self):
        check(self.stage.receipt and self.stage.target.parent==self.redis_path.parent,'MEDIA_NOT_READY')
        self.dump.__enter__()
        return self

    def pin(self, window):
        check(self.window is None,'ALREADY_PINNED')
        self.window = window
        self.first = self.stage.compare()
        self.mysql = self.dump.pin(window)

    def capture(self, cache, window):
        check(window is self.window,'EPOCH_OWNER')
        self.redis = cache_snapshot(cache,self.redis_path,window)
        self.last = self.stage.compare()
        check(self.mysql['pinnedAt']<=self.redis['startedAt']<=self.redis['finishedAt']<=self.last,
              'CLOCK_DRIFT')

    def finish(self,record):
        check(self.window and record is self.window.record and record.get('outcome')=='released'
              and record.get('readAt') and record['startedAt']<=self.first<=self.mysql['pinnedAt']
              and self.last<=record['readAt']<=record['releasedAt']<record['expiresAt'],'NOT_RELEASED')
        database = self.dump.finish()
        self.stage.guard()
        return dict(state='UNSEALED',recoveryPointIssued=False,mysql=database,redis=self.redis,
                    objects=dict(self.stage.receipt,firstComparedAt=self.first,lastComparedAt=self.last),
                    storage=record)

    def __exit__(self,*args):
        return self.dump.__exit__(*args)
