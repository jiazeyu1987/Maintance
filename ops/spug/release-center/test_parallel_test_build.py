"""Local orchestration tests using actual threads; no remote acceptance claim."""
import threading
from types import SimpleNamespace
import unittest

from intruoyi_runtime import RuntimeUncertain
from parallel_test_build import build_with_preparation


class ParallelBuildTests(unittest.TestCase):
    origin = dict(releaseTag='original',fingerprint='origin',schemaSha256='schema',ledgerSha256='ledger',
                  ledgerRecords=[],images={'backend':'sha256:'+'a'*64,'frontend':'sha256:'+'b'*64},
                  backendHealth={'status':'UP'},frontendHttpStatus=200,maintenance=False,
                  readOnly={'read_only':False,'super_read_only':False})

    def fixture(self, call):
        job = dict(id='JOB-0123456789', payload=dict(prepareTest=True, commit='a'*40),
                   releaseTag='2026-12-07-23-00-00')
        runtime = SimpleNamespace(operation_context=threading.local(), call=call)
        executor = SimpleNamespace(lock=threading.RLock(), runtime=runtime,
                                   state={'jobs':[job],'packages': [],'environments':{'test':self.origin}}, save=lambda: None)
        return executor, job

    def prepared(self, binding):
        return dict(status='prepared', preparation=binding, origin=self.origin)

    def test_default_build_never_starts_remote_preparation(self):
        ex, job = self.fixture(lambda *a, **k: self.fail('remote call'))
        job['payload'].pop('prepareTest')
        seen = []
        build_with_preparation(ex, job, lambda e,j:seen.append(j['id']))
        self.assertEqual(seen, [job['id']])
        self.assertNotIn('testPreparation', job)

    def test_real_threads_overlap_and_join_before_success(self):
        entered, compiled = threading.Event(), threading.Event()
        ids = []
        def call(env, action, **kw):
            self.assertEqual((env,action), ('test','prepare-test-build'))
            self.assertIs(ex.runtime.operation_context.binding[0], job)
            ids.append(threading.get_ident())
            entered.set()
            self.assertTrue(compiled.wait(3))
            return self.prepared(kw['preparation'])
        ex, job = self.fixture(call)
        def build(e,j,preparation):
            preparation.start()
            self.assertTrue(entered.wait(3))
            self.assertEqual(j['testPreparation']['status'], 'preparing')
            compiled.set()
            e.state['packages'].append(dict(releaseTag=j['releaseTag']))
        build_with_preparation(ex,job,build)
        self.assertNotEqual(ids[0], threading.get_ident())
        self.assertEqual(job['testPreparation']['status'], 'prepared')
        self.assertEqual(ex.state['packages'][0]['testPreparation'],job['testPreparation']['binding'])

    def test_build_failure_waits_then_aborts_original_preparation(self):
        calls=[]
        def call(env,action,**kw):
            calls.append(action)
            return dict(status='aborted' if action.startswith('abort') else 'prepared',
                        preparation=kw['preparation'], observation=self.origin)
        ex,job=self.fixture(call)
        def build(e,j,preparation):
            preparation.start()
            raise ValueError('compile failed')
        with self.assertRaisesRegex(ValueError,'compile failed'):
            build_with_preparation(ex,job,build)
        self.assertEqual(calls,['prepare-test-build','abort-test-preparation'])
        self.assertEqual(job['testPreparation']['status'],'aborted')
        self.assertEqual(job['testPreparation']['buildStatus'],'failed')

    def test_unknown_prepare_never_attempts_abort_or_registers_ready(self):
        calls=[]
        def call(env,action,**kw):
            calls.append(action)
            raise RuntimeUncertain('disconnected')
        ex,job=self.fixture(call)
        def build(e,j,preparation):
            preparation.start()
            e.state['packages'].append(dict(releaseTag=j['releaseTag']))
        with self.assertRaises(RuntimeUncertain):
            build_with_preparation(ex,job,build)
        self.assertEqual(calls,['prepare-test-build'])
        self.assertEqual(job['testPreparation']['status'],'recovery-required')
        self.assertNotIn('testPreparation',ex.state['packages'][0])

    def test_known_prepare_failure_aborts_and_still_fails_build_job(self):
        calls=[]
        def call(env,action,**kw):
            calls.append(action)
            if action=='prepare-test-build':raise ValueError('capture failed')
            return dict(status='aborted',preparation=kw['preparation'],observation=self.origin)
        ex,job=self.fixture(call)
        def build(e,j,preparation):preparation.start()
        with self.assertRaisesRegex(ValueError,'capture failed'):
            build_with_preparation(ex,job,build)
        self.assertEqual(calls,['prepare-test-build','abort-test-preparation'])
        self.assertEqual(job['testPreparation']['status'],'aborted')

    def test_abort_failure_retains_both_failure_types(self):
        def call(env,action,**kw):
            if action.startswith('abort'):raise RuntimeUncertain('abort disconnected')
            return self.prepared(kw['preparation'])
        ex,job=self.fixture(call)
        def build(e,j,preparation):
            preparation.start()
            raise ValueError('compiler failed')
        with self.assertRaises(RuntimeUncertain):build_with_preparation(ex,job,build)
        self.assertEqual(job['testPreparation']['status'],'recovery-required')
        self.assertEqual(job['testPreparation']['buildErrorType'],'ValueError')
        self.assertEqual(job['testPreparation']['abortErrorType'],'RuntimeUncertain')

    def test_wrong_remote_binding_does_not_become_prepared(self):
        def call(env,action,**kw):
            return dict(status='prepared',preparation=dict(kw['preparation'],gitCommit='b'*40))
        ex,job=self.fixture(call)
        def build(e,j,preparation):preparation.start()
        with self.assertRaises(Exception):build_with_preparation(ex,job,build)
        self.assertEqual(job['testPreparation']['status'],'recovery-required')

    def test_failure_before_frozen_inputs_does_not_touch_test(self):
        ex,job=self.fixture(lambda *a,**k:self.fail('unexpected remote call'))
        def build(e,j,preparation):raise ValueError('migration contract')
        with self.assertRaisesRegex(ValueError,'migration contract'):build_with_preparation(ex,job,build)
        self.assertNotIn('testPreparation',job)

    def test_readonly_preflight_rejection_requires_no_restore(self):
        calls=[]
        def call(env,action,**kw):
            calls.append(action)
            return dict(status='not-started',noTargetEffects=True,
                        preparation=kw['preparation'],errorType='ValueError')
        ex,job=self.fixture(call)
        def build(e,j,preparation):preparation.start()
        with self.assertRaisesRegex(ValueError,'preflight rejected'):
            build_with_preparation(ex,job,build)
        self.assertEqual(calls,['prepare-test-build'])
        self.assertEqual(job['testPreparation']['status'],'not-started')
        self.assertEqual(job['resolution']['decision'],'preparation-not-started')
        self.assertNotIn('abortResult',job['testPreparation'])

    def test_unproven_no_effects_response_remains_uncertain(self):
        for proof in (False, 'true', None):
            with self.subTest(proof=proof):
                calls=[]
                def call(env,action,**kw):
                    calls.append(action)
                    return dict(status='not-started',noTargetEffects=proof,
                                preparation=kw['preparation'],errorType='ValueError')
                ex,job=self.fixture(call)
                def build(e,j,preparation):preparation.start()
                with self.assertRaises(RuntimeUncertain):build_with_preparation(ex,job,build)
                self.assertEqual(calls,['prepare-test-build'])
                self.assertNotIn('resolution',job)
