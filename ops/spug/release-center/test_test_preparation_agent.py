"""Local preparation contracts; these do not claim live server recovery."""
import copy
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_preparation_agent as subject
from intruoyi_runtime import RuntimeBlocked
from intruoyi_runtime import file_sha, package_identity


class PreparationContracts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.profile = dict(environment='test', operationLockRoot=str(self.root),
                            stagingRoot=str(self.root/'attempts'/'JOB-aaaaaaaaaa'),
                            host='test', frontend='front', backend='back', database='db',
                            redis='redis', minio='minio', writers=['back'], writerInventoryConfirmed=True)
        self.binding = dict(version='TestBuildPreparation/v1', buildJobId='JOB-aaaaaaaaaa',
                            releaseTag='2026-12-07-22-00-00', gitCommit='a'*40)

    def test_binding_is_exact_and_test_only(self):
        subject.validate(self.profile, self.binding)
        for field, value in [('gitCommit', 'HEAD'), ('buildJobId', '../x'), ('releaseTag', 'latest')]:
            with self.subTest(field=field), self.assertRaises(RuntimeBlocked):
                subject.validate(self.profile, dict(self.binding, **{field:value}))
        with self.assertRaises(RuntimeBlocked):
            subject.validate(dict(self.profile, environment='prod'), self.binding)

    def recovery_reservation(self):
        record = dict(preparation=self.binding, jobId='JOB-bbbbbbbbbb',
                      releaseTag=self.binding['releaseTag'], packageSha256='c'*64,
                      origin=dict(fingerprint='original'))
        receipt = dict(jobId='JOB-cccccccccc', originalJobId=record['jobId'],
                       releaseTag=record['releaseTag'], packageSha256=record['packageSha256'],
                       originFingerprint='original', phase='opened', status='succeeded')
        value = dict(schemaVersion='TestBuildPreparationReservation/v1', preparation=self.binding,
                     profileSha256=subject.profile_digest(self.profile), status='deploying',
                     deploymentJobId=record['jobId'], recordRoot=str(self.root/'.test-build-preparations'/
                     self.binding['buildJobId']/self.binding['releaseTag']))
        subject.save(self.profile, value)
        return record, receipt, value

    def test_opened_recovery_releases_exact_reservation_idempotently(self):
        record, receipt, value = self.recovery_reservation()
        proof = subject.released_after_recovery(self.profile, record, receipt)
        saved, _ = subject.load(self.profile, self.binding)
        self.assertEqual(saved['status'], 'released')
        self.assertEqual(saved['recoveryRelease'], proof)
        self.assertEqual(proof['originalJobId'], record['jobId'])
        self.assertEqual(subject.released_after_recovery(self.profile, record, receipt), proof)
        self.assertEqual(subject.load(self.profile, self.binding)[0], saved)

    def test_incomplete_or_wrong_recovery_cannot_release_reservation(self):
        for key, wrong in [('phase','restored'), ('status','running'), ('originalJobId','other'),
                           ('releaseTag','other'), ('packageSha256','other'), ('originFingerprint','other')]:
            with self.subTest(key=key):
                record, receipt, value = self.recovery_reservation()
                receipt[key] = wrong
                with self.assertRaises(RuntimeBlocked):
                    subject.released_after_recovery(self.profile, record, receipt)
                self.assertEqual(subject.load(self.profile, self.binding)[0], value)
        for key, wrong in [('deploymentJobId','other'), ('recoveryJobId','other'), ('status','prepared')]:
            with self.subTest(key=key):
                record, receipt, value = self.recovery_reservation()
                value[key] = wrong
                subject.save(self.profile, value)
                with self.assertRaises(RuntimeBlocked):
                    subject.released_after_recovery(self.profile, record, receipt)
                self.assertEqual(subject.load(self.profile, self.binding)[0], value)

    def test_profile_identity_allows_attempt_directory_only(self):
        changed = dict(self.profile, stagingRoot=str(self.root/'attempts'/'JOB-bbbbbbbbbb'))
        self.assertEqual(subject.profile_digest(self.profile), subject.profile_digest(changed))
        self.assertNotEqual(subject.profile_digest(self.profile),
                            subject.profile_digest(dict(self.profile, database='other')))

    def test_container_restart_is_not_continuous_quiescence(self):
        original = dict(Id='id', Image='image', Config={}, HostConfig={}, Mounts=[], RestartCount=0,
                        State=dict(Running=False, StartedAt='first'), NetworkSettings={'Networks':{}})
        changed=copy.deepcopy(original); changed['State']['StartedAt']='second'
        self.assertNotEqual(subject.container_identity(original), subject.container_identity(changed))

    def test_unknown_or_wrong_reservation_cannot_verify(self):
        with self.assertRaises((RuntimeBlocked, FileNotFoundError)):
            subject.load(self.profile,self.binding)
        path=self.root/'.test-build-preparation.json'
        path.write_text(json.dumps(dict(schemaVersion='TestBuildPreparationReservation/v1',
            preparation=dict(self.binding,gitCommit='b'*40),status='prepared')),encoding='utf-8')
        with self.assertRaises(RuntimeBlocked):
            subject.load(self.profile,self.binding)

    def test_prepare_requires_journal_identity_before_any_side_effect(self):
        with self.assertRaises(RuntimeBlocked):
            subject.prepare(self.profile,dict(preparation=self.binding),{})
        self.assertFalse((self.root/'.test-build-preparation.json').exists())

    def test_prepare_refuses_existing_reservation_instead_of_overwriting(self):
        path=self.root/'.test-build-preparation.json'
        path.write_text('{"status":"prepared"}',encoding='utf-8')
        payload=dict(preparation=self.binding,workflowJobId=self.binding['buildJobId'],operationId='OP-'+'a'*20)
        with self.assertRaises(RuntimeBlocked):
            subject.prepare(self.profile,payload,{})
        self.assertEqual(json.loads(path.read_text())['status'],'prepared')


class PreparationLifecycle(PreparationContracts):
    """In-memory Docker/MySQL boundary with actual durable files and hashes."""
    def setUp(self):
        super().setUp()
        self.flags='0\t0'
        self.events=[]
        self.containers={name:dict(Id=name,Image='sha256:'+name,Config={},HostConfig={},Mounts=[],
            RestartCount=0,State=dict(Running=True,StartedAt='original'),NetworkSettings={'Networks':{}})
            for name in ('front','back','db','redis','minio')}
        self.origin=dict(fingerprint='fingerprint',releaseTag='old',schemaSha256='schema',ledgerSha256='ledger',
            databaseIdentity='db\taaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee\t8.0.39\t0',backendHealth={'status':'UP'},frontendHttpStatus=200,maintenance=False)
        def sql(profile,query):
            self.events.append(query)
            if query=='SET GLOBAL super_read_only=ON;': self.flags='1\t1';return ''
            if query=='SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;': self.flags='0\t0';return ''
            if query.startswith('SELECT @@global'): return self.flags
            if query.startswith('SELECT COUNT(*)'): return '0'
            raise AssertionError(query)
        def docker(method,path):
            self.events.append(path)
            self.containers[path.split('/')[2]]['State']['Running']=True
        def stop(profile):
            self.events.append('stop-writers')
            for name in ('front','back'): self.containers[name]['State']['Running']=False
        def write(path,value):
            path.write_text(json.dumps(value),encoding='utf-8')
        def capture(profile,root,api,restart_services):
            self.assertFalse(restart_services)
            for name in ('redis','minio'): self.containers[name]['State']['Running']=False
            write(root/'recovery-containers.private.json',self.containers)
            path=root/'recovery.sql.gz';path.write_bytes(b'actual fixture bytes')
            return dict(path=str(path),sha256=file_sha(path),resources=[],tableChecksums={'t':'42'},
                        sealedDatabaseArtifactIdentity=subject.sealed_file_identity(path),
                        containersSha256=file_sha(root/'recovery-containers.private.json'))
        self.api=dict(remote=SimpleNamespace(inspect=lambda n:copy.deepcopy(self.containers[n]),sql=sql),
            check_fence=lambda p:self.assertEqual(self.flags,'0\t0'),check_storage=lambda *a,**k:None,
            observe=lambda p:copy.deepcopy(self.origin),stop_writers=stop,private_json=write,docker=docker,
            health=lambda *a: self.assertTrue(all(c['State']['Running'] for c in self.containers.values())))
        self.payload=dict(preparation=self.binding,workflowJobId=self.binding['buildJobId'],operationId='OP-'+'a'*20)
        for name,replacement in [('inventory',lambda *a:[]),('checksums',lambda *a:{'t':'42'}),('capture_materials',capture)]:
            patcher=patch.object(subject,name,replacement);patcher.start();self.addCleanup(patcher.stop)

    def prepared(self):
        result=subject.prepare(self.profile,self.payload,self.api)
        self.assertEqual(result['status'],'prepared')
        return result

    def test_preparation_holds_fence_and_all_writers_until_abort(self):
        self.prepared()
        self.assertEqual(self.flags,'1\t1')
        self.assertFalse(any(c['State']['Running'] for n,c in self.containers.items() if n!='db'))
        self.assertEqual(subject.verify(self.profile,self.binding,self.api)['origin'],self.origin)
        result=subject.abort(self.profile,self.payload,self.api)
        self.assertEqual(result['status'],'aborted')
        self.assertEqual(self.flags,'0\t0')
        self.assertTrue(all(c['State']['Running'] for c in self.containers.values()))

    def test_backup_failure_retains_reservation_and_abort_recovers_original(self):
        def fail(*a,**k):
            self.containers['redis']['State']['Running']=False
            raise OSError('capture failed')
        with patch.object(subject,'capture_materials',fail),self.assertRaises(OSError):
            subject.prepare(self.profile,self.payload,self.api)
        value,_=subject.load(self.profile,self.binding)
        self.assertEqual(value['status'],'recovery-required')
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'],'aborted')

    def test_preflight_failure_proves_not_started_without_stopping(self):
        def no_space(*a,**k): raise RuntimeBlocked('private capacity details')
        self.api['check_storage']=no_space
        result=subject.prepare(self.profile,self.payload,self.api)
        self.assertEqual(result['status'],'not-started')
        self.assertTrue(result['noTargetEffects'])
        self.assertEqual(result['preparation'],self.binding)
        self.assertNotIn('private capacity',json.dumps(result))
        self.assertNotIn('stop-writers',self.events)
        self.assertFalse((self.root/'.test-build-preparation.json').exists())

    def test_missing_database_identity_is_not_a_valid_origin(self):
        self.origin.pop('databaseIdentity')
        result=subject.prepare(self.profile,self.payload,self.api)
        self.assertEqual(result['status'],'not-started')
        self.assertNotIn('stop-writers',self.events)

    def test_changed_dump_is_not_reusable(self):
        self.prepared();value,root=subject.load(self.profile,self.binding)
        (root/'recovery.sql.gz').write_bytes(b'tampered')
        with self.assertRaisesRegex(RuntimeBlocked,'artifact changed'):
            subject.verify(self.profile,self.binding,self.api)

    def test_stopped_frontend_has_no_live_release_tag(self):
        self.prepared()
        self.origin['releaseTag']=None
        self.origin['frontendHttpStatus']=None
        self.origin['backendHealth']={'observationFailed':True}
        result=subject.verify(self.profile,self.binding,self.api)
        self.assertEqual(result['origin']['releaseTag'],'old')

    def test_stopped_then_restarted_writer_cannot_reuse_or_abort(self):
        self.prepared()
        self.containers['back']['State']['StartedAt']='another-start'
        for action in (lambda:subject.verify(self.profile,self.binding,self.api),
                       lambda:subject.abort(self.profile,self.payload,self.api)):
            with self.assertRaisesRegex(RuntimeBlocked,'restart changed'): action()

    def test_changed_fence_cannot_be_removed_by_abort(self):
        self.prepared();self.flags='1\t0'
        with self.assertRaisesRegex(RuntimeBlocked,'fence changed'):
            subject.abort(self.profile,self.payload,self.api)
        self.assertEqual(self.flags,'1\t0')

    def test_staged_package_consumes_once_without_second_capture(self):
        self.prepared();value,source=subject.load(self.profile,self.binding)
        root=self.root/'staged';root.mkdir()
        manifest=dict(testPreparation=self.binding,releaseTag=self.binding['releaseTag'],gitCommit=self.binding['gitCommit'])
        self.api['private_json'](root/'deployment-progress.private.json',{'jobId':'JOB-bbbbbbbbbb','operationId':'OP-'+'b'*20})
        self.api['private_json'](root/'stage-verified.json',dict(manifestSha256=package_identity(manifest),
            archive=dict(archiveSha256='package-sha',manifestSha256='manifest-sha')))
        record=subject.bind(self.profile,manifest,root,self.api)
        receipt=json.loads((source/'deployment-binding.private.json').read_text('utf8'))
        self.assertEqual(receipt['sealedArtifactIdentities']['recovery.sql.gz'],
                         subject.sealed_file_identity(root/'recovery.sql.gz'))
        self.assertEqual(record['jobId'],'JOB-bbbbbbbbbb')
        self.assertEqual(record['packageSha256'],'package-sha')
        self.assertTrue((root/'recovery.sql.gz').is_file())
        self.assertTrue((source/'preparation-record.private.json').is_file())
        self.assertFalse((source/'recovery.sql.gz').exists())
        self.assertEqual(self.flags,'0\t0')
        with self.assertRaises(RuntimeBlocked): subject.abort(self.profile,self.payload,self.api)
        subject.released(self.profile,self.binding)
        self.assertEqual(subject.load(self.profile,self.binding)[0]['status'],'released')

    def test_interrupted_binding_can_reverse_exact_moved_prefix(self):
        self.prepared()
        root=Path(self.profile['stagingRoot'])/self.binding['releaseTag'];root.mkdir(parents=True)
        manifest=dict(testPreparation=self.binding,releaseTag=self.binding['releaseTag'],gitCommit=self.binding['gitCommit'])
        self.api['private_json'](root/'deployment-progress.private.json',{'jobId':'JOB-bbbbbbbbbb','operationId':'OP-'+'b'*20})
        self.api['private_json'](root/'stage-verified.json',dict(manifestSha256=package_identity(manifest),
            archive=dict(archiveSha256='package-sha',manifestSha256='manifest-sha')))
        rename=os.rename
        moved=[]
        def fail_second(source,target):
            if moved: raise OSError('second rename failed')
            moved.append(str(source));return rename(source,target)
        with patch.object(subject.os,'rename',fail_second),self.assertRaises(OSError):
            subject.bind(self.profile,manifest,root,self.api)
        value,source=subject.load(self.profile,self.binding)
        self.assertEqual(value['bindingPhase'],'moving')
        with patch.object(subject,'inspect_operation',return_value=dict(action='deploy',worker='stopped',status='failed')):
            value=subject.rollback_incomplete_binding(self.profile,value,source,self.api)
        self.assertNotIn('deploymentJobId',value)
        self.assertEqual(value['cancelledDeploymentJobId'],'JOB-bbbbbbbbbb')
        self.assertTrue((source/'recovery.sql.gz').is_file())
        self.assertFalse((root/'recovery.sql.gz').exists())
        self.assertEqual(subject.verify(self.profile,self.binding,self.api)['status'],'prepared')

    def test_binding_does_not_claim_owner_until_package_identity_validated(self):
        self.prepared()
        root=self.root/'bad-stage';root.mkdir()
        manifest=dict(testPreparation=self.binding,releaseTag=self.binding['releaseTag'],gitCommit=self.binding['gitCommit'])
        self.api['private_json'](root/'deployment-progress.private.json',{'jobId':'JOB-bbbbbbbbbb','operationId':'OP-'+'b'*20})
        self.api['private_json'](root/'stage-verified.json',dict(manifestSha256='wrong'))
        with self.assertRaisesRegex(RuntimeBlocked,'package identity'):
            subject.bind(self.profile,manifest,root,self.api)
        self.assertNotIn('deploymentJobId',subject.load(self.profile,self.binding)[0])

    def test_bound_fence_release_failure_can_enter_standard_recovery(self):
        self.prepared()
        root=Path(self.profile['stagingRoot'])/self.binding['releaseTag'];root.mkdir(parents=True)
        manifest=dict(testPreparation=self.binding,releaseTag=self.binding['releaseTag'],gitCommit=self.binding['gitCommit'])
        self.api['private_json'](root/'deployment-progress.private.json',{'jobId':'JOB-bbbbbbbbbb','operationId':'OP-'+'b'*20})
        self.api['private_json'](root/'stage-verified.json',dict(manifestSha256=package_identity(manifest),
            archive=dict(archiveSha256='package-sha',manifestSha256='manifest-sha')))
        sql=self.api['remote'].sql
        def interrupted(profile,query):
            if query.startswith('SET GLOBAL super_read_only=OFF'):
                self.flags='1\t0';raise OSError('interrupted after first SET')
            return sql(profile,query)
        self.api['remote'].sql=interrupted
        with self.assertRaises(OSError):subject.bind(self.profile,manifest,root,self.api)
        self.api['remote'].sql=sql
        self.assertEqual(subject.load(self.profile,self.binding)[0]['bindingPhase'],'bound')
        record=json.loads((root/'recovery-record.private.json').read_text('utf-8'))
        subject.release_bound_fence_for_recovery(self.profile,{'originalJobId':'JOB-bbbbbbbbbb'},record,self.api)
        self.assertEqual(self.flags,'0\t0')
        self.assertFalse(self.containers['back']['State']['Running'])
        self.assertEqual(subject.load(self.profile,self.binding)[0]['status'],'deploying')


if __name__=='__main__':
    unittest.main()
