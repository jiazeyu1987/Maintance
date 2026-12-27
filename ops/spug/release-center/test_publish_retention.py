"""Test-only retention contract, including real temporary recovery payloads."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import artifact_files as files
import post_release_cleanup as cleanup
from intruoyi_recovery_agent import sealed_file_identity


class TestPublishRetention(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.tags = ['2026-12-%02d-12-00-00' % n for n in range(1, 7)]
        self.e = Mock()
        self.e.password = None
        self.e.state = dict(environments={}, jobs=[], packages=[])
        self.e.c = dict(targets={'test': dict(environment='test', stagingRoot=str(self.base))})
        images = dict(backend='sha256:'+'a'*64, frontend='sha256:'+'b'*64)
        self.e.runtime.observe.return_value = dict(releaseTag=self.tags[-1], images=images,
            maintenance=False, backendHealth=dict(status='UP'), frontendHttpStatus=200,
            fingerprint='live', schemaSha256='schema', ledgerRecords=[])
        self.manifests = {}
        for n, tag in enumerate(self.tags):
            job_id = 'JOB-%010d' % n
            root = self.base/tag
            root.mkdir()
            def artifact(name):
                path = root/name
                path.write_bytes((tag+name).encode())
                return dict(path=str(path), bytes=path.stat().st_size, sha256=files.sha(path),
                            sealedArtifactIdentity=sealed_file_identity(path))
            archive, image = artifact('release.tar'), artifact('images.tar')
            manifest = dict(releaseTag=tag, images={k:dict(id=v) for k,v in images.items()},
                            files=[dict(name='images.tar', sha256=image['sha256'])])
            (root/'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
            hashes = dict(packageSha256=archive['sha256'], manifestSha256=files.sha(root/'manifest.json'))
            sql = artifact('recovery.sql.gz')
            sql['sealedDatabaseArtifactIdentity'] = sql.pop('sealedArtifactIdentity')
            record = dict(sql, **hashes, version=1, releaseTag=tag, jobId=job_id,
                origin=dict(releaseTag='base',fingerprint='origin'),
                capturedAt='2026-12-%02dT04:00:00.123456+00:00' % (n+1),
                containersSha256=artifact('recovery-containers.private.json')['sha256'],
                resources=[dict(role=role, artifact=artifact('recovery-volume-%s.tar'%i))
                           for i,role in enumerate(('redis','minio'))])
            (root/'recovery-record.private.json').write_text(json.dumps(record), encoding='utf8')
            proof = dict(jobId=job_id, status='passed', env='test', releaseTag=tag, packageSha256=hashes['packageSha256'],
                         checks=dict(version=dict(status='passed'), upgrade=dict(status='passed',remainingApplyCount=0),
                            login=dict(status='passed',evidence=dict(authenticated=True))))
            self.job = dict(id=job_id,action='publish-test', target='test', releaseTag=tag,
                            originFingerprint='origin',status='succeeded',technicalVerification=proof)
            self.e.state['jobs'].append(self.job)
            package = dict(stage='tested', releaseTag=tag, outcomes=dict(test=dict(
                deployment=dict(status='succeeded',jobId=job_id), technical=proof)), **hashes)
            self.e.state['packages'].append(package)
            self.manifests[tag] = package,manifest
        self.e.manifest.side_effect = self.manifests.__getitem__
        self.profile = self.e.c['targets']['test']
        self.mounts = []
        self.e.runtime.call.side_effect = self.dispatch

    def dispatch(self, env, action, **kwargs):
        self.assertEqual((env,action),('test','artifact-auto-clean'))
        self.assertNotIn('resourceEntries',kwargs)
        with patch.object(files,'docker_inventory',return_value=({},set(),self.mounts)), \
                patch.object(files,'verify_cleanup_runtime'):
            return files.remote(self.profile,dict(kwargs,action=action,workflowJobId=self.job['id']))

    def clean(self):
        cleanup.run(self.e,self.job)
        self.assertIn('postReleaseCleanup',self.job)
        return self.job['postReleaseCleanup']

    def test_only_test_files_latest_three_and_references_survive(self):
        self.e.state['environments']['prod'] = dict(releaseTag=self.tags[0])
        self.e.state['jobs'].append(dict(id='failed',action='publish-test',status='failed',
            releaseTag='failed',originState=dict(releaseTag=self.tags[1])))
        report = self.clean()
        self.assertEqual(report['status'],'succeeded',report)
        self.e.runtime.observe.assert_called_once_with('test')
        self.assertEqual(len(report['environments']['test']['removed']),5)
        for tag in self.tags:
            self.assertEqual((self.base/tag/'recovery.sql.gz').exists(),tag!=self.tags[2])
            self.assertTrue((self.base/tag/'manifest.json').is_file())
        self.clean()
        self.e.runtime.call.assert_called_once()

    def test_damaged_checkpoint_does_not_count_or_get_removed(self):
        (self.base/self.tags[-2]/'recovery-volume-1.tar').write_bytes(b'changed')
        self.assertEqual(self.clean()['status'],'succeeded')
        self.assertEqual([t for t in self.tags if (self.base/t/'release.tar').exists()],self.tags[-4:])

    def test_too_few_complete_points(self):
        for tag in self.tags[1:-1]:
            (self.base/tag/'recovery.sql.gz').unlink()
        self.clean()
        self.assertTrue(all((self.base/t/'release.tar').exists() for t in self.tags))

    def test_mount_and_active_rollback(self):
        self.mounts = [str(self.base/self.tags[0]/'recovery-volume-1.tar')]
        self.e.state['jobs'][1]['rollbackPlan'] = dict(targetReleaseTag=self.tags[1],expiresAt=9999999999)
        self.clean()
        self.assertTrue((self.base/self.tags[0]/'release.tar').exists())
        self.assertTrue((self.base/self.tags[1]/'release.tar').exists())
        self.assertFalse((self.base/self.tags[2]/'release.tar').exists())

    def test_no_cleanup_after_failed_or_unverified_publish(self):
        for change in [dict(status='failed'),dict(action='mark-tested'),dict(target='prod'),
                       dict(technicalVerification={})]:
            job = dict(self.job,**change)
            cleanup.run(self.e,job)
            self.assertNotIn('postReleaseCleanup',job)
        self.e.runtime.call.assert_not_called()

    def test_runtime_drift_does_not_change_success(self):
        self.e.runtime.observe.return_value['releaseTag']=self.tags[1]
        self.assertEqual(self.clean()['status'],'failed')
        self.assertEqual(self.job['status'],'succeeded')
        self.e.runtime.call.assert_not_called()

    def test_wrong_environment_rejected(self):
        self.profile['environment']='backup'
        self.assertEqual(self.clean()['status'],'failed')
        self.assertTrue(all((self.base/t/'release.tar').exists() for t in self.tags))

    def test_test_retry_has_its_own_job_and_no_other_targets(self):
        import threading
        self.e.lock = threading.RLock()
        self.e.worker = None
        self.job['postReleaseCleanup'] = dict(status='failed')
        with patch('threading.Thread'):
            cleanup.submit_retry(self.e, dict(jobId=self.job['id'],requestId='request-1234'),'operator')
        retry = self.e.state['jobs'][0]
        self.assertEqual(retry['target'],'test')
        retry['status']='succeeded'
        cleanup.run(self.e,retry)
        self.assertEqual(retry['postReleaseCleanup']['status'],'succeeded')
        self.e.runtime.observe.assert_called_once_with('test')
        self.assertNotIn('resourceEntries',self.e.runtime.call.call_args.kwargs)

    def test_final_cleanup_keeps_window_even_for_tested_before_promotion(self):
        entries = cleanup.test_checkpoints(self.e,self.e.state)
        payload = dict(testCheckpoints=entries, entries=entries, resourceEntries=entries,
                       protectedTags=[], currentReleaseTag=self.tags[-1])
        with patch.object(files,'docker_inventory',return_value=({},set(),[])):
            plan = files.protect_test_checkpoints(self.base,payload,{})
        self.assertEqual(set(plan['protectedTags']),set(self.tags[-3:]))

    def test_maintenance_or_other_active_job_blocks_deletion(self):
        self.e.state['jobs'].append(dict(id='busy',action='publish-test',status='running'))
        self.assertEqual(self.clean()['status'],'failed')
        self.e.runtime.call.assert_not_called()

    def test_invalid_manifest_and_mismatched_technical_receipt_stay(self):
        (self.base/self.tags[0]/'manifest.json').write_bytes(b'changed')
        self.e.state['jobs'][1]['technicalVerification']['packageSha256']='b'*64
        self.clean()
        self.assertTrue((self.base/self.tags[0]/'release.tar').is_file())
        self.assertTrue((self.base/self.tags[1]/'recovery.sql.gz').is_file())

    def test_capture_order_and_protected_origins(self):
        root=self.base/self.tags[0]
        f=root/'recovery-record.private.json'
        rec=json.loads(f.read_text('utf8'))
        rec['capturedAt']='2026-12-05T06:00:00.000003+00:00'
        f.write_text(json.dumps(rec),encoding='utf8')
        self.assertEqual(self.clean()['environments']['test']['retainedTestCheckpoints'],
                         [self.tags[5],self.tags[0],self.tags[4]])

    def test_damaged_active_checkpoint_never_triggers_deletion(self):
        (self.base/self.tags[-1]/'recovery-volume-0.tar').unlink()
        result=self.clean()
        self.assertEqual(result['status'],'failed')
        self.assertTrue(all((self.base/t/'release.tar').exists() for t in self.tags))

    def test_parallel_receipt_avoids_rereading_protected_payloads(self):
        tag=self.tags[-1]
        root=self.base/tag
        record=root/'recovery-record.private.json'
        value=json.loads(record.read_text('utf8'))
        binding=dict(version='TestBuildPreparation/v1', releaseTag=tag,
                     gitCommit='c'*40, buildJobId='JOB-0011223344')
        value['preparation']=binding
        self.manifests[tag][1]['testPreparation']=binding
        record.write_text(json.dumps(value), encoding='utf8')
        source=self.base/'.test-build-preparations'/binding['buildJobId']/tag
        source.mkdir(parents=True)
        paths=[root/'recovery.sql.gz']+[Path(r['artifact']['path']) for r in value['resources']]
        receipt=dict(deploymentJobId=value['jobId'],root=str(root),recoveryRecordSha256=files.sha(record),
                     sealedArtifactIdentities={p.name:sealed_file_identity(p) for p in paths})
        f=source/'deployment-binding.private.json'
        f.write_text(json.dumps(receipt), encoding='utf8')
        entry=cleanup.test_checkpoints(self.e,self.e.state)[-1]
        with patch.object(files,'sha',wraps=files.sha) as digest:
            self.assertIsNotNone(files.checkpoint_time(self.base,entry,[]))
            self.assertFalse(any(args[0] in paths for args,_ in digest.call_args_list))
        receipt['sealedArtifactIdentities'][paths[0].name]['ctimeNs']+=1
        f.write_text(json.dumps(receipt), encoding='utf8')
        self.assertIsNone(files.checkpoint_time(self.base,entry,[]))

    def test_parallel_binding_allows_verified_rename_but_not_replacement(self):
        import time
        def prepare(tag, corrupt=False):
            root=self.base/tag
            f=root/'recovery-record.private.json'
            record=json.loads(f.read_text('utf8'))
            binding=dict(version='TestBuildPreparation/v1',releaseTag=tag,
                         gitCommit='c'*40,buildJobId='JOB-0011223344')
            record['preparation']=binding
            self.manifests[tag][1]['testPreparation']=binding
            sql=root/'recovery.sql.gz'
            incoming=self.base/'pending.sql.gz'
            sql.rename(incoming)
            time.sleep(0.01)
            incoming.rename(sql)
            if corrupt:
                sql.write_bytes(b'x'*record['bytes'])
            f.write_text(json.dumps(record), encoding='utf8')
        prepare(self.tags[-1])
        prepare(self.tags[-2], True)
        result=self.clean()
        self.assertEqual(result['status'],'succeeded',result)
        self.assertEqual(result['environments']['test']['retainedTestCheckpoints'],
                         [self.tags[5],self.tags[3],self.tags[2]])
