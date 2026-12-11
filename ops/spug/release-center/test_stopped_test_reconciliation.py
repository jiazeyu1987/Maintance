import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
import intruoyi_runtime_agent as a
from intruoyi_runtime import RuntimeBlocked
from target_registration import stopped_test_incident, verified_current_test_success
from test_registration_history import RegistrationHistoryTest


class StoppedTestReconciliationTest(unittest.TestCase):
    def test_executor_resolves_only_after_remote_proof_and_preserves_failed_history(self):
        executor,old,new=RegistrationHistoryTest().fixture()
        old.update(currentStep='remote-deploy-starting-side-effects',error='Writer did not stop gracefully: backend',
                   remoteOperations=[dict(env='test',action=action,operationId='op') for action in
                                     ('observe','stage-directory','verify-stage','preflight','deploy')])
        old.pop('technicalVerification')
        observation=dict(releaseTag=new['releaseTag'],fingerprint='current',images={'backend':'b','frontend':'f'},
                         maintenance=False,readOnly=dict(read_only=False,super_read_only=False))
        from target_registration import verified_current_test_success
        successor=verified_current_test_success(executor.state,old,observation)
        proof=dict(verified=True,originalJobId=old['id'],successor=successor,fingerprint='current')
        executor.runtime=Mock();executor.runtime.observe.return_value=observation
        executor.runtime.call.return_value=proof
        executor.manifest=Mock(return_value=({},dict(images={'backend':{'id':'b'},'frontend':{'id':'f'}})))
        executor.step=Mock();executor.log=Mock()
        job=dict(id='resolve',actor='operator',payload=dict(jobId=old['id'],decision='abandon',note='verified successor'))
        with patch('intruoyi_executor.validate_origin',return_value=observation):
            executor.runtime.call.return_value=dict(proof,verified=False)
            with self.assertRaisesRegex(ValueError,'evidence differs'):executor.resolve_task(job)
            self.assertNotIn('resolution',old)
            executor.runtime.call.return_value=proof
            executor.resolve_task(job)
        self.assertEqual(old['status'],'failed')
        self.assertEqual(old['resolution']['decision'],'superseded-before-migration')
        self.assertEqual(old['resolution']['evidence'],proof)
        self.assertEqual(executor.runtime.call.call_args.args,('test','verify-superseded-test-stop'))

    def test_only_current_verified_later_success_can_supersede_stop_failure(self):
        executor, old, new = RegistrationHistoryTest().fixture()
        old.update(currentStep='remote-deploy-starting-side-effects',error='Writer did not stop gracefully: backend')
        old.pop('technicalVerification')
        self.assertTrue(stopped_test_incident(old))
        self.assertEqual(verified_current_test_success(executor.state,old,{'releaseTag':new['releaseTag']})['jobId'],new['id'])
        for field,value in [('target','prod'),('currentStep','migration'),('error','unknown'),('effectsStarted',False)]:
            other=copy.deepcopy(old);other[field]=value
            self.assertFalse(stopped_test_incident(other))
        for mutation in ('wrong_current','failed_login','wrong_digest','older'):
            state=copy.deepcopy(executor.state); latest=state['jobs'][0]
            observed={'releaseTag':new['releaseTag']}
            if mutation=='wrong_current':observed['releaseTag']='different'
            if mutation=='failed_login':latest['technicalVerification']['checks']['login']['status']='failed'
            if mutation=='wrong_digest':latest['technicalVerification']['packageSha256']='wrong'
            if mutation=='older':latest['createdAt']='2000'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):verified_current_test_success(state,old,observed)

    def test_remote_proof_is_read_only_and_rejects_partial_checkpoint_or_live_worker(self):
        with tempfile.TemporaryDirectory() as directory:
            tag='2026-11-28-00-48-31';root=Path(directory)/tag;root.mkdir()
            def write(name,value): (root/name).write_text(json.dumps(value))
            write('deployment-progress.private.json',dict(jobId='old',releaseTag=tag,phase='failed',observedAt='2026-11-27T17:32:07.086645+00:00'))
            write('stage-verified.json',{})
            originals={r:dict(Id=r+'-id',Image=r+'-image') for r in ('backend','frontend')}
            write('application-before-stop.private.json',originals)
            current={r+'-id':dict(**old,State={'StartedAt':'2026-11-27T17:38:35.571383615Z'}) for r,old in originals.items()}
            successor=dict(jobId='later',releaseTag='2026-12-10-18-15-17',packageSha256='digest')
            observation=dict(fingerprint='current',releaseTag=successor['releaseTag'],images={'backend':'b','frontend':'f'},
                             backendHealth={'status':'UP'},frontendHttpStatus=200,maintenance=False,
                             readOnly=dict(read_only=False,super_read_only=False))
            payload=dict(releaseTag=tag,originalJobId='old',originalOperationId='op',successor=successor,
                         expectedFingerprint='current',expectedImages=observation['images'])
            receipt=dict(action='deploy',status='failed',worker='stopped')
            before={p.name:p.read_bytes() for p in root.iterdir()}
            with patch('operation_journal.inspect',return_value=receipt),patch.object(a.remote,'inspect',side_effect=lambda i:current[i]), \
                 patch.object(a.remote,'sql',return_value='0') as sql, patch.object(a,'observe',return_value=observation), \
                 patch.object(a.remote,'run') as run,patch.object(a,'docker') as docker, \
                 patch.object(a,'directory',return_value=root):
                profile=dict(environment='test',stagingRoot=directory)
                self.assertTrue(a.verify_superseded_test_stop(profile,payload)['verified'])
                self.assertEqual(before,{p.name:p.read_bytes() for p in root.iterdir()})
                self.assertTrue(all(call.args[1].startswith('SELECT COUNT(*)') for call in sql.call_args_list))
                run.assert_not_called();docker.assert_not_called()
                for name in ('recovery-record.private.json','external-recovery.private.json','backend-before-initial.private.json','recovery-volume-0.tar'):
                    (root/name).write_text('{}')
                    with self.subTest(name=name),self.assertRaisesRegex(RuntimeBlocked,'Checkpoint'):a.verify_superseded_test_stop(profile,payload)
                    (root/name).unlink()
                receipt['worker']='running'
                with self.assertRaisesRegex(RuntimeBlocked,'worker'):a.verify_superseded_test_stop(profile,payload)


if __name__ == '__main__':unittest.main()
