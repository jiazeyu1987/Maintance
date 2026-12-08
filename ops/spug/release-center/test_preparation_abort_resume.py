"""Fault injection at durable abort boundaries, using real temporary records."""
import copy
import unittest
import test_test_preparation_agent as fixtures
import test_preparation_agent as subject
from intruoyi_runtime import RuntimeBlocked


class AbortResume(fixtures.PreparationLifecycle):
    def test_start_response_loss_resumes_exact_container_without_second_start(self):
        self.prepared()
        old = self.api['docker']
        def disconnected(method, path):
            old(method, path)
            self.containers[path.split('/')[2]]['State']['StartedAt'] = 'abort-start'
            raise OSError('start response lost')
        self.api['docker'] = disconnected
        with self.assertRaises(OSError): subject.abort(self.profile,self.payload,self.api)
        self.api['docker'] = old
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'], 'aborted')
        self.assertEqual(self.events.count('/containers/redis/start'), 1)

    def test_fence_response_loss_observes_owned_release_and_continues(self):
        self.prepared()
        old = self.api['remote'].sql
        def disconnected(profile, query):
            result = old(profile, query)
            if query.startswith('SET GLOBAL super_read_only=OFF'): raise OSError('fence response lost')
            return result
        self.api['remote'].sql = disconnected
        with self.assertRaises(OSError): subject.abort(self.profile,self.payload,self.api)
        self.api['remote'].sql = old
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'],'aborted')

    def test_health_failure_then_retry_preserves_completed_start_receipts(self):
        self.prepared()
        health=self.api['health']
        self.api['health']=lambda *a: (_ for _ in ()).throw(OSError('health pending'))
        with self.assertRaises(OSError): subject.abort(self.profile,self.payload,self.api)
        self.api['health']=health
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'],'aborted')
        self.assertEqual(self.events.count('/containers/back/start'),1)

    def test_changed_container_after_completed_start_remains_blocked(self):
        self.prepared()
        self.api['health']=lambda *a: (_ for _ in ()).throw(OSError('health pending'))
        with self.assertRaises(OSError): subject.abort(self.profile,self.payload,self.api)
        self.containers['back']['State']['StartedAt']='unowned-restart'
        with self.assertRaisesRegex(RuntimeBlocked,'restart changed'):
            subject.abort(self.profile,self.payload,self.api)

    def test_prepare_fence_receipt_loss_can_observe_and_abort(self):
        self.prepared()
        value,_=subject.load(self.profile,self.binding)
        value.update(status='recovery-required',fenceEstablished=False)
        subject.save(self.profile,value)
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'],'aborted')

    def test_stopped_frontend_has_no_http_release_tag_until_abort_restores_it(self):
        self.prepared()
        self.api['observe']=lambda p:dict(copy.deepcopy(self.origin),
            releaseTag=self.origin['releaseTag'] if self.containers['front']['State']['Running'] else None)
        self.assertEqual(subject.abort(self.profile,self.payload,self.api)['status'],'aborted')

    def test_write_fence_drift_during_health_does_not_release_reservation(self):
        self.prepared()
        def drift(*a): self.flags='1\t1'
        self.api['health']=drift
        with self.assertRaisesRegex(RuntimeBlocked,'write fence'):
            subject.abort(self.profile,self.payload,self.api)
        self.assertEqual(subject.load(self.profile,self.binding)[0]['status'],'recovery-required')

    def test_failed_publish_before_claim_can_cancel_exact_build_preparation(self):
        self.prepared()
        payload=dict(self.payload,workflowJobId='JOB-cccccccccc',originalJobId='JOB-bbbbbbbbbb',
                     originalBuildJobId=self.binding['buildJobId'])
        self.assertEqual(subject.abort(self.profile,payload,self.api)['status'],'aborted')


if __name__=='__main__': unittest.main()
