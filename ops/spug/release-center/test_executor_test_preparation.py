"""Executor admission tests; no remote backup claims."""
import copy
import threading
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from intruoyi_executor import _IntRuoyiExecutor


class PreparationAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.e = _IntRuoyiExecutor.__new__(_IntRuoyiExecutor)
        self.binding = dict(version='TestBuildPreparation/v1', buildJobId='JOB-1111111111',
                            releaseTag='2026-12-07-22-00-00', gitCommit='a'*40)
        self.owner = dict(id=self.binding['buildJobId'], action='build-release', status='succeeded',
                          releaseTag=self.binding['releaseTag'], testPreparation=dict(binding=self.binding, status='prepared'))
        self.e.state = dict(jobs=[self.owner], packages=[dict(releaseTag=self.binding['releaseTag'], testPreparation=self.binding)], environments={})
        self.e.lock = threading.RLock()
        self.e.save = lambda: None

    def test_pending_preparation_blocks_new_build_and_registration(self):
        for action in ('build-release', 'register-targets', 'resolve-task', 'promote-prod'):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, 'preparation'):
                self.e.check_test_preparation_admission(action, {})

    def test_same_package_can_publish_but_other_package_cannot(self):
        self.e.check_test_preparation_admission('publish-test', dict(releaseTag=self.binding['releaseTag']))
        with self.assertRaises(ValueError):
            self.e.check_test_preparation_admission('publish-test', dict(releaseTag='other'))

    def test_unknown_preparation_cannot_publish(self):
        self.owner['testPreparation']['status'] = 'recovery-required'
        with self.assertRaises(ValueError):
            self.e.check_test_preparation_admission('publish-test', dict(releaseTag=self.binding['releaseTag']))
        self.e.check_test_preparation_admission('abort-test-preparation', dict(jobId=self.owner['id']))

    def test_aborted_preparation_does_not_block_new_build(self):
        for terminal in ('aborted','recovered','not-started'):
            self.owner['testPreparation']['status'] = terminal
            self.e.check_test_preparation_admission('build-release', {})

    def test_prepare_option_is_strict_boolean_and_build_only(self):
        for action, value in [('build-release','true'), ('build-release',1), ('publish-test',False)]:
            with self.subTest(action=action,value=value), self.assertRaises(ValueError):
                self.e.check_test_preparation_admission(action,dict(prepareTest=value))

    def test_binding_requires_exact_build_owner(self):
        bad = copy.deepcopy(self.binding); bad['gitCommit']='b'*40
        with self.assertRaises(ValueError):
            self.e.test_preparation_owner(bad)

    def test_cancellation_uses_unique_original_operation_only(self):
        self.owner.update(status='failed', remoteOperations=[
            dict(env='test', action='prepare-test-build', operationId='OP-'+'1'*20)])
        self.owner['testPreparation']['status'] = 'recovery-required'
        self.e.runtime = Mock()
        self.e.runtime.call.side_effect = ValueError('unconfirmed')
        job = dict(id='JOB-2222222222', testPreparationBinding=self.binding)
        with self.assertRaisesRegex(ValueError, 'unconfirmed'):
            self.e.abort_test_preparation(job)
        self.assertEqual(self.e.runtime.call.call_args.kwargs['preparationOperationId'], 'OP-'+'1'*20)
        self.owner['remoteOperations'].append(dict(env='test', action='prepare-test-build', operationId='OP-'+'2'*20))
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            self.e.abort_test_preparation(job)
        self.assertEqual(self.e.runtime.call.call_count, 1)
        self.assertEqual(self.owner['testPreparation']['status'], 'recovery-required')

    def test_abort_validates_receipt_before_releasing_owner(self):
        self.e.runtime=SimpleNamespace(call=lambda *a,**kw: dict(status='aborted',preparation={},observation={}))
        job=dict(id='JOB-2222222222',payload=dict(jobId=self.owner['id']),testPreparationBinding=self.binding)
        with self.assertRaises(ValueError):
            self.e.abort_test_preparation(job)
        self.assertEqual(self.owner['testPreparation']['status'],'prepared')

    def test_abort_preserves_failure_and_requires_actual_healthy_observation(self):
        self.owner.update(status='failed',error='original build failure')
        observed=dict(releaseTag='old',maintenance=False,readOnly=dict(read_only=False,super_read_only=False),
                      backendHealth=dict(status='UP'),frontendHttpStatus=200,images=dict(backend='sha256:'+'a'*64,frontend='sha256:'+'b'*64),
                      fingerprint='origin',schemaSha256='schema',ledgerSha256='ledger',ledgerRecords=[])
        self.e.runtime=SimpleNamespace(call=lambda *a,**kw: dict(status='aborted',preparation=self.binding,observation=observed))
        self.e.state['environments']['test']=dict(observed)
        job=dict(id='JOB-2222222222',payload=dict(jobId=self.owner['id']),testPreparationBinding=self.binding)
        self.e.abort_test_preparation(job)
        self.assertEqual(self.owner['status'],'failed')
        self.assertEqual(self.owner['testPreparation']['status'],'aborted')
        self.assertEqual(job['status'],'succeeded')

    def test_precheck_prepared_observation_never_reads_running_health(self):
        from release_precheck import preparation_observation
        runtime=Mock()
        runtime.prepared_origin.return_value={'fingerprint':'original'}
        self.assertEqual(preparation_observation(runtime, self.binding), {'fingerprint':'original'})
        runtime.prepared_origin.assert_called_once_with('test',self.binding)
        runtime.observe.assert_not_called()

    def test_known_stopped_preparation_inspection_cannot_close_build(self):
        import interruption
        original=dict(self.owner,status='interrupted',effectsStarted=True,localProcessTracking=True,localProcesses=[],
                      remoteOperations=[dict(operationId='OP-'+'a'*20,env='test',action='prepare-test-build')])
        self.e.runtime=SimpleNamespace(call=Mock(return_value=dict(operationId='OP-'+'a'*20,
            jobId=original['id'],action='prepare-test-build',status='succeeded',worker='stopped')))
        evidence=interruption.inspect(self.e,original)
        self.assertEqual(evidence['disposition'],'preparation-cancel-required')
        self.e.runtime.call.assert_called_once_with('test','inspect-operation',
            originalOperationId='OP-'+'a'*20,originalJobId=original['id'])
        self.assertNotIn('resolution',original)

    def test_unknown_preparation_receipt_remains_unknown(self):
        import interruption
        original=dict(self.owner,status='interrupted',effectsStarted=True,localProcessTracking=True,localProcesses=[],
                      remoteOperations=[dict(operationId='OP-'+'a'*20,env='test',action='prepare-test-build')])
        self.e.runtime=SimpleNamespace(call=Mock(return_value=dict(operationId='OP-'+'a'*20,
            jobId=original['id'],status='unknown',worker='unknown')))
        self.assertEqual(interruption.inspect(self.e,original)['disposition'],'unknown')

    def test_full_precheck_labels_stopped_target_without_health_claim(self):
        import release_precheck
        from test_release_precheck import PrecheckTest
        fixture = PrecheckTest(); fixture.setUp()
        e = fixture.e
        binding = dict(self.binding, releaseTag=fixture.package['releaseTag'])
        owner = dict(self.owner, releaseTag=binding['releaseTag'],
                     testPreparation=dict(binding=binding,status='prepared'))
        e.state['jobs'].append(owner)
        fixture.package['testPreparation'] = binding
        job = fixture.job()
        e.bind_test_preparation_job(job)
        remote = Mock()
        remote.prepared_origin.return_value = fixture.obs
        remote.call.return_value = {'checks':[dict(id='writers',status='passed',label='停写身份',detail='verified')]}
        e.runtime = remote
        with patch('release_precheck.nas_storage',return_value={}), \
             patch('release_precheck.Runtime',return_value=Mock()), \
             patch('release_capacity.package_capacity',return_value={}):
            release_precheck.execute(e,job)
        self.assertEqual(job['result']['status'],'passed')
        health=next(row for row in job['result']['checks'] if row['id']=='test-health')
        self.assertEqual(health['evidence']['status'],'prepared-stopped')
        self.assertEqual(health['evidence']['currentHealth'],'not-claimed')
        self.assertNotIn('backendHealth',health['evidence'])
        remote.observe.assert_not_called()
        remote.prepared_origin.assert_called_once_with('test',binding)

    def test_abort_helper_rejects_healthy_but_different_origin(self):
        from intruoyi_executor import validate_aborted_preparation
        observed=dict(releaseTag='old',maintenance=False,readOnly=dict(read_only=False,super_read_only=False),
                      backendHealth=dict(status='UP'),frontendHttpStatus=200,images=dict(backend='sha256:'+'a'*64,frontend='sha256:'+'b'*64),
                      fingerprint='other',schemaSha256='schema',ledgerSha256='ledger',ledgerRecords=[])
        self.e.state['environments']['test']=dict(observed,fingerprint='original')
        with self.assertRaises(ValueError):
            validate_aborted_preparation(self.e,self.owner,dict(status='aborted',preparation=self.binding,observation=observed))
        self.assertNotIn('resolution',self.owner)

    def test_failed_prebinding_publish_can_cancel_using_original_deploy_identity(self):
        self.e.worker=None
        publish=dict(id='JOB-3333333333',action='publish-test',status='interrupted',effectsStarted=True,
                     testPreparationBinding=self.binding,releaseTag=self.binding['releaseTag'])
        self.e.state['jobs'].append(publish)
        with patch('intruoyi_executor.threading.Thread'):
            job=self.e.submit_test_preparation_abort(dict(jobId=self.owner['id'],requestId='cancel',note='Cancel incomplete binding'),'operator')
        self.assertEqual(job['preparationOriginalJobId'],publish['id'])
        self.assertNotIn('originalJobId',job['payload'])

    def test_verified_abort_closes_prior_cancel_attempt_and_failed_publish(self):
        publish=dict(id='JOB-3333333333',action='publish-test',status='interrupted',effectsStarted=True,
                     testPreparationBinding=self.binding,releaseTag=self.binding['releaseTag'])
        previous=dict(id='JOB-4444444444',action='abort-test-preparation',status='interrupted',effectsStarted=True,
                      testPreparationBinding=self.binding)
        self.e.state['jobs'] += [publish,previous]
        observed=dict(releaseTag='old',maintenance=False,readOnly=dict(read_only=False,super_read_only=False),
                      backendHealth=dict(status='UP'),frontendHttpStatus=200,images=dict(backend='sha256:'+'a'*64,frontend='sha256:'+'b'*64),
                      fingerprint='origin',schemaSha256='schema',ledgerSha256='ledger',ledgerRecords=[])
        self.e.state['environments']['test']=dict(observed)
        self.e.runtime=SimpleNamespace(call=Mock(return_value=dict(status='aborted',preparation=self.binding,observation=observed)))
        job=dict(id='JOB-5555555555',payload=dict(jobId=self.owner['id']),preparationOriginalJobId=publish['id'],
                 testPreparationBinding=self.binding)
        self.e.abort_test_preparation(job)
        self.e.runtime.call.assert_called_once_with('test','abort-test-preparation',preparation=self.binding,
                                                  originalJobId=publish['id'],originalBuildJobId=self.owner['id'])
        for original in (publish,previous):
            self.assertEqual(original['resolution']['decision'],'preparation-aborted')
            self.assertEqual(original['status'],'interrupted')

    def test_bound_publish_reconciliation_is_admitted(self):
        publish=dict(id='JOB-3333333333',action='publish-test',status='interrupted',effectsStarted=True,
                     testPreparationBinding=self.binding,releaseTag=self.binding['releaseTag'])
        self.e.state['jobs'].append(publish)
        self.e.check_test_preparation_admission('reconcile-interruption',dict(jobId=publish['id']))
        with self.assertRaises(ValueError):
            self.e.check_test_preparation_admission('reconcile-interruption',dict(jobId=self.owner['id']))

    def test_completed_remote_deploy_reconciliation_consumes_preparation_before_technical(self):
        from test_technical_verification import TechnicalVerificationTest
        fixture=TechnicalVerificationTest(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        e=fixture.executor
        original=fixture.run_action('publish-test')
        self.assertEqual(original['status'],'succeeded')
        binding=dict(self.binding,releaseTag=fixture.tag)
        owner=dict(self.owner,releaseTag=fixture.tag,testPreparation=dict(binding=binding,status='prepared'))
        e.state['jobs'].append(owner); fixture.package['testPreparation']=binding
        original.update(status='interrupted',testPreparationBinding=binding,
                        remoteOperations=[dict(env='test',action='deploy',operationId='OP-'+'a'*20)])
        e.runtime.call.return_value=dict(jobId=original['id'],operationId='OP-'+'a'*20,status='succeeded',worker='stopped',
                                       result=copy.deepcopy(e.state['environments']['test']))
        def technical(env,package,manifest,job):
            self.assertEqual(owner['testPreparation']['status'],'deployed')
            self.assertNotIn('testPreparation',e.runtime_manifest(env,manifest))
            self.assertNotIn('testPreparationBinding',original)
            raise ValueError('Technical verification still unavailable')
        e.verify_technical=technical
        result=fixture.run_action('reconcile-interruption',jobId=original['id'],note='Reconcile original deployment')
        self.assertEqual(result['status'],'failed')
        self.assertIn('Technical verification',result['error'])
        self.assertEqual(owner['testPreparation']['status'],'deployed')
        self.assertEqual(original['status'],'interrupted')
        self.assertNotIn('resolution',original)

    def test_prepared_origin_requires_runtime_full_receipt_validation(self):
        self.e.runtime=Mock()
        self.e.runtime.prepared_origin.side_effect=ValueError('Preparation is not prepared')
        with self.assertRaisesRegex(ValueError,'not prepared'):
            self.e.prepared_test_origin(dict(testPreparation=self.binding))
        self.e.runtime.call.assert_not_called()

    def test_cancelled_prebinding_publish_allows_exact_same_package_retry(self):
        from backup_retry import validate_test_retry
        observed=dict(releaseTag='old',maintenance=False,readOnly=dict(read_only=False,super_read_only=False),
                      backendHealth=dict(status='UP'),frontendHttpStatus=200,images=dict(backend='sha256:'+'a'*64,frontend='sha256:'+'b'*64),
                      fingerprint='origin',schemaSha256='schema',ledgerSha256='ledger',ledgerRecords=[])
        result=dict(status='aborted',preparation=self.binding,observation=observed)
        self.owner['testPreparation'].update(status='aborted',abortResult=result)
        self.owner['resolution']=dict(decision='preparation-aborted',jobId='JOB-5555555555')
        publish=dict(id='JOB-3333333333',target='test',action='publish-test',status='interrupted',effectsStarted=True,
                     testPreparationBinding=self.binding,releaseTag=self.binding['releaseTag'],
                     resolution=dict(self.owner['resolution']),preparationAbortResult=copy.deepcopy(result))
        self.e.state['jobs'].insert(0,publish)
        package=self.e.state['packages'][0];package['stage']='built'
        validate_test_retry(self.e,package,publish['id'])
        publish['preparationAbortResult']['preparation']=dict(self.binding,gitCommit='b'*40)
        with self.assertRaises(ValueError): validate_test_retry(self.e,package,publish['id'])


if __name__=='__main__': unittest.main()
