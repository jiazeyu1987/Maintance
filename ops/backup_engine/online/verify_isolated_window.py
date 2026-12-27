import contextlib
import json
import os
import secrets
import subprocess
import time
import datetime as dt
import threading
import queue
import unittest
import hashlib

from checkpoint import Window, mysql_lock, redis_pause, object_policy


MYSQL = 'sha256:ccb8f749bb5e59f9f8f03bf7282c7ef27a93a1814a24f0a8a926fb4e19b7fb97'
MINIO = 'sha256:064117214caceaa8d8a90ef7caa58f2b2aeb316b5156afe9ee8da5b4d83e12c8'
REDIS = 'sha256:81b6f81d6a6c5b9019231a2e8eb10085e3a139a34f833dcc965a8a959b040b72'


def docker(*args, data=None, timeout=30, env=None):
    result = subprocess.run(['docker', *args], input=data, capture_output=True,
                            env=env, timeout=timeout)
    if result.returncode:
        raise RuntimeError('docker ' + args[0] + ' failed: ' + str(result.returncode))
    return result.stdout.decode('utf-8').strip()


@contextlib.contextmanager
def service(image, *, loopback=False):
    if loopback and image!=MINIO:
        raise ValueError('Only the MinIO lab may use loopback')
    if (os.getenv('DOCKER_HOST') or os.getenv('DOCKER_CONTEXT') or
            docker('context', 'show') != 'desktop-linux'):
        raise RuntimeError('Local Docker Desktop required')
    name = 'online-fence-' + secrets.token_hex(10)
    args = ['run', '--detach', '--network', 'none', '--pull=never', '--name', name,
            '--label', 'maint.fence=' + name, '--tmpfs', '/tmp:rw,size=64m']
    if loopback:
        args[2:4]=['--publish','127.0.0.1::9000']
    env = os.environ.copy()
    if image == MYSQL:
        env['MYSQL_ROOT_PASSWORD'] = secrets.token_hex(32)
        args.extend(['--tmpfs', '/var/lib/mysql:rw,size=1024m', '-e', 'MYSQL_ROOT_PASSWORD',
                     image, '--skip-networking', '--innodb-buffer-pool-size=64M'])
    elif image == MINIO:
        for key in ['MINIO_ROOT_USER', 'MINIO_ROOT_PASSWORD', 'LAB_WRITER_PASSWORD']:
            env[key] = secrets.token_hex(16)
            args.extend(['-e', key])
        args.extend(['--tmpfs', '/data:rw,size=512m', '-e', 'MC_CONFIG_DIR=/tmp/mc',
                     image, 'server', '/data'])
    elif image == REDIS:
        args.extend(['--tmpfs', '/data:rw,size=128m', image, 'redis-server',
                     '--bind', '127.0.0.1', '--dir', '/data', '--save', ''])
    else:
        raise ValueError('Unregistered component')
    cid = docker(*args, env=env)
    try:
        yield cid
    finally:
        info = json.loads(docker('inspect', cid))[0]
        if not (info['Id'] == cid and info['Name'] == '/' + name
                and info['Config']['Labels']['maint.fence'] == name and info['Image'] == image
                and (info['HostConfig']['NetworkMode'] == 'none' if not loopback else
                     info['HostConfig']['PortBindings']=={'9000/tcp':[{'HostIp':'127.0.0.1','HostPort':''}]})
                and all(m['Type'] == 'tmpfs' for m in info['Mounts'])):
            raise RuntimeError('Ownership check failed: ' + name)
        docker('rm', '-f', cid)

def until(probe, seconds=50):
    deadline = time.monotonic() + seconds
    while not probe():
        if time.monotonic() >= deadline:
            raise TimeoutError('Probe deadline')
        time.sleep(.25)


class MysqlSession:
    def __init__(self, cid):
        self.proc = subprocess.Popen(
            ['docker', 'exec', '-i', cid, 'sh', '-ec',
             'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; '
             'exec mysql --no-defaults -uroot -NB --raw --unbuffered --skip-reconnect'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.rows = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        for line in self.proc.stdout:
            self.rows.put(line.strip().decode())
        self.rows.put(None)

    def query(self, sql):
        self.proc.stdin.write((sql + '\n').encode())
        self.proc.stdin.flush()
        row = self.rows.get(timeout=6)
        if row is None:
            raise RuntimeError('SQL session lost')
        return row

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
            raise
        finally:
            self.thread.join(2)
            self.proc.stdout.close()
            self.proc.stderr.close()


class IsolatedCheckpoint(unittest.TestCase):
    def sql(self, sql, *, rejected=False):
        result = subprocess.run(['docker', 'exec', '-i', self.db, 'sh', '-ec',
            'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql --no-defaults -uroot -NB --raw'],
            input=sql.encode(), timeout=8, capture_output=True)
        if rejected:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'ERROR 1205', result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr[:160])
        return result.stdout.decode().strip()

    def mc(self, script, data=None, *, rejected=False):
        result = subprocess.run(['docker', 'exec', '-i', self.store, 'sh', '-ec', script],
                                input=data, capture_output=True, timeout=8)
        if rejected:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'Insufficient permissions', result.stderr)
        else:
            self.assertEqual(result.returncode, 0, 'MinIO command failed')
        return result.stdout

    def redis(self, *args):
        return docker('exec', self.cache, 'redis-cli', '--raw', *args, timeout=6)

    def setup_services(self):
        stack = self.enterContext(contextlib.ExitStack())
        self.db = stack.enter_context(service(MYSQL))
        self.store = stack.enter_context(service(MINIO))
        self.cache = stack.enter_context(service(REDIS))
        until(lambda: docker('exec', self.db, 'cat', '/proc/1/comm') == 'mysqld' and
              subprocess.run(['docker', 'exec', self.db, 'sh', '-ec',
                              'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; mysqladmin -uroot ping'],
                             capture_output=True, timeout=4).returncode == 0)
        self.assertEqual(self.redis('PING'), 'PONG')
        self.assertEqual(self.sql('SHOW DATABASES LIKE "fencecase"'), '')
        self.sql('CREATE DATABASE fencecase; CREATE TABLE fencecase.files '
                 '(id INT PRIMARY KEY, name VARCHAR(32)) ENGINE=InnoDB;')
        self.assertEqual(self.sql('SHOW TABLES FROM fencecase'), 'files')
        self.assertIn('name', self.sql('DESCRIBE fencecase.files'))
        self.sql("INSERT INTO fencecase.files VALUES(1,'before');")
        self.assertEqual(self.redis('SET', 'point', 'before'), 'OK')
        self.mc("""
mc alias set admin http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
mc mb admin/online-check
mc mb admin/saved
mc admin user add admin fencewriter "$LAB_WRITER_PASSWORD"
mc admin policy attach admin readwrite --user fencewriter
mc alias set app http://127.0.0.1:9000 fencewriter "$LAB_WRITER_PASSWORD"
printf before | mc pipe app/online-check/a
mc cp admin/online-check/a admin/saved/a
""")
        self.lock = MysqlSession(self.db)
        self.addCleanup(self.lock.close)

    def restrict(self, window, automatic):
        policy = object_policy(['online-check'], dt.datetime.now(dt.timezone.utc), window.end)
        self.mc('cat > /tmp/policy.json; mc admin policy create admin fence /tmp/policy.json',
                json.dumps(policy).encode())
        if not automatic:
            window.on_release('object', lambda: self.mc(
                'mc admin policy detach admin fence --user fencewriter'))
        self.mc('mc admin policy attach admin fence --user fencewriter')
        if not automatic:
            window.on_release('mysql', lambda: self.assertEqual(
                self.lock.query('UNLOCK TABLES; SELECT 1;'), '1'))
        self.assertTrue(self.lock.query(mysql_lock(window.seconds())).isdigit())
        if not automatic:
            window.on_release('redis', lambda: self.assertEqual(self.redis('CLIENT', 'UNPAUSE'), 'OK'))
        self.assertEqual(self.redis(*redis_pause(window.seconds())), 'OK')
        self.sql("SET SESSION lock_wait_timeout=1; UPDATE fencecase.files SET name='bad';", rejected=True)
        self.mc('printf bad | mc pipe app/online-check/a', rejected=True)
        self.assertEqual(self.sql('SELECT name FROM fencecase.files;'), 'before')
        self.assertEqual(self.redis('GET', 'point'), 'before')
        self.assertEqual(self.mc('mc cat app/online-check/a'), b'before')
        window.seconds()

    def verify_reopened(self):
        self.sql("SET SESSION lock_wait_timeout=1; UPDATE fencecase.files SET name='after';")
        self.mc('printf after | mc pipe app/online-check/a')
        self.assertEqual(self.redis('SET', 'point', 'after'), 'OK')
        self.assertEqual(self.sql('SELECT name FROM fencecase.files;'), 'after')
        self.assertEqual(self.mc('mc cat app/online-check/a'), b'after')
        self.assertEqual(self.redis('GET', 'point'), 'after')

    def test_controller_absent(self):
        self.setup_services()
        window = Window(12)
        window.__enter__()
        self.restrict(window, automatic=True)
        # Leave the lock client idle, no explicit release commands or lease renewal.
        time.sleep(max(0, (window.end - dt.datetime.now(dt.timezone.utc)).total_seconds()) + .5)
        self.verify_reopened()
        print('Automatic recovery verified', window.record['startedAt'],
              window.record['expiresAt'] if 'expiresAt' in window.record else window.end.isoformat(),
              dt.datetime.now(dt.timezone.utc).isoformat())

    def test_read_back_after_overwrite(self):
        self.setup_services()
        view = MysqlSession(self.db)
        self.addCleanup(view.close)
        with Window(25) as window:
            self.restrict(window, automatic=False)
            self.assertEqual(view.query(
                'LOCK INSTANCE FOR BACKUP; SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ; '
                'START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY; SELECT 1;'), '1')
            self.assertEqual(self.redis('BGSAVE'), 'Background saving started')
            self.assertEqual(hashlib.sha256(self.mc('mc cat admin/saved/a')).digest(),
                             hashlib.sha256(self.mc('mc cat app/online-check/a')).digest())
            window.seconds()
        self.verify_reopened()
        print('Normal release', window.record, dt.datetime.now(dt.timezone.utc).isoformat())
        self.assertEqual(view.query('SELECT name FROM fencecase.files;'), 'before')
        self.assertEqual(view.query('COMMIT; UNLOCK INSTANCE; SELECT 1;'), '1')
        self.assertEqual(self.mc('mc cat admin/saved/a'), b'before')
        until(lambda: 'rdb_bgsave_in_progress:0' in self.redis('INFO', 'persistence'))
        self.assertIn('rdb_last_bgsave_status:ok', self.redis('INFO', 'persistence'))
        self.assertEqual(docker('exec', self.cache, 'sh', '-ec', """
mkdir /tmp/readback
cp /data/dump.rdb /tmp/readback/
redis-server --port 0 --unixsocket /tmp/readback/socket --dir /tmp/readback --daemonize yes --logfile /tmp/readback/server.log
for try in 1 2 3 4 5; do
    if [ -S /tmp/readback/socket ]; then break; fi
    sleep .2
done
redis-cli -s /tmp/readback/socket GET point
"""), 'before')
        self.assertEqual(self.redis('GET', 'point'), 'after')
