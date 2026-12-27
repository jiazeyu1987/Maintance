import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

import online_acquisition as ac


class CollectTests(unittest.TestCase):
    def test_full_locked_to_one_preflight_and_replica(self):
        tag='2026-12-25-02-33-39'
        check='JOB-aabbaa1223'
        owner='JOB-f012345678'
        doc=dict(versions=5,held=5,inventorySha256='d'*64)
        readback=dict(doc,checked=5,jobId=owner)
        result=dict(source=dict(releaseTag=tag,protected=doc),archiveReadback=readback,
                    blockers=['COMMON_SNAPSHOT_UNPROVEN','BATCH_ARCHIVE','SIGNATURE_RECOVERY_UNPROVEN'],
                    recoveryPointIssued=False)
        jobs=[dict(id=check,action='backup-preflight',releaseTag=tag,status='succeeded',target='test',result=result),
              dict(id=owner,action='archive-replica',releaseTag=tag,target='test',status='succeeded',
                   result=dict(readback,recoveryPointIssued=False))]
        p=dict(applicationId='intruoyi',target='test',releaseTag=tag,confirmation='FULL '+tag,
               requestId='0'*32,backupKind='FULL',preflightJobId=check)
        self.assertIs(ac.validate(p,tag,jobs),result)
        for change in [dict(backupKind='INCREMENTAL'),dict(target='backup'),dict(host='172.30.30.59'),
                       dict(confirmation='TEST'),dict(requestId='1'),dict(preflightJobId=owner)]:
            with self.assertRaises(ValueError):
                ac.validate(dict(p,**change),tag,jobs)
        with self.assertRaises(ValueError):
            ac.validate(p,tag,[dict(jobs[0],action=ac.ACTION)]+jobs)
        for bad in ([],jobs[:1],[dict(jobs[0],status='failed')]+jobs):
            with self.assertRaises(ValueError):
                ac.validate(p,tag,bad)
        result['blockers'].append('CLIENT_SCOPE')
        with self.assertRaises(ValueError):
            ac.validate(p,tag,jobs)
        for role,host in [('test','172.30.30.59'),('backup','172.30.30.58'),('prod','172.30.30.57')]:
            with self.assertRaises(ValueError):
                ac.check_route(dict(environment=role,host=host),'epoch-source')

    def test_transport_hashes_and_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            items={'recovery.sql.gz':b'abc','redis.jsonl':b'db','media/versions.jsonl':b'objects',
                   'media/export-receipt.json':b'info','media/multipart-observations.json':b'mp'}
            index=[]
            for name,data in items.items():
                index.append([name,len(data),ac.sha(data)])
            def bundle(path,change):
                with tarfile.open(path,'w') as stream:
                    for name,data in dict(items,**change).items():
                        entry=tarfile.TarInfo(name)
                        entry.size=len(data)
                        stream.addfile(entry,io.BytesIO(data))
            bundle(base/'payload',{})
            self.assertEqual(ac.read_tar(base/'payload'),sorted(index))
            bundle(base/'changed',{'redis.jsonl':b'dc'})
            self.assertNotEqual(ac.read_tar(base/'changed'),sorted(index))
            bundle(base/'invalid',{'../x':b''})
            with self.assertRaises(ValueError):
                ac.read_tar(base/'invalid')

    def test_registered_backend_addresses_only(self):
        from window_clients import members
        live={'cid':{'IPv4Address':'172.29.235.27/24'}}
        self.assertFalse(members(live,'cid'))
        live['next']={'IPv4Address':'172.29.235.28/24'}
        self.assertTrue(members(live,'cid'))
        for ip in ('172.29.235.29/24','172.29.235.27/24'):
            with self.assertRaises(ValueError):
                members(dict(live,other=dict(IPv4Address=ip)),'cid')
        with self.assertRaises(ValueError):
            members(live,'missing')
