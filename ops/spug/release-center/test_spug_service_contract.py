"""Contracts used by the primary app's restricted server-to-server adapter."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from intruoyi_release_contract import (allocate_release_tag, synchronize_approved_source,
                                       synchronize_before_preparation)
from intruoyi_external_release import validate_expected_test_publish
from request_lookup import lookup_request
from spug_service_auth import authorize_service_request, service_response


class ReservedReleaseTagTests(unittest.TestCase):
    def executor(self, root):
        return SimpleNamespace(
            c={'buildWorktreeRoot': str(Path(root) / 'worktrees')},
            root=Path(root), lock=threading.RLock(),
            state={'jobs': [], 'packages': []}, save=lambda: None)

    def test_allocates_and_persists_unused_legacy_format_tag(self):
        with tempfile.TemporaryDirectory() as folder:
            executor = self.executor(folder)
            job = {'id': 'JOB-0123456789', 'payload': {}}
            executor.state['jobs'].append(job)
            with patch('intruoyi_release_contract.stamp', return_value='2026-12-16-10-11-12'):
                result = allocate_release_tag(executor, job)
            self.assertEqual(result, '2026-12-16-10-11-12')
            self.assertEqual(job['releaseTag'], result)
            self.assertTrue((Path(folder) / 'packages' / result).is_dir())
            self.assertEqual(sum(j.get('releaseTag') == result for j in executor.state['jobs']), 1)

    def test_reserved_tag_can_be_reused_by_the_same_build_before_preparation_and_build(self):
        with tempfile.TemporaryDirectory() as folder:
            executor = self.executor(folder)
            job = {'id':'JOB-0123456789', 'payload':{}}
            executor.state['jobs'].append(job)
            with patch('intruoyi_release_contract.stamp', return_value='2026-12-16-10-11-12'):
                first = allocate_release_tag(executor, job)
                second = allocate_release_tag(executor, job)
            self.assertEqual(second, first)
            self.assertTrue((Path(folder) / 'packages' / first).is_dir())

    def test_same_second_collision_advances_second_without_changing_tag_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            executor = self.executor(folder)
            first = '2026-12-16-10-11-12'
            executor.state['packages'].append({'releaseTag': first})
            (Path(folder) / 'packages' / first).mkdir(parents=True)
            job = {'id': 'JOB-0123456789', 'payload': {}}
            executor.state['jobs'].append(job)
            with patch('intruoyi_release_contract.stamp', return_value=first):
                result = allocate_release_tag(executor, job)
            self.assertEqual(result, '2026-12-16-10-11-13')

    def test_duplicate_created_during_persist_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            executor = self.executor(folder)
            def concurrent_duplicate():
                executor.state['jobs'].append({'id': 'JOB-other', 'releaseTag': '2026-12-16-10-11-12'})
            executor.save = concurrent_duplicate
            job = {'id': 'JOB-0123456789', 'payload': {}}
            executor.state['jobs'].append(job)
            with patch('intruoyi_release_contract.stamp', return_value='2026-12-16-10-11-12'):
                with self.assertRaisesRegex(ValueError, '[Rr]elease tag uniqueness'):
                    allocate_release_tag(executor, job)


class ApprovedSourceSyncTests(unittest.TestCase):
    def test_fetches_only_exact_approved_commit_without_changing_head(self):
        commit = 'a' * 40
        calls = []
        def run(args):
            calls.append(args)
            if args[3:5] == ['remote', 'get-url']:
                return b'https://example.invalid/intruoyi.git'
            if args[3:5] == ['rev-parse', 'HEAD']:
                return b'b'*40
            if args[3:5] == ['rev-parse', '--symbolic-full-name']:
                return b'refs/heads/local-work'
            if args[3:5] == ['rev-parse', commit+'^{commit}']:
                return commit.encode()
            return b''
        executor = SimpleNamespace(c={'repo':'/repo', 'sourceRemote':'approved-origin'}, run=run)
        result = synchronize_approved_source(executor, commit)
        self.assertEqual(result, dict(remote='approved-origin', commit=commit, headPreserved=True))
        self.assertEqual(calls[3], ['git','-C','/repo','fetch','--no-tags','approved-origin',commit])
        self.assertFalse(any('main' in arg for call in calls for arg in call))

    def test_missing_remote_or_fetch_failure_stops_without_local_fallback(self):
        commit = 'a' * 40
        executor = SimpleNamespace(c={'repo':'/repo'}, run=lambda args: self.fail('unexpected git call'))
        with self.assertRaisesRegex(ValueError, 'Approved source remote'):
            synchronize_approved_source(executor, commit)
        executor.c['sourceRemote'] = 'approved-origin'
        calls = []
        def failed(args):
            calls.append(args)
            if args[3:5] == ['remote', 'get-url']:
                return b'https://example.invalid/intruoyi.git'
            if args[3:5] == ['rev-parse', 'HEAD']:
                return b'b'*40
            if args[3:5] == ['rev-parse', '--symbolic-full-name']:
                return b'refs/heads/local-work'
            if args[3:5] == ['fetch', '--no-tags']:
                raise RuntimeError('fetch failure')
            return b''
        executor.run = failed
        with self.assertRaisesRegex(ValueError, 'APPROVED_SOURCE_FETCH_FAILED'):
            synchronize_approved_source(executor, commit)
        self.assertEqual(len(calls), 4)

    def test_source_sync_finishes_before_preparation_and_failure_never_starts_it(self):
        commit = 'a' * 40
        events = []
        class Lock:
            def __enter__(self): return self
            def __exit__(self, *_): return False
        with tempfile.TemporaryDirectory() as folder:
            job = {'id':'JOB-0123456789', 'payload':{'commit':commit, 'synchronizeApprovedSource':True}}
            executor = SimpleNamespace(c={'repo':'/repo', 'sourceRemote':'approved-origin',
                                           'buildWorktreeRoot':str(Path(folder)/'worktrees')},
                                       root=Path(folder), lock=Lock(), state={'jobs':[job], 'packages':[]},
                                       save=lambda: events.append('save'))
            def run(args):
                if args[3:5] == ['remote', 'get-url']:
                    return b'https://example.invalid/intruoyi.git'
                if args[3:5] == ['rev-parse', 'HEAD']:
                    return b'b'*40
                if args[3:5] == ['rev-parse', '--symbolic-full-name']:
                    return b'refs/heads/current'
                if args[3:5] == ['rev-parse', commit+'^{commit}']:
                    events.append('verify-commit')
                    return commit.encode()
                if args[3:5] == ['fetch', '--no-tags']:
                    events.append('fetch')
                return b''
            executor.run = run
            def preparation(owner, current):
                events.append('preparation-start')
                events.append('build')
            synchronize_before_preparation(executor, job, preparation)
            self.assertLess(events.index('fetch'), events.index('verify-commit'))
            self.assertLess(events.index('verify-commit'), events.index('preparation-start'))
            executor.run = lambda args: (_ for _ in ()).throw(RuntimeError('fetch failed')) if args[3:5] == ['fetch', '--no-tags'] else (
                b'https://example.invalid/intruoyi.git' if args[3:5] == ['remote', 'get-url'] else
                b'b'*40 if args[3:5] == ['rev-parse', 'HEAD'] else
                b'refs/heads/current' if args[3:5] == ['rev-parse', '--symbolic-full-name'] else b'')
            events.clear()
            with self.assertRaisesRegex(ValueError, 'APPROVED_SOURCE_FETCH_FAILED'):
                synchronize_before_preparation(executor, job, preparation)
            self.assertNotIn('preparation-start', events)


class ExternalPublishBindingTests(unittest.TestCase):
    def test_failed_build_before_preparation_has_positive_no_effects_evidence(self):
        from executor import Executor
        runtime = Executor.__new__(Executor)
        runtime.c = {'runtimeKind': 'remote-intruoyi'}
        runtime.password = 'unit-only'
        runtime.lock = threading.RLock()
        runtime.save = lambda: None
        for has_effects in (True, False):
            job = dict(id='JOB-1111111111', requestId='request-1234', action='build-release',
                       payload={'synchronizeApprovedSource': True, 'prepareTest': True},
                       releaseExecutionContract='SpugRuntimeControl/v1', logs=[], effectsStarted=has_effects)
            def reject(current):
                raise ValueError('source configuration unavailable')
            runtime.build = reject
            runtime.execute(job)
            self.assertEqual(job['status'], 'failed')
            if has_effects:
                self.assertNotIn('testPreparation', job)
            else:
                self.assertEqual(job['testPreparation']['status'], 'not-started')
                self.assertTrue(job['testPreparation']['noTargetEffects'])

    def fixture(self):
        tag = '2026-12-16-10-11-12'
        commit = 'a' * 40
        package_sha = 'b' * 64
        manifest_sha = 'c' * 64
        build_id = 'JOB-0123456789'
        binding = dict(version='TestBuildPreparation/v1', buildJobId=build_id,
                       releaseTag=tag, gitCommit=commit)
        owner = dict(id=build_id, action='build-release', status='succeeded', releaseTag=tag,
                     releaseExecutionContract='SpugRuntimeControl/v1',
                     sourceSync=dict(status='passed', commit=commit, headPreserved=True),
                     payload={'commit': commit},
                     sealedPackage=dict(releaseTag=tag, gitCommit=commit, stage='built',
                                        packageSha256=package_sha, manifestSha256=manifest_sha),
                     testPreparation={'status':'prepared', 'binding':binding})
        package = dict(releaseTag=tag, gitCommit=commit, stage='built', baseline=False,
                       packageSha256=package_sha, manifestSha256=manifest_sha,
                       testPreparation=binding)
        payload = dict(releaseTag=tag, expectedBuildJobId=build_id,
                       expectedExternalPackageSha256=package_sha,
                       expectedExternalManifestSha256=manifest_sha)
        return {'jobs':[owner], 'packages':[package]}, payload, binding

    def test_publish_requires_one_succeeded_prepared_owner_and_two_exact_sha_values(self):
        state, payload, binding = self.fixture()
        self.assertEqual(validate_expected_test_publish(state, payload),
                         dict(binding, packageSha256='b'*64, manifestSha256='c'*64))
        for key, value in [('expectedBuildJobId','JOB-9999999999'),
                           ('expectedExternalPackageSha256','d'*64),
                           ('expectedExternalManifestSha256','e'*64)]:
            changed = dict(payload, **{key:value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_expected_test_publish(state, changed)

    def test_publish_rejects_missing_duplicate_or_unprepared_owner(self):
        state, payload, _ = self.fixture()
        for change in ('missing-field', 'duplicate-owner', 'unprepared', 'package-binding'):
            current = json.loads(json.dumps(state))
            request = dict(payload)
            if change == 'missing-field':
                request.pop('expectedBuildJobId')
            elif change == 'duplicate-owner':
                current['jobs'].append(dict(current['jobs'][0]))
            elif change == 'unprepared':
                current['jobs'][0]['testPreparation']['status'] = 'recovery-required'
            else:
                current['packages'][0]['testPreparation']['buildJobId'] = 'JOB-9999999999'
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_expected_test_publish(current, request)

    def test_publish_worker_requires_the_binding_persisted_before_start(self):
        from intruoyi_external_release import validate_persisted_publish_binding
        state, payload, binding = self.fixture()
        job = {'action':'publish-test', 'payload':payload}
        with self.assertRaisesRegex(ValueError, '[Pp]ersisted'):
            validate_persisted_publish_binding(state, job)
        job['externalPackageBinding'] = dict(buildJobId=binding['buildJobId'],
            packageSha256='b'*64, manifestSha256='c'*64, releaseTag=binding['releaseTag'])
        expected = validate_persisted_publish_binding(state, job)
        self.assertEqual(expected['buildJobId'], binding['buildJobId'])

    def test_external_controlled_preparation_rejects_native_unbound_and_mismatched_publish(self):
        from intruoyi_external_release import validate_publish_request
        state, payload, binding = self.fixture()
        owner = state['jobs'][0]
        owner['releaseExecutionContract'] = 'SpugRuntimeControl/v1'
        package = state['packages'][0]
        with self.assertRaises(ValueError):
            validate_publish_request(state, dict(releaseTag=payload['releaseTag']), package)
        valid = validate_publish_request(state, payload, package)
        self.assertEqual(valid['buildJobId'], binding['buildJobId'])
        for change in ('different-owner', 'different-sha', 'partial'):
            request = dict(payload)
            if change == 'different-owner':
                request['expectedBuildJobId'] = 'JOB-9999999999'
            elif change == 'different-sha':
                request['expectedExternalPackageSha256'] = 'f'*64
            else:
                request.pop('expectedExternalManifestSha256')
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_publish_request(state, request, package)

    def test_manual_preparation_owner_keeps_existing_manual_publish_path(self):
        from intruoyi_external_release import validate_publish_request
        state, payload, _ = self.fixture()
        state['jobs'][0].pop('releaseExecutionContract')
        self.assertIsNone(validate_publish_request(state, dict(releaseTag=payload['releaseTag']),
                                                   state['packages'][0]))
        with self.assertRaises(ValueError):
            validate_publish_request(state, payload, state['packages'][0])

    def test_external_owner_must_retain_sync_and_seal_proofs(self):
        for field, key, value in [('sourceSync', 'headPreserved', False),
                                  ('sourceSync', 'status', 'failed'),
                                  ('sourceSync', 'commit', 'e'*40),
                                  ('sealedPackage', 'gitCommit', 'e'*40),
                                  ('sealedPackage', 'releaseTag', 'other')]:
            state, payload, _ = self.fixture()
            state['jobs'][0][field][key] = value
            with self.subTest(field=field, key=key), self.assertRaises(ValueError):
                validate_expected_test_publish(state, payload)


class RequestLookupTests(unittest.TestCase):
    def test_lookup_returns_only_zero_or_one_exact_request(self):
        self.assertEqual(lookup_request([], 'request-1234'), {'found':False, 'requestId':'request-1234'})
        job = {'id':'JOB-0123456789', 'requestId':'request-1234', 'payload':{'secret':'hidden'}}
        self.assertEqual(lookup_request([job], 'request-1234'),
                         {'found':True, 'requestId':'request-1234', 'job':job})

    def test_lookup_rejects_invalid_or_duplicate_request_identity(self):
        job = {'id':'JOB-0123456789', 'requestId':'request-1234'}
        with self.assertRaises(ValueError):
            lookup_request([job], 'bad')
        with self.assertRaisesRegex(ValueError, '[Mm]ultiple'):
            lookup_request([job, dict(job, id='JOB-9876543210')], 'request-1234')


class ServiceAuthTests(unittest.TestCase):
    def test_recheck_requires_two_matching_original_records_and_real_login(self):
        from spug_service_auth import forward_service_request
        tag = '2026-12-17-17-40-46'
        old, new = 'JOB-1111111111', 'JOB-2222222222'
        binding = dict(releaseTag=tag, packageSha256='a'*64, manifestSha256='b'*64, buildJobId='JOB-3333333333')
        def proof(owner, status):
            return dict(jobId=owner, releaseTag=tag, env='test', packageSha256='a'*64, status=status,
                        checks=dict(version=dict(status='passed'), upgrade=dict(status='passed'), login=dict(status=status)))
        original = dict(id=old, requestId='publish-12345', action='publish-test', target='test', status='failed',
                        releaseTag=tag, currentStep='technical-login', effectsStarted=True,
                        finishedAt='2026-12-17-18-57-44', superseded=True, reconciledBy=new,
                        technicalVerification=proof(old, 'failed'), externalPackageBinding=binding)
        check = proof(new, 'passed')
        check['reconcilesJobIds'] = [old]
        check['checks']['login']['evidence'] = dict(status='passed', authenticated=True, private='hidden',
            authenticationResponseObserved=True, authenticatedShellVisible=True,
            binding=dict(jobId=new, env='test', releaseTag=tag, packageSha256='a'*64))
        verified = dict(id=new, action='verify-test', requestId='verify-123456', target='test', releaseTag=tag,
                        status='succeeded', createdAt='2026-12-17-19-01-43', technicalVerification=check)
        def request(app, route, method, payload, actor, **kw):
            self.assertEqual(method, 'GET')
            return 200, json.dumps({'/jobs/'+old:original, '/jobs/'+new:verified}[route]).encode()
        registry = SimpleNamespace(resolve=lambda path,method,payload: ({}, '/jobs/'+old), request=request)
        def projected():
            status, raw = forward_service_request(registry, 'GET', '/applications/intruoyi/jobs/'+old, {})
            self.assertEqual(status, 200)
            self.assertNotIn(b'hidden', raw)
            return json.loads(raw)['job']
        job = projected()
        self.assertEqual(job['status'], 'failed')
        self.assertEqual(job['testLoginRecheck']['jobId'], new)
        self.assertEqual(job['testLoginRecheck']['checks']['login'], 'passed')
        for obj,key,value in [(original,'superseded',False),(original,'currentStep','deploy'),
                              (verified,'action','mark-tested'),(verified,'status','running'),
                              (verified,'target','prod'),(verified,'createdAt',original['finishedAt']),
                              (check,'reconcilesJobIds',[]),(check,'packageSha256','b'*64),
                              (check['checks']['login']['evidence'],'authenticated',False),
                              (check['checks']['version'],'status','failed')]:
            with self.subTest(key=key):
                previous = obj[key]
                obj[key] = value
                self.assertNotIn('testLoginRecheck', projected())
                obj[key] = previous

    KEY = 'a' * 64

    def test_example_configuration_never_authorizes_a_service(self):
        from spug_service_auth import service_key_configured
        example = json.loads(Path(__file__).with_name('bridge.config.example.json').read_text(encoding='utf-8'))
        self.assertFalse(service_key_configured(example.get('runtimeControlServiceKey')))
        self.assertFalse(service_key_configured('REPLACE_WITH_RANDOM_PRIVATE_SERVICE_KEY_AT_LEAST_32_CHARS'))
        self.assertFalse(service_key_configured(' '*64))
        self.assertTrue(service_key_configured(self.KEY))

    def test_rejects_unregistered_source_options(self):
        payload = dict(applicationId='intruoyi', requestId='request-1234', commit='a'*40,
                       prepareTest=True, synchronizeApprovedSource=True)
        for field in ('sourceRemote', 'host', 'earlyProdOriginCheck', 'retryOf'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.auth('POST', '/applications/intruoyi/actions/build-release',
                          dict(payload, **{field: True}))

    def test_technical_pass_is_bound_to_the_original_test_publish(self):
        job = dict(id='JOB-0123456789', requestId='publish-1234', action='publish-test',
                   status='succeeded', releaseTag='2026-12-17-11-22-33', target='test',
                   externalPackageBinding=dict(packageSha256='b'*64))
        proof = dict(jobId=job['id'], env='test', releaseTag=job['releaseTag'],
                     packageSha256='b'*64, status='passed',
                     checks={k:dict(status='passed') for k in ('version', 'upgrade', 'login')})

        def projected(**changes):
            job['technicalVerification'] = dict(proof, **changes)
            _, raw = service_response('/applications/intruoyi/jobs/'+job['id'], 200, json.dumps(job).encode())
            return json.loads(raw)['job']

        self.assertEqual(projected()['technicalChecks'], dict.fromkeys(proof['checks'], 'passed'))
        for key, value in [('jobId', 'JOB-9999999999'), ('env', 'prod'), ('releaseTag', 'other'),
                           ('packageSha256', 'e'*64), ('status', 'failed'), ('checks', None)]:
            with self.subTest(key=key):
                self.assertNotIn('technicalChecks', projected(**{key:value}))

    def test_publish_response_only_exposes_persisted_binding_not_payload_keys(self):
        job = dict(id='JOB-0123456789', requestId='publish-1234', action='publish-test',
                   status='running', payload=dict(expectedBuildJobId='JOB-0123456789',
                       expectedExternalPackageSha256='b'*64, expectedExternalManifestSha256='c'*64))
        _, raw = service_response('/applications/intruoyi/actions/publish-test', 202, json.dumps(job).encode())
        self.assertEqual(set(json.loads(raw)), {'id', 'requestId', 'action', 'status'})

    def auth(self, method, path, payload=None, headers=None, key=None):
        return authorize_service_request(
            configured_key=self.KEY, supplied_key=self.KEY if key is None else key,
            method=method, path=path, payload=payload or {}, headers=headers or {})

    def test_service_key_allows_only_fixed_intuoyi_identity_read_routes_and_actions(self):
        for method, path, payload in [
            ('GET','/applications/intruoyi/identity',{}),
            ('GET','/applications/intruoyi/requests/request-1234',{}),
            ('GET','/applications/intruoyi/jobs/JOB-0123456789',{}),
            ('POST','/applications/intruoyi/actions/build-release',
             dict(applicationId='intruoyi', requestId='request-1234', commit='a'*40, prepareTest=True,
                  synchronizeApprovedSource=True)),
            ('POST','/applications/intruoyi/actions/publish-test',
             dict(applicationId='intruoyi', requestId='publish-1234', releaseTag='2026-12-16-10-11-12',
                  expectedBuildJobId='JOB-0123456789', expectedExternalPackageSha256='b'*64,
                  expectedExternalManifestSha256='c'*64)),
        ]:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.auth(method, path, payload), 'service:runtime-control')

    def test_service_auth_rejects_bad_key_origin_other_app_routes_and_actions(self):
        valid = dict(applicationId='intruoyi', requestId='request-1234', commit='a'*40, prepareTest=True,
                     synchronizeApprovedSource=True)
        attempts = [
            ('GET','/applications/intruoyi/state',{}, {}, None),
            ('GET','/applications/other-app/identity',{}, {}, None),
            ('GET','/applications/intruoyi/jobs/JOB-0123456789',{}, {'Origin':'https://spug.example'}, None),
            ('POST','/applications/intruoyi/actions/promote-prod',valid,{},None),
            ('POST','/applications/intruoyi/actions/build-release',dict(valid, releaseTag='2026-12-16-10-11-12', applicationId='other-app'),{},None),
            ('POST','/applications/intruoyi/actions/build-release',valid,{'Origin':'https://spug.example'},None),
            ('POST','/applications/intruoyi/actions/build-release',valid,{},'wrong-key'),
        ]
        for method, path, payload, headers, key in attempts:
            with self.subTest(method=method, path=path), self.assertRaises(ValueError):
                self.auth(method, path, payload, headers, key)

    def test_service_response_drops_payload_logs_and_unapproved_nested_fields(self):
        job = dict(id='JOB-0123456789', requestId='request-1234', action='publish-test',
                   status='succeeded', releaseTag='2026-12-16-10-11-12', target='test',
                   createdAt='a', finishedAt='b', currentStep='sealed',
                   payload={'commit':'a'*40, 'password':'secret', 'expectedBuildJobId':'JOB-0123456789',
                            'expectedExternalPackageSha256':'b'*64,
                            'expectedExternalManifestSha256':'c'*64},
                   externalPackageBinding=dict(buildJobId='JOB-0123456789', packageSha256='b'*64,
                                               manifestSha256='c'*64, releaseTag='2026-12-16-10-11-12'),
                   sealedPackage=dict(releaseTag='2026-12-16-10-11-12', gitCommit='a'*40,
                                      packageSha256='b'*64, manifestSha256='c'*64, stage='built',
                                      directory='/private/path'),
                   testPreparation={'status':'prepared', 'binding':dict(version='TestBuildPreparation/v1',
                       buildJobId='JOB-0123456789', releaseTag='2026-12-16-10-11-12', gitCommit='a'*40),
                       'result':{'secret':'leak'}},
                   logs=['sensitive command output'])
        raw = json.dumps({'found':True, 'requestId':'request-1234', 'job':job}).encode()
        status, result = service_response('/applications/intruoyi/requests/request-1234', 200, raw)
        parsed = json.loads(result)
        encoded = result.decode()
        self.assertEqual(status, 200)
        self.assertEqual(parsed['job']['sourceCommit'], 'a'*40)
        self.assertEqual(parsed['job']['sealedPackage']['packageSha256'], 'b'*64)
        self.assertEqual(parsed['job']['externalPackageBinding'], dict(buildJobId='JOB-0123456789',
                         packageSha256='b'*64, manifestSha256='c'*64, releaseTag='2026-12-16-10-11-12'))
        for forbidden in ('password', 'secret', 'logs', 'directory', '/private/path', 'command output', '"payload"', '"result"'):
            self.assertNotIn(forbidden, encoded)

    def test_service_summary_requires_persisted_external_binding(self):
        job = dict(id='JOB-0123456789', requestId='publish-1234', action='publish-test',
                   status='running', target='test', releaseTag='2026-12-16-10-11-12',
                   payload=dict(expectedBuildJobId='JOB-0123456789',
                                expectedExternalPackageSha256='b'*64,
                                expectedExternalManifestSha256='c'*64))
        status, raw = service_response('/applications/intruoyi/actions/publish-test', 202,
                                       json.dumps(job).encode())
        self.assertEqual(status, 202)
        self.assertNotIn('externalPackageBinding', json.loads(raw))

    def test_service_summary_projects_only_proven_same_job_test_recovery(self):
        recovery = dict(version='TestEnvironmentRecovery/v1', status='recovered', target='test',
            releaseTag='2026-12-16-10-11-12', requestId='publish-1234', baselineRestored=True,
            recoveryJobId='JOB-2222222222', receipt=dict(jobId='JOB-3333333333',
                originalJobId='JOB-1111111111', phase='opened', confirmedByJobId='JOB-2222222222'))
        job = dict(id='JOB-1111111111', requestId='publish-1234', action='publish-test',
            status='failed', target='test', releaseTag='2026-12-16-10-11-12',
            testEnvironmentRecovery=recovery)
        status, raw = service_response('/applications/intruoyi/jobs/JOB-1111111111', 200,
                                       json.dumps(job).encode())
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)['job']['testEnvironmentRecovery'], recovery)

        for key, value in (('requestId','other-request'), ('baselineRestored',False),
                           ('target','prod'), ('releaseTag','2026-12-17-00-00-00')):
            changed = dict(job, testEnvironmentRecovery=dict(recovery, **{key:value}))
            status, raw = service_response('/applications/intruoyi/jobs/JOB-1111111111', 200,
                                           json.dumps(changed).encode())
            with self.subTest(key=key):
                self.assertNotIn('testEnvironmentRecovery', json.loads(raw)['job'])

    def test_identity_and_source_sync_summary_are_strictly_projected(self):
        identity = dict(schemaVersion='ReleaseExecutorIdentity/v1',
            contractVersion='SpugRuntimeControl/v1',
            application=dict(id='intruoyi', repo='/private/repo'),
            capabilities={key:True for key in ('sourceSyncConfigured', 'requestLookup',
                'reservedTagAllocation', 'externalPublishBinding', 'prepareTest',
                'parallelTestPreparation')}, extra='secret')
        status, raw = service_response('/applications/intruoyi/identity', 200,
                                       json.dumps(identity).encode())
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw), dict(schemaVersion='ReleaseExecutorIdentity/v1',
            contractVersion='SpugRuntimeControl/v1', application={'id':'intruoyi'},
            capabilities=identity['capabilities']))

        job = dict(id='JOB-0123456789', requestId='build-1234', action='build-release',
            status='failed', releaseTag='2026-12-16-10-11-12',
            payload={'commit':'a'*40},
            sourceSync={'status':'passed', 'commit':'a'*40, 'headPreserved':True,
                        'sourceRemote':'private', 'error':'secret'},
            testPreparation={'status':'recovered', 'buildStatus':'failed', 'result':{'secret':'hidden'}})
        status, raw = service_response('/applications/intruoyi/actions/build-release', 200,
                                       json.dumps(job).encode())
        projected = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(projected['sourceSync'], {'status':'passed', 'commit':'a'*40,
                                                   'headPreserved':True})
        self.assertEqual(projected['testPreparation']['status'], 'recovered')
        self.assertNotIn('sourceRemote', raw.decode())
        self.assertNotIn('secret', raw.decode())

        job['sourceSync'] = {'status':'passed', 'commit':'bad', 'headPreserved':'yes'}
        status, raw = service_response('/applications/intruoyi/actions/build-release', 200,
                                       json.dumps(job).encode())
        self.assertNotIn('sourceSync', json.loads(raw))

    def test_old_executor_identity_projects_missing_capabilities_false_and_blocks_service(self):
        from spug_service_auth import project_identity_capabilities, service_capabilities_available
        projected = project_identity_capabilities({
            'schemaVersion':'ReleaseExecutorIdentity/v1',
            'application':{'id':'intruoyi'},
            'capabilities':{'sourceSyncConfigured':True, 'requestLookup':True}
        })
        self.assertTrue(projected['capabilities']['sourceSyncConfigured'])
        self.assertTrue(projected['capabilities']['requestLookup'])
        self.assertIsNone(projected['contractVersion'])
        self.assertFalse(projected['capabilities']['reservedTagAllocation'])
        self.assertFalse(projected['capabilities']['externalPublishBinding'])
        self.assertFalse(service_capabilities_available(projected))
        projected['contractVersion'] = 'SpugRuntimeControl/v1'
        projected['capabilities'] = {key:True for key in ('sourceSyncConfigured', 'requestLookup',
            'reservedTagAllocation', 'externalPublishBinding', 'prepareTest', 'parallelTestPreparation')}
        self.assertTrue(service_capabilities_available(projected))


class ExecutorCapabilityTests(unittest.TestCase):
    def test_only_service_can_start_an_approved_build_or_publish_an_external_candidate(self):
        from intruoyi_executor import IntRuoyiExecutor
        runtime = IntRuoyiExecutor.__new__(IntRuoyiExecutor)
        runtime.state = {'jobs': [], 'packages': [], 'environments': {}}
        runtime.c = {'applicationId': 'intruoyi', 'runtimeKind': 'remote-intruoyi'}
        runtime.lock = threading.RLock()
        runtime.ensure_persistence = lambda: None
        for action, args in [('build-release', dict(commit='a'*40, prepareTest=True,
                                                    synchronizeApprovedSource=True)),
                             ('publish-test', dict(expectedBuildJobId='JOB-0123456789',
                                                   releaseTag='2026-12-16-10-11-12'))]:
            payload = dict(args, applicationId='intruoyi', requestId='request-1234')
            with self.subTest(action=action), patch('executor.threading.Thread'), self.assertRaisesRegex(
                    ValueError, 'runtime-control service'):
                runtime.submit(action, payload, 'operator')
            self.assertEqual(runtime.state['jobs'], [])

    def test_real_source_fetch_pins_commit_and_keeps_dirty_checkout(self):
        import subprocess
        from intruoyi_executor import IntRuoyiExecutor
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder)/'source', Path(folder)/'checkout'
            def git(repo, *args):
                return subprocess.check_output(['git', '-C', str(repo), '-c', 'user.name=Spug test',
                    '-c', 'user.email=spug@localhost', *args], stderr=subprocess.PIPE).decode().strip()
            source.mkdir()
            git(source, 'init', '-q')
            git(source, 'commit', '--allow-empty', '-qm', 'baseline')
            git(source, 'clone', '-q', '--no-local', str(source), str(target))
            head = git(target, 'rev-parse', 'HEAD')
            (target/'keep.txt').write_text('local', encoding='utf-8')
            git(source, 'commit', '--allow-empty', '-qm', 'approved')
            approved = git(source, 'rev-parse', 'HEAD')
            git(source, 'commit', '--allow-empty', '-qm', 'later')
            runtime = IntRuoyiExecutor.__new__(IntRuoyiExecutor)
            runtime.c = {'repo': str(target), 'sourceRemote': 'origin'}
            runtime.password = 'unit-only'
            result = synchronize_approved_source(runtime, approved)
            self.assertEqual(result['commit'], approved)
            self.assertEqual(git(target, 'rev-parse', 'FETCH_HEAD'), approved)
            self.assertEqual(git(target, 'rev-parse', 'HEAD'), head)
            self.assertEqual((target/'keep.txt').read_text(encoding='utf-8'), 'local')

    def test_concrete_executor_and_bridge_identity_over_loopback(self):
        import subprocess
        import spug_service_auth
        from application_registry import ApplicationRegistry
        from executor import create_server, executor_service_capabilities
        from intruoyi_executor import IntRuoyiExecutor

        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(['git', 'init', '-q', folder], check=True)
            subprocess.run(['git', '-C', folder, 'remote', 'add', 'approved', folder], check=True)
            runtime = IntRuoyiExecutor.__new__(IntRuoyiExecutor)
            runtime.c = dict(applicationId='intruoyi', runtimeKind='remote-intruoyi',
                             sourceRemote='approved', repo=folder, bridgeKey='test-only', port=0)
            runtime.lock = threading.RLock()
            runtime.state = {'jobs': []}
            caps = executor_service_capabilities(runtime)
            self.assertTrue(all(caps.values()), caps)
            with create_server(runtime, runtime.c) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    app = dict(id='intruoyi', name='Test', repo=folder, scope='isolated',
                               status='ready', bridgeKey=runtime.c['bridgeKey'],
                               executorUrl='http://127.0.0.1:' + str(server.server_port))
                    registry = ApplicationRegistry(dict(defaultApplication='intruoyi', applications=[app]))
                    for route in ('identity', 'requests/request-1234'):
                        status, raw = spug_service_auth.forward_service_request(
                            registry, 'GET', '/applications/intruoyi/' + route, {})
                        self.assertEqual(status, 200)
                        if route == 'identity':
                            self.assertTrue(spug_service_auth.service_capabilities_available(json.loads(raw)))
                        else:
                            self.assertEqual(json.loads(raw), dict(found=False, requestId='request-1234'))
                finally:
                    server.shutdown()
                    worker.join()

    def test_capabilities_follow_actual_executor_implementation(self):
        from executor import Executor, executor_service_capabilities

        class StaleExecutor:
            c = {'applicationId':'intruoyi', 'runtimeKind':'remote-intruoyi',
                 'sourceRemote':'approved-origin', 'repo':'/repo'}
            run = staticmethod(lambda args, **kwargs: b'https://example.invalid/repo.git')

        stale = executor_service_capabilities(StaleExecutor())
        self.assertTrue(stale['requestLookup'])
        self.assertFalse(stale['reservedTagAllocation'])
        self.assertFalse(stale['externalPublishBinding'])
        self.assertFalse(stale['prepareTest'])
        self.assertFalse(stale['parallelTestPreparation'])
        self.assertFalse(stale['sourceSyncConfigured'])

        class NoopRemoteExecutor(Executor):
            def build(self, job): pass
            def submit(self, action, payload, actor): pass
            def execute_bound(self, job): pass
            def check_test_preparation_admission(self, action, payload): pass
            def test_preparation_owner(self, binding): pass

        current = NoopRemoteExecutor.__new__(NoopRemoteExecutor)
        current.c = dict(applicationId='intruoyi', runtimeKind='remote-intruoyi',
                         sourceRemote='approved-origin', repo='/repo')
        current.run = lambda args, **kwargs: b'https://example.invalid/repo.git'
        caps = executor_service_capabilities(current)
        self.assertTrue(caps['requestLookup'])
        self.assertFalse(caps['sourceSyncConfigured'])
        self.assertFalse(caps['reservedTagAllocation'])
        self.assertFalse(caps['externalPublishBinding'])
        self.assertFalse(caps['prepareTest'])
        self.assertFalse(caps['parallelTestPreparation'])

    def test_unconfigured_source_remote_is_not_advertised(self):
        from executor import Executor, executor_service_capabilities

        class CurrentExecutor(Executor):
            def build(self, job): pass
            def submit(self, action, payload, actor): pass
            def execute_bound(self, job): pass
            def check_test_preparation_admission(self, action, payload): pass
            def test_preparation_owner(self, binding): pass

        current = CurrentExecutor.__new__(CurrentExecutor)
        current.c = dict(applicationId='intruoyi', runtimeKind='remote-intruoyi',
                         sourceRemote='approved-origin', repo='/repo')
        current.run = lambda args, **kwargs: (_ for _ in ()).throw(RuntimeError('remote missing'))
        caps = executor_service_capabilities(current)
        self.assertFalse(caps['sourceSyncConfigured'])
        self.assertFalse(caps['prepareTest'])
        self.assertFalse(caps['parallelTestPreparation'])


if __name__ == '__main__':
    unittest.main()
