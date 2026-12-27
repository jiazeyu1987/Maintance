import unittest
from datetime import datetime, timezone
import online_replica as arm


class ReplicaTest(unittest.TestCase):
    def test_only_fixed_route(self):
        tag='2026-12-25-02-33-39'
        p=dict(target='test', applicationId='intruoyi', releaseTag=tag,
               confirmation='ARCHIVE '+tag, requestId='a'*32)
        arm.validate(p, tag, [])
        for change in [dict(host='x'),dict(target='backup'),dict(path='x'),dict(requestId='x'),
                       dict(confirmation='CHECK'),dict(releaseTag='2026-12-25-02-33-40')]:
            with self.assertRaises(ValueError):
                arm.validate(dict(p,**change),tag,[])
        for status in ['succeeded','running','interrupted','failed']:
            with self.assertRaises(ValueError):
                arm.validate(p, tag, [dict(action=arm.ACTION,status=status,releaseTag=tag)])
        with self.assertRaises(ValueError):
            arm.guard('prod','172.30.30.57','archive-source')
        with self.assertRaises(ValueError):
            arm.guard('backup','172.30.30.59','archive-source')

    def test_resume_transfer(self):
        from pathlib import PureWindowsPath
        tag='2026-12-25-02-33-39'
        job='JOB-bbaaccee00'
        ops=[dict(env=arm.ROUTES[a],action=a,operationId='OP-'+str(i)*20)
             for i,a in enumerate(('archive-reserve','archive-source'))]
        first=dict(id=job,status='failed',action=arm.ACTION,target='test',releaseTag=tag,
                   effectsStarted=True,currentStep='传输受保护对象和版本记录到 .59',remoteOperations=ops)
        p=dict(target='test',applicationId='intruoyi',releaseTag=tag,originalJobId=job,
               confirmation='ARCHIVE '+tag,requestId='b'*32)
        self.assertIs(arm.validate(p,tag,[first]),first)
        for change in [dict(status='running'),dict(target='backup'),dict(resolution=dict(jobId='x')),
                       dict(currentStep='store'),dict(remoteOperations=ops[:1]),dict(remoteOperations=ops[::-1])]:
            with self.assertRaises(ValueError):
                arm.validate(p,tag,[dict(first,**change)])
        with self.assertRaises(ValueError):
            arm.validate(p,tag,[first,first])
        record=dict(**ops[0],jobId=job,status='succeeded',worker='stopped',result={'reserved':True})
        self.assertEqual(arm.receipt(first,ops[0],record),record['result'])
        for k in ('action','operationId','jobId','status','worker'):
            with self.assertRaises(ValueError):
                arm.receipt(first,ops[0],dict(record,**{k:'invalid'}))
        self.assertEqual(arm.transfer_path(PureWindowsPath(arm.TARGET.as_posix()), job),
                         '/mnt/intruoyi-data/test58-archive/'+job+'/objects.private.json')
        with self.assertRaises(ValueError):
            arm.transfer_path(arm.TARGET,'../wrong')

        again=dict(first,id='JOB-123abc456d',payload=dict(originalJobId=job),
                   remoteOperations=[dict(env='test',action='archive-confirm',operationId='OP-'+'c'*20)])
        retry=dict(p,originalJobId=again['id'])
        self.assertIs(arm.validate(retry,tag,[again,first]),first)
        for change in [dict(payload={}),dict(status='interrupted'),dict(remoteOperations=ops)]:
            with self.assertRaises(ValueError):
                arm.validate(retry,tag,[dict(again,**change),first])
        self.assertTrue(arm.receiver_command(dict(python='/tools/3/bin/python3.12'),job,tag)
                        .startswith('/tools/3/bin/python3.12 -B -c '))
        for exe in ('python3','/usr/bin/custom;echo','/bad path'):
            with self.assertRaises(ValueError):
                arm.receiver_command(dict(python=exe),job,tag)

    def test_readback_requires_matching_version_content_mapping_and_identity(self):
        tag='2026-12-25-02-33-39'
        identity=dict(releaseTag=tag,sourceCommit='a'*40,containers=['c'],images=['i'],started=['s'])
        src=dict(identity,protected=dict(inventorySha256='1'*64,versions=2,held=2,deleteMarkers=0))
        captured=dict(versions=2,sha256='2'*64,inventorySha256='1'*64,
                      sourceFingerprint=arm.sha(arm.encode(identity)))
        stored=dict(job='JOB-0123456789',releaseTag=tag,checked=2,versions=2,inventorySha256='1'*64,
                    mappingSha256='3'*64,sourceSha256='2'*64,container='4'*64,checkedAt='then')
        fresh=dict(stored,checkedAt='now')
        arm.verify_fresh(src,captured,stored,fresh)
        for record,key in [(src,'images'),(src['protected'],'held'),(src['protected'],'inventorySha256'),
                           (captured,'sha256'),(captured,'versions'),(stored,'mappingSha256'),
                           (fresh,'sourceSha256'),(fresh,'container'),(fresh,'checked'),(fresh,'job')]:
            prior=record[key]
            record[key]='invalid'
            with self.assertRaises(ValueError):
                arm.verify_fresh(src,captured,stored,fresh)
            record[key]=prior

    def test_retention(self):
        now=datetime(2026,12,25,tzinfo=timezone.utc)
        headers={'x-amz-object-lock-mode':'COMPLIANCE',
                 'x-amz-object-lock-retain-until-date':'2026-05-29T00:00:00Z',
                 'x-amz-object-lock-legal-hold':'ON'}
        target=arm.protection(headers, now)
        self.assertEqual(target['x-amz-object-lock-legal-hold'],'ON')
        self.assertEqual(target['x-amz-object-lock-mode'],'COMPLIANCE')
        self.assertGreater(target['x-amz-object-lock-retain-until-date'],'2026-12-25T00:00:00Z')
        future=dict(headers,**{'x-amz-object-lock-retain-until-date':'2035-05-29T00:00:00Z'})
        self.assertEqual(arm.protection(future,now),future)
        for kind in ('x-amz-object-lock-legal-hold','x-amz-object-lock-mode'):
            with self.assertRaises(ValueError):
                arm.protection(dict(headers,**{kind:'OFF'}),now)

    def test_reject_missing_or_reordered_versions(self):
        rows=[dict(kind='version', key='a', versionId='a1',isLatest=True,size=3),
              dict(kind='version', key='a', versionId='a0',isLatest=False,size=2)]
        arm.validate_entries(rows)
        for bad in [rows[::-1],rows+rows,[],[dict(rows[0],versionId='null')],
                    [dict(rows[0],kind='delete-marker')]]:
            with self.assertRaises(ValueError):
                arm.validate_entries(bad)
