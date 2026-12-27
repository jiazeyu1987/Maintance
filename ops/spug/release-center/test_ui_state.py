import copy
import unittest
import json

from ui_state import project
from application_registry import ApplicationRegistry, RegistryError
from test_release_identity import real_executor


class UiStateTests(unittest.TestCase):
    def test_preparation_origin_does_not_grow_list_by_snapshot_size(self):
        origin = dict(releaseTag='before', schema={'tables': ['evidence'] * 10000})
        result = dict(origin=origin, status='prepared', recordSha256='abc')
        preparation = dict(result=result, status='deployed', binding={'buildJobId': 'JOB-a'},
                           deploymentJobId='JOB-b', error='visible')
        state = dict(jobs=[dict(id='JOB-a', action='build-release', testPreparation=preparation)])
        before = copy.deepcopy(state)
        job = project(state)['jobs'][0]
        self.assertEqual(job['testPreparation'], dict(preparation, result=dict(
            result, origin={'releaseTag': 'before'}, originDetailsAvailable=True)))
        self.assertEqual(job['detailPath'], 'jobs/JOB-a')
        self.assertEqual(state, before)
        self.assertLess(len(json.dumps(job)), 1024)


    def test_projection_preserves_decisions_and_history_without_internal_snapshots(self):
        evidence = {'schema': ['column'] * 10000}
        job = dict(id='JOB-a', status='failed', action='check-prerequisites',
                   originState=dict(releaseTag='old', evidence=evidence),
                   interruptionInspection=dict(disposition='close-pre-effect', detail='failed', observedAt='now', observation=evidence),
                   migrationPlan=dict(targetEnvironment='test', publishScope='all', ledger=evidence,
                                      items=[dict(migrationId='m1', action='BLOCKED_CHECKSUM_MISMATCH', reason='changed', allowedPublishScopes=['all'], sql=evidence)]),
                   result=dict(status='failed', operation='publish-test', evidence=evidence,
                               checks=[dict(label='schema', status='failed', detail='mismatch', evidence=evidence)]),
                   logs=[dict(time='now', message='real failure')])
        state = dict(jobs=[job], packages=[], environments={})
        original = copy.deepcopy(state)
        view = project(state)
        self.assertEqual(state, original)
        self.assertEqual(view['jobs'][0]['originState'], {'releaseTag': 'old'})
        self.assertEqual(view['jobs'][0]['result']['checks'], [dict(label='schema', status='failed', detail='mismatch')])
        self.assertEqual(view['jobs'][0]['migrationPlan']['itemCount'], 1)
        self.assertTrue(view['jobs'][0]['migrationPlan']['detailsAvailable'])
        self.assertEqual(state['jobs'][0]['migrationPlan']['items'][0]['action'], 'BLOCKED_CHECKSUM_MISMATCH')
        self.assertNotIn('observation', view['jobs'][0]['interruptionInspection'])
        self.assertEqual(view['jobs'][0]['logs'], job['logs'])
        self.assertEqual(view['jobs'][0]['detailPath'], 'jobs/JOB-a')

    def test_interruption_details_are_explicitly_available_not_erased(self):
        job = dict(id='JOB-b', action='inspect-interruption', result=dict(detail='unknown', observation={'large': True}))
        view = project(dict(jobs=[job]))
        self.assertEqual(view['jobs'][0]['result'], {'detail': 'unknown'})
        self.assertTrue(view['jobs'][0]['resultDetailsAvailable'])
        self.assertEqual(job['result']['observation'], {'large': True})

    def test_other_result_contracts_and_order_are_unchanged(self):
        jobs = [dict(id='JOB-c', action='scan-artifacts', result=dict(groups=[1, 2])), dict(id='JOB-d', action='recover-release', result=dict(receipt={'verified': True}))]
        view = project(dict(jobs=jobs))
        self.assertEqual([j['id'] for j in view['jobs']], ['JOB-c', 'JOB-d'])
        self.assertEqual([j['result'] for j in view['jobs']], [j['result'] for j in jobs])

    def test_real_http_summary_full_detail_auth_and_original_state(self):
        with real_executor() as (executor, app, paths):
            record = dict(id='JOB-detail', action='inspect-interruption', status='failed',
                          result=dict(detail='real failure', observation={'evidence': ['column'] * 10000}))
            executor.state['jobs'].append(record)
            executor.save()
            registry = ApplicationRegistry(dict(defaultApplication=app['id'], applications=[app]))
            status, raw = registry.request(app, '/ui-state', 'GET', None, 'test')
            self.assertEqual(status, 200)
            self.assertEqual(paths, ['/identity', '/ui-state'])
            self.assertLess(len(raw), 4000)
            self.assertEqual(json.loads(raw)['jobs'][0]['result']['detail'], 'real failure')
            for route in ('ui-state', 'jobs/JOB-detail'):
                self.assertEqual(registry.resolve('/applications/' + app['id'] + '/' + route, 'GET')[1], '/' + route)
                with self.assertRaises(RegistryError):
                    registry.resolve('/applications/' + app['id'] + '/' + route, 'POST', {})
            status, raw = registry.request(app, '/jobs/JOB-detail', 'GET', None, 'test')
            self.assertEqual(json.loads(raw), record)
            status, raw = registry.request(app, '/state', 'GET', None, 'test')
            self.assertEqual(json.loads(raw)['jobs'][0], record)
            self.assertEqual(executor.state['jobs'][0], record)
            with self.assertRaises(RegistryError):
                registry.request(dict(app, bridgeKey='wrong'), '/jobs/JOB-detail', 'GET', None, 'test')

if __name__ == '__main__':
    unittest.main()
