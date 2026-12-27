"""Ordering contracts. Mocked transports here are unit boundaries, not E2E evidence."""
import copy
import datetime
import threading
import unittest
from unittest.mock import Mock, patch

from executor import Executor
from intruoyi_executor import IntRuoyiExecutor
from release_order import deployment_block, deployment_blocks, production_recovery_digest, release_order
import production_recovery as client


def bind_workflow(package,config):
    import secrets
    config['productionRecoveryProofMaxAgeSeconds']=7200
    config['productionRecoveryBridge']=dict(bridgeKey=secrets.token_hex(32),sourceConfigRef='source',
        origin='http://127.0.0.1:18080',targetFingerprint='2'*64)
    proof=package['productionRecovery']
    identity='prod-'+'a'*32
    proof.update(workflowId=identity,sourceConfigRef='source')
    workflow=dict(state='PASSED',backupKind=proof['backup']['backupKind'],
        **{k:proof[k] for k in ('releaseTag','packageSha256','manifestSha256','workflowId',
            'targetConfigRef','sourceConfigRef','targetFingerprint','sourceFingerprint')})
    for k in ('backup','restore','cleanup'):
        workflow[k+'OperationId']=proof[k]['operationId']=identity+'-'+k
    proof['backup']['archiveReadback']['operationId']=identity+'-backup'
    proof['evidenceDigest']=production_recovery_digest(proof)
    package['productionRecoveryWorkflow']=workflow
    package['productionRecoverySeal']=client.mac(config['productionRecoveryBridge']['bridgeKey'],b'production-proof-v1',proof)

OLD = '2026-10-24-01-00-00'
CANDIDATE = '2026-10-24-02-00-00'
NEW = '2026-10-24-03-00-00'


class OrderingTests(unittest.TestCase):
    def setUp(self):
        self.package = dict(releaseTag=CANDIDATE, stage='built', baseline=False,
                            outcomes={'prod': {'acceptance': {'status': 'passed'}}})
        self.environments = {env: dict(releaseTag=OLD, maintenance=False) for env in ('test', 'prod', 'backup')}

    def test_target_old_new_and_same(self):
        for action, target in [('publish-test', 'test'), ('promote-prod', 'prod'), ('promote-backup', 'backup')]:
            with self.subTest(action=action):
                environments = copy.deepcopy(self.environments)
                if target == 'backup': environments['prod']['releaseTag'] = CANDIDATE
                initial = deployment_block(action, self.package, environments,
                                           require_production_recovery=action == 'promote-prod')
                if action == 'promote-prod':
                    self.assertIn('PRODUCTION_RECOVERY_REQUIRED', initial or '')
                else:
                    self.assertIsNone(initial)
                environments[target]['releaseTag'] = NEW
                self.assertIn('STALE_RELEASE', deployment_block(action, self.package, environments,
                                                                require_production_recovery=action == 'promote-prod'))
                environments[target]['releaseTag'] = CANDIDATE
                self.assertIn('RELEASE_ALREADY_DEPLOYED', deployment_block(action, self.package, environments,
                                                                           require_production_recovery=action == 'promote-prod'))

    def test_bad_version_never_gets_lexical_order(self):
        for invalid in [None, '', 'R1', '2026-2-01-00-00-00', '2026-02-30-00-00-00', '2026-10-24-25-00-00']:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError): release_order(invalid)
                self.environments['prod']['releaseTag'] = invalid
                self.assertIn('RELEASE_ORDER_UNKNOWN', deployment_block('promote-prod', self.package, self.environments))
        self.assertIn('RELEASE_ORDER_UNKNOWN', deployment_block('promote-prod', self.package, {}))

    def test_new_build_and_list_reordering_do_not_retire_candidate(self):
        state = dict(environments=self.environments, packages=[dict(releaseTag=NEW), self.package])
        original = copy.deepcopy(state)
        self.assertIn('promote-prod', deployment_blocks(state, require_production_recovery=True)[CANDIDATE])
        self.assertEqual(state, original)
        state['packages'].reverse()
        self.assertIn('promote-prod', deployment_blocks(state, require_production_recovery=True)[CANDIDATE])

    def test_test_can_lead_production_without_retiring_formal_candidate(self):
        self.environments['test']['releaseTag'] = NEW
        self.assertIn('PRODUCTION_RECOVERY_REQUIRED', deployment_block('promote-prod', self.package, self.environments,
                                                                        require_production_recovery=True) or '')

    def test_production_recovery_must_match_tag_package_origin_chain_and_target(self):
        self.environments['prod']['fingerprint'] = '1'*64
        self.environments['rehearsal'] = dict(fingerprint='2'*64)
        self.package.update(packageSha256='a'*64, manifestSha256='b'*64)
        now = datetime.datetime.now(datetime.timezone.utc)
        fmt = lambda value: value.isoformat().replace('+00:00', 'Z')
        self.package['productionRecovery'] = dict(
            version='ProductionRecoveryProof/v1', status='PASSED', releaseTag=CANDIDATE,
            packageSha256='a'*64, manifestSha256='b'*64,
            sourceFingerprint='1'*64, chainDigest='c'*64,
            createdAt=fmt(now-datetime.timedelta(minutes=5)), expiresAt=fmt(now+datetime.timedelta(hours=1)),
            targetConfigRef='isolated-target-ref', targetFingerprint='2'*64,
            backup=dict(operationId='backup-operation', state='SUCCEEDED', backupKind='INCREMENTAL',
                        sourceFingerprint='1'*64,
                        completedAt=fmt(now-datetime.timedelta(minutes=4)),
                        generationId='generation-1', planDigest='e'*64,
                        baseFullRef='full-base', parentChainRef='parent-chain', recoveryPointRef='restore-point',
                        chainDigest='c'*64, manifestDigest='d'*64,
                        archiveReadback=dict(status='PASSED', operationId='backup-operation',
                            chainDigest='c'*64, manifestDigest='d'*64,
                            independentAuthenticatedReadback=True, allMembersVerified=True,
                            checkedAt=fmt(now-datetime.timedelta(minutes=3)))),
            cleanup=dict(confirmed=True, planDigest='f'*64, targetConfigRef='isolated-target-ref',
                         previewDigest='f'*64, confirmedDigest='f'*64,
                         nasAndArchiveExcluded=True, sharedMountsExcluded=True,
                         unknownOwnershipExcluded=True, protectedResourcesPreserved=True,
                         confirmedAt=fmt(now-datetime.timedelta(minutes=2,seconds=30))),
            restore=dict(operationId='restore-operation', state='SUCCEEDED', recoveryPointRef='restore-point',
                         chainDigest='c'*64, targetConfigRef='isolated-target-ref',targetFingerprint='2'*64,
                         completedAt=fmt(now-datetime.timedelta(minutes=2))),
            checks=dict(database='PASSED', objects='PASSED', versionConfig='PASSED', backendHealth='UP',
                        frontendHttpStatus=200, keyBusinessPages='PASSED', reportDigest='a'*64,
                        sourceFingerprint='1'*64,targetFingerprint='2'*64,
                        checkedAt=fmt(now-datetime.timedelta(minutes=1))))
        config={}
        bind_workflow(self.package,config)
        self.environments=client.environments(config,self.environments)
        self.assertIsNone(deployment_block('promote-prod', self.package, self.environments,
                                           require_production_recovery=True,max_recovery_age_seconds=7200))
        for max_age in (None, 0, -1, True, '7200'):
            with self.subTest(max_age=max_age):
                self.assertIn('PRODUCTION_RECOVERY_REQUIRED', deployment_block('promote-prod',self.package,
                    self.environments,require_production_recovery=True,
                    max_recovery_age_seconds=max_age) or '')
        for path, changes in [
            (('releaseTag',), dict(releaseTag=NEW)),
            (('packageSha256',), dict(packageSha256='other-package')),
            (('manifestSha256',), dict(manifestSha256='other-manifest')),
            (('sourceFingerprint',), dict(sourceFingerprint='changed-origin')),
            (('chainDigest',), dict(chainDigest='other-chain')),
            (('targetFingerprint',), dict(targetFingerprint='changed-target')),
            (('backup','state'), dict(backup=dict(self.package['productionRecovery']['backup'], state='UNKNOWN'))),
            (('restore','state'), dict(restore=dict(self.package['productionRecovery']['restore'], state='FAILED'))),
            (('archive','operationId'), dict(archiveReadback=dict(
                self.package['productionRecovery']['backup']['archiveReadback'], operationId='other-operation'))),
            (('backup','timeline'), dict(backup=dict(
                self.package['productionRecovery']['backup'], completedAt=fmt(now-datetime.timedelta(minutes=7))))),
            (('archive','timeline'), dict(archiveReadback=dict(
                self.package['productionRecovery']['backup']['archiveReadback'],
                checkedAt=fmt(now-datetime.timedelta(minutes=5))))),
            (('cleanup','confirmedDigest'), dict(cleanup=dict(
                self.package['productionRecovery']['cleanup'], confirmedDigest='0'*64))),
            (('cleanup','mounts'), dict(cleanup=dict(
                self.package['productionRecovery']['cleanup'], sharedMountsExcluded=False))),
            (('cleanup','ownership'), dict(cleanup=dict(
                self.package['productionRecovery']['cleanup'], unknownOwnershipExcluded=False))),
            (('cleanup','timeline'), dict(cleanup=dict(
                self.package['productionRecovery']['cleanup'],
                confirmedAt=fmt(now-datetime.timedelta(minutes=4))))),
            (('restore','targetFingerprint'), dict(restore=dict(
                self.package['productionRecovery']['restore'], targetFingerprint='3'*64))),
            (('restore','timeline'), dict(restore=dict(
                self.package['productionRecovery']['restore'],
                completedAt=fmt(now-datetime.timedelta(minutes=3))))),
            (('checks','objects'), dict(checks=dict(self.package['productionRecovery']['checks'], objects='FAILED'))),
            (('checks','timeline'), dict(checks=dict(
                self.package['productionRecovery']['checks'],
                checkedAt=fmt(now-datetime.timedelta(minutes=3))))),
            (('expired',), dict(expiresAt=fmt(now-datetime.timedelta(seconds=1)))),
        ]:
            record = copy.deepcopy(self.package['productionRecovery'])
            if len(path) == 1:
                if path[0] == 'expired': record['expiresAt'] = changes['expiresAt']
                else: record[path[0]] = changes[path[0]]
            elif path[0] in ('backup','restore'):
                record[path[0]] = changes[path[0]]
            elif path[0] == 'archive':
                record['backup']['archiveReadback'] = changes['archiveReadback']
            elif path[0] == 'cleanup':
                record['cleanup'] = changes['cleanup']
            elif path[0] == 'checks':
                record['checks'] = changes['checks']
            else:
                record[path[0]][path[1]] = changes[path[0]][path[1]]
            record['evidenceDigest'] = production_recovery_digest(record)
            package = dict(self.package, productionRecovery=record)
            package['productionRecoverySeal']=client.mac(config['productionRecoveryBridge']['bridgeKey'],b'production-proof-v1',record)
            with self.subTest(path=path):
                self.assertIn('PRODUCTION_RECOVERY_REQUIRED', deployment_block('promote-prod', package, self.environments,
                    require_production_recovery=True,max_recovery_age_seconds=7200) or '')

    def test_backup_rejects_historical_production_acceptance(self):
        self.environments['prod']['releaseTag'] = NEW
        self.assertIn('PRODUCTION_PACKAGE_CHANGED', deployment_block('promote-backup', self.package, self.environments))

    def test_backup_requires_current_acceptance_and_open_admission(self):
        self.environments['prod']['releaseTag'] = CANDIDATE
        self.package['outcomes']['prod']['acceptance']['status'] = 'failed'
        self.assertIn('PRODUCTION_NOT_ACCEPTED', deployment_block('promote-backup', self.package, self.environments))
        self.package['outcomes']['prod']['acceptance']['status'] = 'passed'
        for changes in [dict(maintenance=True), dict(maintenance=None), dict(maintenanceUnknown=True)]:
            with self.subTest(changes=changes):
                self.environments['prod'] = dict(releaseTag=CANDIDATE, maintenance=False, **{k:v for k,v in changes.items() if k!='maintenance'})
                self.environments['prod'].update(changes)
                self.assertIn('PRODUCTION_NOT_OPEN', deployment_block('promote-backup', self.package, self.environments))

    def test_recovery_and_continuations_not_treated_as_normal_deployments(self):
        self.environments['prod']['releaseTag'] = NEW
        for action in ['recover-release', 'accept-recovery', 'resolve-task', 'upgrade-rehearsal', 'accept-prod']:
            self.assertIsNone(deployment_block(action, self.package, self.environments))


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.executor = object.__new__(Executor)
        self.executor.c = {}
        self.executor.lock = threading.RLock()
        self.package = dict(releaseTag=CANDIDATE, stage='built', baseline=False)
        self.executor.state = dict(packages=[self.package], jobs=[], environments={'test': dict(releaseTag=NEW)})
        self.executor.manifest = Mock(return_value=(self.package, {}))
        self.executor.save = Mock()
        self.payload = dict(requestId='request-order-001', releaseTag=CANDIDATE)

    def test_stale_request_creates_no_job_or_worker(self):
        with patch('executor.threading.Thread') as thread:
            with self.assertRaisesRegex(ValueError, 'STALE_RELEASE'):
                self.executor.submit('publish-test', self.payload, 'unit')
            thread.assert_not_called()
        self.assertEqual(self.executor.state['jobs'], [])
        self.executor.save.assert_not_called()

    def test_fresh_request_still_creates_one_task(self):
        self.executor.state['environments']['test']['releaseTag'] = OLD
        with patch('executor.threading.Thread') as thread:
            job = self.executor.submit('publish-test', self.payload, 'unit')
            thread.return_value.start.assert_called_once()
        self.assertEqual(job['releaseTag'], CANDIDATE)

    def test_duplicate_request_returns_original_after_new_version_deployed(self):
        job = dict(action='publish-test', payload=self.payload, requestId=self.payload['requestId'], status='succeeded')
        self.executor.state['jobs'] = [job]
        self.assertIs(self.executor.submit('publish-test', self.payload, 'unit'), job)
        self.executor.manifest.assert_not_called()

    def test_remote_duplicate_does_not_repeat_changed_prerequisites(self):
        remote = object.__new__(IntRuoyiExecutor)
        remote.c = dict(applicationId='intruoyi')
        remote.lock = threading.RLock()
        payload = dict(self.payload, applicationId='intruoyi')
        job = dict(action='promote-backup', payload=payload, requestId=payload['requestId'], status='succeeded')
        remote.state = dict(jobs=[job], packages=[], environments={})
        self.assertIs(remote.submit('promote-backup', payload, 'unit'), job)

    def test_int_ruoyi_promotion_submission_gate_requires_recovery_proof(self):
        remote=object.__new__(IntRuoyiExecutor)
        remote.c=dict(runtimeKind='remote-intruoyi')
        remote.state=dict(environments={'prod':dict(releaseTag=OLD,fingerprint='1'*64),
                                        'rehearsal':dict(fingerprint='2'*64)})
        with self.assertRaisesRegex(ValueError,'PRODUCTION_RECOVERY_REQUIRED'):
            remote.check_deployment_order('promote-prod',
                dict(releaseTag=CANDIDATE,packageSha256='package',manifestSha256='manifest'),
                remote.state['environments'])

    def test_worker_rechecks_when_target_changed_after_submission(self):
        self.executor.state['environments']['test']['releaseTag'] = OLD
        self.executor.password = 'private'
        self.executor.package = self.executor.manifest
        self.executor.log = Mock()
        self.executor.audit_target = Mock()
        self.executor.fingerprint = Mock(return_value='current')
        self.executor.deploy = Mock()
        with patch('executor.threading.Thread'):
            job = self.executor.submit('publish-test', self.payload, 'unit')
        self.executor.state['environments']['test']['releaseTag'] = NEW
        self.executor.execute(job)
        self.assertEqual(job['status'], 'failed')
        self.assertIn('STALE_RELEASE', job['error'])
        self.executor.deploy.assert_not_called()
        self.assertFalse(job.get('effectsStarted'))

    def test_remote_observation_overrides_stale_registered_version(self):
        remote = object.__new__(IntRuoyiExecutor)
        remote.c = {}
        remote.state = self.executor.state
        remote.state['environments']['test']['releaseTag'] = OLD
        remote.step = Mock()
        remote.runtime = Mock()
        remote.runtime.observe.return_value = dict(releaseTag=NEW)
        with self.assertRaisesRegex(ValueError, 'STALE_RELEASE'):
            remote.deploy('test', self.package, {}, dict(action='publish-test'))
        remote.runtime.stage.assert_not_called()
        remote.runtime.deploy.assert_not_called()


if __name__ == '__main__': unittest.main()
