import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import intruoyi_executor as executor
import intruoyi_runtime_agent as agent


class StopRecoveryTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        job, op = 'JOB-0123456789', 'OP-' + 'a'*20
        tag = '2026-12-01-01-02-03'
        path = Path(work.name).resolve() / 'attempts' / job
        self.root = path / tag
        self.root.mkdir(parents=True)
        self.profile = dict(environment='prod', stagingRoot=str(path), operationLockRoot=str(path.parent.parent),
                            frontend='web', backend='app', writers=['app'])
        self.manifest = dict(releaseTag=tag)
        self.save('manifest.json', self.manifest)
        digest = agent.file_sha(self.root/'manifest.json')
        self.save('stage-verified.json', dict(manifestSha256=agent.package_identity(self.manifest),
                  archive=dict(manifestSha256=digest, archiveSha256='a'*64)))
        self.save('deployment-progress.private.json', dict(jobId=job, operationId=op, releaseTag=tag, phase='failed', observedAt='2026-12-01T01:02:04.123Z'))
        self.apps = {k:dict(Id=k, Image=k, Config={}, HostConfig={}, State=dict(Running=True, StartedAt='2026-12-01T01:03:04.123456789Z'))
                     for k in ('backend','frontend')}
        self.save('application-before-stop.private.json', self.apps)
        self.obs = dict(fingerprint='f'*64, releaseTag='old', components={
            k:dict(containerId=k, imageId=k, running=True) for k in ('backend','database','frontend')})
        self.pkg = dict(releaseTag=tag, manifestSha256=digest, packageSha256='a'*64)
        self.job = dict(id=job, action='promote-prod', target='prod', status='failed', effectsStarted=True,
            releaseTag=tag, originFingerprint='f'*64, originState=deepcopy(self.obs), finishedAt='done',
            error='Writer did not stop gracefully: app', currentStep='remote-deploy-starting-side-effects',
            remoteOperations=[dict(action='deploy', env='prod', operationId=op)],
            workflowPolicy=dict(productionRecovery='external', externalRecoveryConfirmed=True),
            productionRecoverySelection=dict(self.pkg, sourceFingerprint='f'*64, sourceReleaseTag='old'))
        self.receipt = dict(action='deploy', status='failed', worker='stopped', errorType='RuntimeBlocked')
        self.sql = '0'

    def save(self, name, data):
        (self.root/name).write_text(json.dumps(data), encoding='utf8')

    def verify(self):
        proof = executor.production_stop_proof(self.job, self.pkg)
        payload = dict(releaseTag=self.job['releaseTag'], jobId=self.job['id'],
                       originFingerprint=self.job['originFingerprint'], productionStop=proof)
        with patch.object(agent, 'directory', return_value=self.root), \
             patch('operation_journal.inspect', return_value=self.receipt), \
             patch.object(agent.remote, 'sql', return_value=self.sql), \
             patch.object(agent.remote, 'inspect', side_effect=lambda n:self.apps[{'web':'frontend','app':'backend'}[n]]):
            return agent.verify_production_stop(self.profile, payload, self.obs)

    def test_origin_only(self):
        evidence = self.verify()
        self.assertFalse(evidence['databaseRestored'])
        self.assertEqual(evidence['jobId'], self.job['id'])
        self.assertEqual(evidence['recoveryKind'], 'production-writer-stop')

    def test_wrong_owner_or_progress(self):
        for obj, key, bad in [
                (self.job,'target','test'), (self.job,'status','interrupted'), (self.job,'error','other'),
                (self.job,'migrationExecution',{'migrations':[1]}), (self.job,'technicalVerification',{'status':'failed'}),
                (self.job['workflowPolicy'],'productionRecovery','checkpoint'),
                (self.job['productionRecoverySelection'],'sourceFingerprint','other'),
                (self.pkg,'packageSha256','other'), (self.receipt,'worker','running'),
                (self.receipt,'status','succeeded'), (self.obs,'fingerprint','changed'),
                (self.obs['components']['database'],'containerId','new'),
                (self.apps['backend']['State'],'StartedAt','2026-12-01T01:00:00.000Z'),
                (self.apps['backend'],'Config',{'changed':True}), (self.profile,'environment','test'),
                (self.job['remoteOperations'][0],'operationId','OP-'+'b'*20)]:
            with self.subTest(key=key), patch.dict(obj,{key:bad}), self.assertRaises((ValueError,agent.RuntimeBlocked)):
                self.verify()

    def test_effects(self):
        for name in ('external-recovery.private.json','deployment-pending.json','recovery-record.private.json',
                     'backend-before-replace.private.json','manual-recovery-confirmed.private.json'):
            self.save(name,{})
            with self.subTest(name=name), self.assertRaises(agent.RuntimeBlocked):
                self.verify()
            (self.root/name).unlink()
        self.sql = '1'
        with self.assertRaises(agent.RuntimeBlocked):
            self.verify()
