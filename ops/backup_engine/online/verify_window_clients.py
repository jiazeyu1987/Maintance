"""Real storage clients. All test services run without host ports or network."""
import contextlib
import secrets
import unittest

from verify_isolated_window import service, docker, until, MINIO, MYSQL, REDIS
import online_storage as storage
import window_clients as clients


class ClientTests(unittest.TestCase):
    @contextlib.contextmanager
    def objects(self, *, loopback=False):
        with service(MINIO,loopback=loopback) as cid:
            docker('exec', cid, 'sh', '-ec', '''
umask 077
mkdir /run/recovery
printf %s "$MINIO_ROOT_USER" > /run/recovery/minio-root-user
printf %s "$MINIO_ROOT_PASSWORD" > /run/recovery/minio-root-password
''')
            until(lambda: storage.mc_run(cid, 'if mc ls admin >/dev/null; then echo ok; fi', b'').strip() == b'ok')
            storage.mc_run(cid, 'mc mb admin/yudao; mc mb --with-lock admin/' + storage.ARCHIVE +
                           '; mc mb --with-lock admin/edhr-protected-storage', b'')
            accounts = storage.new_accounts()
            storage.provision(cid, accounts)
            writers = clients.object_writers(cid)
            self.assertEqual(set(writers), {v['user'] for v in accounts.values()})
            storage.mc_run(cid, """
read -r policy
for user in legacy1 legacy2 legacy3; do
    mc admin user add admin "$user" "$LAB_WRITER_PASSWORD"
    mc admin policy attach admin "$policy" --user "$user"
done
""", (accounts['archive']['user']+'\n').encode())
            writers = clients.object_writers(cid)
            clients.check_registry(writers, accounts, clients.fingerprint(writers))
            with self.assertRaisesRegex(ValueError,'WRITER'):
                clients.check_registry(writers, accounts, '0'*64)
            yield cid, accounts, writers
            clients.probe_s3(cid, accounts, False)
            self.assertEqual(writers, clients.object_writers(cid))
            storage.verify(cid, accounts)
            for name in storage.BUCKETS.values():
                items=storage.mc_run(cid,'mc ls --json --recursive --versions admin/'+name,b'')
                if loopback:
                    import json
                    expected='protected' if name==storage.ARCHIVE else 'sample'
                    self.assertEqual([json.loads(row)['key'] for row in items.splitlines()],[expected])
                else:
                    self.assertEqual(items,b'')

    @contextlib.contextmanager
    def database(self):
        with service(MYSQL) as cid:
            docker('exec', cid, 'sh', '-ec', '''
umask 077
mkdir /run/recovery
printf "[client]\\nuser=root\\npassword=%s\\n" "$MYSQL_ROOT_PASSWORD" >/run/recovery/mysql-client.cnf
''')
            until(lambda: docker('exec', cid, 'cat', '/proc/1/comm') == 'mysqld' and
                  docker('exec',cid,'sh','-c','if mysqladmin --defaults-extra-file=/run/recovery/mysql-client.cnf ping; then echo ok; fi').endswith('ok'))
            clients.sql(cid, 'CREATE DATABASE ' + clients.DB + '; CREATE TABLE ' + clients.TABLE +
                        ' (id BIGINT PRIMARY KEY) ENGINE=InnoDB; INSERT INTO ' + clients.TABLE + ' VALUES(1);')
            yield cid
            self.assertEqual(clients.sql(cid,'SELECT COUNT(*) FROM '+clients.TABLE), '1')
            clients.probe_mysql(cid, False)

    @contextlib.contextmanager
    def cache(self):
        with service(REDIS) as cid:
            until(lambda: docker('exec',cid,'sh','-c','if redis-cli PING; then echo ok; fi').endswith('ok'))
            auth=secrets.token_hex(24)
            self.assertEqual(docker('exec', '-i', cid, 'redis-cli', '-x', 'CONFIG', 'SET',
                                    'requirepass', data=auth.encode()), 'OK')
            client = clients.Redis(cid, auth)
            self.assertEqual(client.run('DBSIZE'), '0')
            yield client
            self.assertEqual(client.run('DBSIZE'), '0')
            self.assertEqual(client.run(*clients.CACHE_PROBE), '17')

    def test_joint_read_and_release(self):
        with self.database() as db, self.cache() as cache, self.objects() as obj:
            cid, accounts, writers = obj
            params = db, cache, cid, accounts, clients.fingerprint(writers)
            with self.assertRaisesRegex(ValueError, 'POLICY_DRIFT'):
                clients.Drill(*params, '0'*64).baseline()
            drill = clients.Drill(*params, clients.policy_digest(cid,writers))
            drill.baseline()
            def read():
                self.assertEqual(cache.run('PING'), 'PONG')
            result = drill.exercise('JOB-'+secrets.token_hex(5), read)
            drill.baseline()
            self.assertEqual(result['outcome'], 'released')
            self.assertEqual(result['migrationRows'], 1)
            self.assertEqual(result['writers'], 5)
            self.assertGreaterEqual(result['elapsedMs'], 3900)
            with self.assertRaisesRegex(ValueError,'interrupted'):
                def interrupt():
                    raise ValueError('interrupted')
                drill.exercise('JOB-'+secrets.token_hex(5), interrupt)
