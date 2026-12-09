"""Exercise the real workflow with explicit unit boundaries, not live acceptance."""
import copy
import unittest
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import intruoyi_runtime_agent as agent
import test_registered_operational_events as event_cases
from test_registered_operational_events import digest
import test_technical_verification as fixtures
import test_direct_release as direct


class OperationalEventWorkflowTest(unittest.TestCase):
    run_action=fixtures.TechnicalVerificationTest.run_action
    configure=direct.DirectReleaseTest.configure

    def setUp(self):
        self.event_case=event_cases.RegisteredOperationalEventsTest();self.event_case.setUp()
        self.application_sha=digest(self.event_case.application)
        fixtures.TechnicalVerificationTest.setUp(self)
        self.event_case.contract['releaseTag']=self.tag
        self.configure()
        self.assertEqual(self.run_action('publish-test')['status'],'succeeded')
        self.assertEqual(self.run_action('mark-tested')['status'],'succeeded')
        self.registered=self.event_case.inspect()
        self.executor.c['targets']={'prod':self.event_case.profile}
        self.executor.runtime.profile.side_effect=lambda env:dict(
            entryUrl='http://target',acceptanceUrl='http://acceptance',
            **(self.event_case.profile if env=='prod' else {'environment':env}))
        self.executor.state['environments']['prod'].update(schemaSha256=self.registered['fullSchemaSha256'],
            operationalEventProof=copy.deepcopy(self.registered))
        def deployed(env,manifest,callback,job_id):
            callback('runtime-deployment-effects',effects=True)
            return dict(self.observation(True),schemaSha256=self.registered['fullSchemaSha256'],
                        operationalEventProof=copy.deepcopy(self.registered))
        self.executor.runtime.deploy.side_effect=deployed

    def observation(self,maintenance=False):
        value=fixtures.TechnicalVerificationTest.observation(self,maintenance)
        value['schemaSha256']=self.application_sha
        return value

    def test_promote_and_accept_preserve_full_target_and_original_test_proof(self):
        original=copy.deepcopy(self.package['outcomes']['test']['technical'])
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'succeeded',job.get('error'))
        self.assertEqual(self.executor.runtime.deploy.call_args.args[1]['expectedSchemaSha256'],self.registered['fullSchemaSha256'])
        accepted=self.run_action('accept-prod',note='Exact event reviewed')
        self.assertEqual(accepted['status'],'succeeded',accepted.get('error'))
        self.assertEqual(self.package['outcomes']['test']['technical'],original)
        self.assertEqual(self.executor.state['environments']['prod']['schemaSha256'],self.registered['fullSchemaSha256'])

    def test_registered_event_does_not_hide_changed_application_schema(self):
        self.executor.state['environments']['prod']['operationalEventProof']['applicationSchemaSha256']='different'
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'failed')
        self.assertNotIn('effectsStarted',job)
        self.assertEqual(self.executor.runtime.deploy.call_count,1)  # Only test deployment.

    def test_proof_removal_before_acceptance_blocks_opening(self):
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'succeeded',job.get('error'))
        del self.executor.state['environments']['prod']['operationalEventProof']
        accepted=self.run_action('accept-prod',note='Still requires current proof')
        self.assertEqual(accepted['status'],'failed')
        self.executor.maintenance.assert_not_called()

    def test_opening_requires_persisted_same_event_and_full_schema(self):
        case=self.event_case
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            manifest={'releaseTag':self.tag}
            (root/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
            receipt=dict(releaseTag=self.tag,packageIdentity=agent.package_identity(manifest),
                         observation=self.registered)
            (root/'registered-events-basis.private.json').write_text(json.dumps(receipt),encoding='utf-8')
            with patch.object(agent.remote,'observe',return_value=case.raw), \
                 patch.object(agent.remote,'operational_event_metadata',return_value=[case.event]):
                agent.verify_registered_event_opening(case.profile,root)
                changed=copy.deepcopy(case.raw);changed['schema']['columns']='changed'
                changed['schemaSha256']=digest(changed['schema'])
                with patch.object(agent.remote,'observe',return_value=changed):
                    with self.assertRaisesRegex(agent.RuntimeBlocked,'full schema changed'):
                        agent.verify_registered_event_opening(case.profile,root)
                (root/'registered-events-basis.private.json').unlink()
                with self.assertRaises((ValueError,FileNotFoundError)):
                    agent.verify_registered_event_opening(case.profile,root)

    def test_expired_window_rejects_before_production_effects(self):
        self.event_case.contract['releaseNotAfter']='2020-01-01T00:00:00+00:00'
        self.registered=self.event_case.inspect()
        self.executor.state['environments']['prod']['operationalEventProof']=copy.deepcopy(self.registered)
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'failed')
        self.assertIn('release window',job['error'])
        self.assertNotIn('effectsStarted',job)

    def test_removed_registration_does_not_accept_target_schema(self):
        self.assertEqual(self.run_action('promote-prod')['status'],'succeeded')
        del self.event_case.profile['registeredOperationalEvents']
        accepted=self.run_action('accept-prod',note='Registration must persist')
        self.assertEqual(accepted['status'],'failed')
        self.assertIn('registration',accepted['error'])
        self.executor.maintenance.assert_not_called()


class CompletedEventWorkflowTest(unittest.TestCase):
    run_action=fixtures.TechnicalVerificationTest.run_action
    configure=direct.DirectReleaseTest.configure

    def setUp(self):
        self.case=event_cases.CompletedOperationalEventsTest();self.case.setUp()
        self.application_sha=digest(self.case.source)
        fixtures.TechnicalVerificationTest.setUp(self)
        self.case.contract['releaseTag']=self.tag
        self.configure()
        self.assertEqual(self.run_action('publish-test')['status'],'succeeded')
        self.assertEqual(self.run_action('mark-tested')['status'],'succeeded')
        self.executor.runtime.profile.side_effect=lambda env:dict(entryUrl='http://target',acceptanceUrl='http://acceptance',
            **(self.case.profile if env=='prod' else {'environment':env}))
        self.executor.state['environments']['prod'].update(schemaSha256=self.case.before['schemaSha256'],
            operationalEventProof=self.case.proof())
        self.plan.return_value=copy.deepcopy(self.case.plan)
        def deployed(env,manifest,callback,job_id):
            before=self.executor.runtime.observe(env)
            profile=dict(self.case.profile,operationalEventOperationSeconds=3600)
            agent.validate_direct_target_origin(profile,manifest,before,self.case.plan['items'])
            callback('runtime-deployment-effects',effects=True)
            self.plan.return_value=dict(status='passed',items=[])
            return dict(self.observation(True),schemaSha256=self.case.after['schemaSha256'],
                        operationalEventProof=self.case.proof(self.case.after))
        self.executor.runtime.deploy.side_effect=deployed

    def observation(self,maintenance=False):
        value=fixtures.TechnicalVerificationTest.observation(self,maintenance)
        value['schemaSha256']=self.application_sha
        return value

    def test_migrating_production_reaches_technical_acceptance_without_losing_events(self):
        original=copy.deepcopy(self.package['outcomes']['test']['technical'])
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'succeeded',job.get('error'))
        self.assertEqual(self.executor.runtime.deploy.call_args.args[1]['expectedSchemaSha256'],self.case.after['schemaSha256'])
        accepted=self.run_action('accept-prod',note='Completed retained event and upgrade reviewed')
        self.assertEqual(accepted['status'],'succeeded',accepted.get('error'))
        self.assertEqual(self.package['outcomes']['test']['technical'],original)

    def test_unexpected_upgraded_schema_keeps_production_closed(self):
        deployed=self.executor.runtime.deploy.side_effect
        self.executor.runtime.deploy.side_effect=lambda *args:dict(deployed(*args),schemaSha256='unrelated-schema')
        job=self.run_action('promote-prod')
        self.assertEqual(job['status'],'failed')
        self.executor.maintenance.assert_not_called()

    def test_changed_origin_still_blocked_before_remote_effects(self):
        from intruoyi_runtime import sha
        from registered_operational_events import bind_event_basis
        observation=self.executor.runtime.observe('prod')
        plan=self.case.plan['items']
        basis=dict(targetEnvironment='prod',sourceVerifiedSchemaSha256=self.application_sha,
            migrationPlanSha256=sha(plan),targetOrigin={k:observation[k] for k in ('releaseTag','images','fingerprint','schemaSha256','ledgerSha256')},
            operationalEvents=bind_event_basis(self.case.proof(),self.application_sha,self.case.plan,self.case.profile,self.tag))
        manifest=dict(releaseTag=self.tag,expectedSchemaSha256=self.case.after['schemaSha256'],
            workflowPolicy=dict(version='direct-three-server-v1',targetEnvironment='prod',recoveryMode='external',
                externalRecoveryConfirmed=True,note='Reviewed recovery responsibility',validationBasis=basis))
        observation['schemaSha256']='unknown-change'
        with self.assertRaisesRegex(agent.RuntimeBlocked,'origin changed'):
            agent.validate_direct_target_origin(dict(self.case.profile,operationalEventOperationSeconds=3600),manifest,observation,plan)


if __name__=='__main__':unittest.main()
