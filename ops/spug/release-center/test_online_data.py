import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import time

import online_data as drill
import online_acquisition as capture


def sample(name):
    root=Path(__file__).resolve().parents[3]/'doc/tasks/20261224-online-backup-01a2a684'
    return json.loads((root/name).read_text('utf8'))


class DataPreview(unittest.TestCase):
    def setUp(self):
        self.full=sample('acquisition-JOB-8b475e47a4.json')
        self.full['target']='test'
        self.cap=self.full['result']
        self.tag=self.full['releaseTag']
        self.request=dict(applicationId='intruoyi',target='test',releaseTag=self.tag,backupKind='FULL',
                          captureJobId=self.full['id'],requestId='1'*32)
        self.job='JOB-abcdef0123'
        self.profile=dict(environment='backup',host='172.30.30.59',
                          stagingRoot=str(capture.ROOT/'intruoyi-release-workflow/backup/packages'))

    def test_capture(self):
        drill.check_epoch(self.cap)
        for key,value in [('drained',False),('reopened',False),('elapsedMs',30000)]:
            with self.assertRaises(ValueError):
                drill.check_epoch(dict(self.cap,window=dict(self.cap['window'],**{key:value})))
        for section,key,value in [('mysql','pinnedAt',self.cap['window']['expiresAt']),
                                  ('redis','finishedAt',self.cap['window']['issuedAt']),
                                  ('objects','lastComparedAt',self.cap['window']['reopenedAt']),
                                  ('storage','writers',0),('objects','buckets',['yudao'])]:
            data=copy.deepcopy(self.cap)
            data[section][key]=value
            with self.assertRaises(ValueError):
                drill.check_epoch(data)
        for change in [dict(recoveryPointIssued=True),dict(verifiedFiles=0),dict(backupKind='INCREMENTAL')]:
            with self.assertRaises(ValueError):
                drill.check_epoch(dict(self.cap,**change))

    def test_route(self):
        for action in drill.ROUTES:
            capture.check_route(self.profile,action)
            for change in [dict(environment='test'),dict(host='172.30.30.57'),dict(stagingRoot='/tmp')]:
                with self.assertRaises(ValueError):
                    capture.check_route(dict(self.profile,**change),action)

    def test_binding(self):
        cap,_=drill.validate(drill.PREVIEW,self.request,self.tag,[self.full])
        self.assertEqual(cap,self.cap)
        for change in [dict(host='invalid'),dict(target='prod'),dict(backupKind='INCREMENTAL'),dict(captureJobId=self.job)]:
            with self.assertRaises(ValueError):
                drill.validate(drill.PREVIEW,dict(self.request,**change),self.tag,[self.full])
        with self.assertRaises(ValueError):
            drill.validate(drill.RESTORE,self.request,self.tag,[self.full])

    def test_signed_scope(self):
        node=shutil.which('node')
        self.assertTrue(node)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            receipt=drill.candidate(self.cap,self.job,dict(targetFingerprint='a'*64,
                schemaDigest='2'*64,dccDigest='3'*64,freeBytes=250*2**30,
                requiredBytes=160*2**30),int(time.time()))
            signed=drill.sign(receipt,node,base)
            drill.verify(signed,node,base)
            row=dict(id=self.job,action=drill.PREVIEW,result=signed,status='succeeded',target='test',releaseTag=self.tag)
            payload=dict(self.request,previewJobId=self.job,candidateId=receipt['candidateId'],
                         confirmation='RESTORE '+self.job)
            cap,bound=drill.validate(drill.RESTORE,payload,self.tag,[row,self.full])
            self.assertEqual(bound,signed)
            self.assertEqual(bound['manifest']['scope'],'TEST58_DATA_ONLY')
            for change in [dict(candidateId='0'*64),dict(confirmation='yes'),dict(path='/opt')]:
                with self.assertRaises(ValueError):
                    drill.validate(drill.RESTORE,dict(payload,**change),self.tag,[row,self.full])
            for change in [dict(targetFingerprint='a'),dict(scope='CONTROLLED_RESTORE'),dict(expiresAt=0)]:
                with self.assertRaises(ValueError):
                    drill.verify(dict(signed,manifest=dict(receipt,**change)),node,base)
            with self.assertRaises(ValueError):
                drill.validate(drill.RESTORE,payload,self.tag,[dict(row,action=drill.RESTORE),row,self.full])

    def test_redis(self):
        import base64
        item=dict(database=1,key=base64.b64encode(b'abc\x00').decode(),
                  value=base64.b64encode(b'\x00\r\n\xf2').decode(),expires=None)
        self.assertEqual(drill.records([item],2),[(1,b'abc\x00',b'\x00\r\n\xf2')])
        for rows in [[item,item],[dict(item,expires=1)],[dict(item,database=2)],[dict(item,value='')]]:
            with self.assertRaises(ValueError):
                drill.records(rows,2)


    def test_evidence(self):
        import online_data_agent as engine
        proof=dict(tablesWithData=1,insertDigest=capture.sha(capture.encode({'a':2,'empty':0})))
        inserts=['a\t4','a\t6']
        self.assertEqual(engine.compare_rows(['a','empty'],inserts,{'a':10,'empty':0},proof),10)
        for faulty in [[],['a\t4','a\t7'],['a\t10'],['x\t10']]:
            with self.assertRaises(ValueError):
                engine.compare_rows(['a','empty'],faulty,{'a':10,'empty':0},proof)

    def test_explicit_resource_binding(self):
        import online_data_agent as engine
        with self.assertRaises(ValueError):
            engine.resource_names('../x')
        self.assertEqual(len(set(engine.resource_names(self.job))),3)

    def test_redis_wire(self):
        import online_data_agent as engine
        self.assertEqual(engine.resp(b'GET',b'a\r\n'),b'*2\r\n$3\r\nGET\r\n$3\r\na\r\n\r\n')
        self.assertEqual(engine.replies(b'+OK\r\n$4\r\n\x00\r\na\r\n:3\r\n'),[b'OK',b'\x00\r\na',3])
        for raw in [b'-ERROR\r\n',b'$4\r\nxx\r\n',b'$-1\r\n']:
            with self.assertRaises(ValueError):
                engine.replies(raw)


    def test_version_order_and_empty_bucket(self):
        import online_data_agent as engine
        rows=[dict(bucket='yudao',key='a',isLatest=True,versionId='null'),
              dict(bucket=drill.BUCKETS[1],key='b',isLatest=True,versionId='1'),
              dict(bucket=drill.BUCKETS[1],key='b',isLatest=False,versionId='2')]
        mapping={('yudao','a','3'):True,(drill.BUCKETS[1],'b','4'):True,(drill.BUCKETS[1],'b','5'):False}
        self.assertEqual(engine.verify_inventory(rows,mapping,mapping),3)
        for bad in [{},dict(mapping,extra=False),{**mapping,('yudao','a','3'):False}]:
            with self.assertRaises(ValueError):
                engine.verify_inventory(rows,mapping,bad)


    def test_dump_insert_columns(self):
        import online_data_agent as engine
        prefix=b'INSERT INTO `order_line`'
        for cols in [b'',b' (`id`)',b' (`id`, `amount_1`)',b' (`id`,`amount_1`)']:
            self.assertEqual(engine.insert_table(prefix+cols+b' VALUES (1),(2);\n'),b'order_line')
        for bad in [b' () VALUES (1);',b' (id) VALUES (1);',b' (`id`) VALUES (1)',b' VALUES ']:
            with self.assertRaises(ValueError):
                engine.insert_table(prefix+bad)
