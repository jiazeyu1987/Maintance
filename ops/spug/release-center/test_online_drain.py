import unittest
import online
from intruoyi_runtime import RuntimeBlocked


class DrainTests(unittest.TestCase):
    def test_request_binding(self):
        tag = '2026-12-24-19-40-08'
        p = dict(applicationId='intruoyi', target='test', releaseTag=tag, requestId='a'*32,
                 confirmation='DRAIN '+tag, online=True)
        online.validate_drain(p, tag)
        for invalid in [dict(target='backup'), dict(confirmation='CHECK'), dict(online=1),
                        dict(seconds=80), dict(requestId=''), dict(releaseTag='production')]:
            with self.assertRaises(RuntimeBlocked):
                online.validate_drain(dict(p, **invalid), tag)
        with self.assertRaises(RuntimeBlocked):
            online.validate_drain(p, '2026-12-24-19-42-00')

    def test_window_requires_specific_confirmation_and_previous_success(self):
        tag = '2026-12-24-19-40-08'
        p = dict(applicationId='intruoyi', target='test', releaseTag=tag, requestId='b'*32,
                 confirmation='WINDOW '+tag, online=True)
        job = dict(releaseTag=tag, action='online-drain', status='succeeded',
                   result=dict(drained=True, reopened=True, recoveryPointIssued=False))
        online.validate_drain(p, tag, 'online-window', [job])
        for change, jobs in [({}, []), ({}, [dict(job,status='failed'),job]),
                             ({}, [dict(job,result={})]), ({}, [dict(job,releaseTag='old')]),
                             (dict(confirmation='DRAIN '+tag),[job]), (dict(target='backup'),[job])]:
            with self.assertRaises(RuntimeBlocked):
                online.validate_drain(dict(p,**change),tag,'online-window',jobs)
        with self.assertRaises(RuntimeBlocked):
            online.validate_drain(p,tag)

    def test_observed_owner(self):
        want = dict(job='JOB-ab1234abcd', instanceId='a', releaseTag='b', issuedAt='c', expiresAt='d')
        state = dict(instanceId='a', releaseTag='b', activationState='enabled', maintenance=False,
                     checkpoint=dict(state='drained', job=want['job'], issuedAt='c', expiresAt='d'))
        self.assertEqual(online.drain_state(state, want), 'drained')
        for v in [dict(instanceId='x'), dict(maintenance=True),dict(checkpoint={}),
                  dict(checkpoint=dict(state['checkpoint'],job='other')),
                  dict(checkpoint=dict(state['checkpoint'],expiresAt='wrong'))]:
            with self.assertRaises(RuntimeBlocked):
                online.drain_state(dict(state, **v), want)
