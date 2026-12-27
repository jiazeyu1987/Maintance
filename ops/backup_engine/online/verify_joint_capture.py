"""One real overlapping storage window, followed by writes to all three engines."""
import hashlib
import json
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import gzip

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'formal'))
import verify_window_clients as fixtures
import online_storage as storage
import window_clients as clients
import online_replica as replica
from verify_isolated_window import docker
from formal_s3_export import ReadOnlyS3
import logical_capture as capture


class JointExport(unittest.TestCase):
    def test_export_on_real_window(self):
        lab=fixtures.ClientTests()
        with tempfile.TemporaryDirectory() as temp, lab.database() as db, lab.cache() as cache, lab.objects(loopback=True) as obj:
            root=Path(temp).resolve()
            cid,accounts,writers=obj
            endpoint=docker('port',cid,'9000/tcp')
            self.assertTrue(endpoint.startswith('127.0.0.1:'))
            client=ReadOnlyS3('http://'+endpoint,*[docker('exec',cid,'cat','/run/recovery/minio-root-'+field)
                                                  for field in ['user','password']],timeout=2)
            storage.mc_run(cid, 'printf old | mc pipe admin/yudao/sample; '
                        'printf locked | mc pipe admin/'+storage.ARCHIVE+'/protected; '
                        'mc retention set COMPLIANCE 1d admin/'+storage.ARCHIVE+'/protected; '
                        'mc legalhold set admin/'+storage.ARCHIVE+'/protected', b'')
            _,fingerprint=replica.collect(client)
            self.assertEqual(cache.run('-n','1','SET','sample','old'),'OK')
            sql=lambda x:clients.sql(db,'USE '+clients.DB+'; '+x)
            sql("CREATE TABLE a_blob(id INT PRIMARY KEY,v LONGBLOB) ENGINE=InnoDB; "
                "INSERT INTO a_blob VALUES(1,REPEAT('z',7*1024*1024)); "
                "CREATE TABLE z_marker(id INT PRIMARY KEY) ENGINE=InnoDB; INSERT INTO z_marker VALUES(11);")
            drill=clients.Drill(db,cache,cid,accounts,clients.fingerprint(writers),clients.policy_digest(cid,writers))
            drill.baseline()
            def owner():
                self.assertTrue(root.is_dir() and root.resolve()==root)
            stage=capture.StagedObjects(client,root,fingerprint,owner)
            stage.prepare()
            self.assertEqual(stage.receipt['versionCount'],2)
            with self.assertRaises(FileExistsError):
                capture.StagedObjects(client,root,fingerprint,owner).prepare()
            with capture.LogicalWindow(db,root,stage) as export:
                with self.assertRaisesRegex(ValueError,'NOT_RELEASED'):
                    export.finish({})
                record=drill.exercise('JOB-'+secrets.token_hex(5),owner,capture=export)
                sql('UPDATE z_marker SET id=77;')
                self.assertEqual(cache.run('-n','1','SET','sample','new'),'OK')
                storage.mc_run(cid,'printf new | mc pipe admin/yudao/sample',b'')
                result=export.finish(record)
            drill.baseline()
            self.assertEqual(record['outcome'],'released')
            self.assertLess(record['elapsedMs'],21000)
            self.assertEqual(result['state'],'UNSEALED')
            self.assertFalse(result['recoveryPointIssued'])
            self.assertEqual(result['objects']['archiveSha256'],fingerprint)
            self.assertIn(b'INSERT INTO ' + bytes([96]) + b'z_marker' + bytes([96]) + b' VALUES (11)',
                          gzip.decompress((root/'recovery.sql.gz').read_bytes()))
            self.assertEqual(sql('SELECT id FROM z_marker'),'77')
            self.assertEqual(cache.run('-n','1','GET','sample'),'new')
            self.assertEqual(result['redis']['keys'],1)
            digest=hashlib.sha256(b'old').hexdigest()
            self.assertEqual((root/'media/objects/sha256'/digest[:2]/(digest+'.bin')).read_bytes(),b'old')
            with self.assertRaisesRegex(ValueError,'OBJECT_DRIFT'):
                stage.compare()
            print('joint storage window ms',record['elapsedMs'])
