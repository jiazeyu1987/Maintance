"""Exercise consistent exports against isolated real MySQL and Redis instances."""
import base64
import gzip
import json
import secrets
import subprocess as sp
import tempfile
import time
import unittest
from pathlib import Path

import verify_window_clients as fixtures
import window_clients as clients
import logical_capture as capture
from checkpoint import Window
from verify_isolated_window import service, MYSQL, until, docker


class CaptureTest(unittest.TestCase):
    def test_redis_binary_expiration_and_multiple_databases(self):
        lab = fixtures.ClientTests()
        with tempfile.TemporaryDirectory() as temp, lab.cache() as cache:
            path = Path(temp) / 'redis.jsonl'
            self.assertEqual(cache.run('-n','1','HSET','collection','fält','初版'), '1')
            self.assertEqual(cache.run('-n','2','SET','expires','before','PX','120000'), 'OK')
            expires = int(cache.run('-n','2','PEXPIRETIME','expires'))
            self.assertEqual(cache.run('-n','3','EVAL',
                                       "return redis.call('SET',string.char(255,0),string.char(0,128,255))",'0'), 'OK')
            with Window(15) as window:
                cache.pause(window)
                cache.check_pause()
                proof = capture.cache_snapshot(cache,path,window)
                self.assertIsNone(cache.pending.poll())
            self.assertEqual(cache.run('-n','1','HSET','collection','fält','新版'), '0')
            self.assertEqual(proof['keys'],3)
            self.assertEqual(proof['bytes'],path.stat().st_size)
            rows = [json.loads(line) for line in path.read_bytes().splitlines()]
            self.assertEqual([row['database'] for row in rows], [1,2,3])
            self.assertEqual(base64.b64decode(rows[-1]['key']), b'\xff\x00')
            self.assertEqual(round(rows[1]['expires']*1000),expires)
            with lab.cache() as other:
                for row in rows:
                    key = base64.b64decode(row['key'])
                    escaped = ''.join('\\x%02x'%x for x in key)
                    value = ''.join('\\x%02x'%x for x in base64.b64decode(row['value']))
                    cmd = ('RESTORE "'+escaped+'" '+str(round((row['expires'] or 0)*1000))+' "'+value+'" ABSTTL\n')
                    out = sp.check_output(other.args+['-n',str(row['database'])],input=other.auth+cmd.encode(),timeout=4)
                    self.assertEqual(out,b'OK\n')
                self.assertEqual(other.run('-n','1','HGET','collection','fält'), '初版')
                self.assertEqual(int(other.run('-n','2','PEXPIRETIME','expires')),expires)
                self.assertEqual(other.run('-n','3','EVAL_RO',
                     "return redis.call('GET',string.char(255,0))==string.char(0,128,255) and 1 or 0",'0'),'1')
            with self.assertRaises(ValueError):
                capture.cache_snapshot(cache,Path(temp)/'invalid',window)
            with self.assertRaises(FileExistsError):
                capture.persist(path,b'overwrite')

    def test_mysql_view_survives_unlock_restore_and_trigger(self):
        lab = fixtures.ClientTests()
        with tempfile.TemporaryDirectory() as temp, lab.database() as db:
            path = Path(temp) / 'recovery.sql.gz'
            sql = lambda text: clients.sql(db,'USE '+clients.DB+'; '+text)
            sql("CREATE TABLE a_payload(id INT PRIMARY KEY, val LONGBLOB) ENGINE=InnoDB; "
                "INSERT INTO a_payload VALUES (1,REPEAT('x',1024*1024*7)); "
                "CREATE TABLE z_after(id INT PRIMARY KEY, val INT) ENGINE=InnoDB; "
                "INSERT INTO z_after VALUES(1,11); "
                "CREATE TRIGGER check_stamp BEFORE INSERT ON z_after FOR EACH ROW SET NEW.val=NEW.val+1;")
            with capture.DatabaseDump(db,path) as dump:
                with Window(19) as window:
                    clients.restrict_mysql(db,window)
                    clients.probe_mysql(db,True)
                    pinned = dump.pin(window)
                    self.assertTrue(pinned['transaction'])
                    self.assertGreater(pinned['connection'],0)
                sql('UPDATE z_after SET val=99 WHERE id=1; INSERT INTO z_after VALUES (2,8);')
                self.assertEqual(sql('SELECT SUM(val) FROM z_after'),'108')
                proof = dump.finish()
            self.assertEqual(proof['bytes'],path.stat().st_size)
            self.assertEqual(proof['tables'],3)
            with service(MYSQL) as other:
                until(lambda: docker('exec',other,'cat','/proc/1/comm')=='mysqld' and
                      docker('exec',other,'sh','-c','if mysqladmin -uroot -p"$MYSQL_ROOT_PASSWORD" ping 2>/dev/null; then echo ready; fi').endswith('ready'))
                def restore(data):
                    return docker('exec','-i',other,'sh','-ec',
                                  'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql -uroot --binary-mode -NB',
                                  data=data)
                restore(gzip.decompress(path.read_bytes()))
                row = restore(('USE '+clients.DB+'; SELECT COUNT(*),SUM(val) FROM z_after; '
                               'SELECT OCTET_LENGTH(val) FROM a_payload; '
                               'INSERT INTO z_after VALUES(5,3); SELECT val FROM z_after WHERE id=5;').encode())
                self.assertEqual(row,'1\t11\n7340032\n4')
            with self.assertRaises(FileExistsError):
                with capture.DatabaseDump(db,path):
                    self.fail('existing payload overwritten')
