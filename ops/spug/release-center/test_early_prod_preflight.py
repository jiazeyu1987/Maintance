import threading
import unittest
from types import SimpleNamespace

from early_prod_preflight import build_with_early_prod_preflight


class EarlyProductionOriginCheckTests(unittest.TestCase):
    origin = dict(releaseTag='v1', fingerprint='f1', schemaSha256='s1', ledgerSha256='l1',
                  ledgerRecords=[], images={'backend':'sha256:'+'a'*64,'frontend':'sha256:'+'b'*64},
                  backendHealth={'status':'UP'}, frontendHttpStatus=200, maintenance=False,
                  readOnly={'read_only':False,'super_read_only':False})

    def fixture(self, enabled):
        job = dict(id='JOB-0123456789', payload={'commit':'a'*40,'earlyProdOriginCheck':enabled},
                   releaseTag='2026-12-09-00-00-00')
        runtime = SimpleNamespace(observe=lambda env: self.origin)
        ex = SimpleNamespace(runtime=runtime, lock=threading.RLock(), save=lambda:None,
            state={'environments':{'prod':dict(self.origin,baselineStatus='registered')}})
        return ex,job

    def test_opt_in_probe_overlaps_build_and_warns_on_origin_drift(self):
        ex,job = self.fixture(True)
        observing = threading.Event()
        ex.runtime.observe = lambda env: (observing.set(), dict(self.origin, schemaSha256='drift'))[1]
        built=[]
        def build(*_, early_prod_check):
            early_prod_check.start()
            self.assertTrue(observing.wait(2), 'origin worker did not enter while build was active')
            built.append(True)
        build_with_early_prod_preflight(ex,job,build)
        self.assertEqual(built,[True])
        self.assertEqual(job['earlyProdOriginCheck']['status'],'warning')
        self.assertEqual(job['earlyProdOriginCheck']['result']['drift'],['schemaSha256'])

    def test_default_never_observes_production(self):
        ex,job=self.fixture(False)
        job['payload'].pop('earlyProdOriginCheck')
        ex.runtime.observe=lambda *_:self.fail('production must not be read')
        build_with_early_prod_preflight(ex,job,lambda *_:None)
        self.assertNotIn('earlyProdOriginCheck',job)

    def test_remote_failure_is_persisted_as_warning_without_hiding_it(self):
        ex,job=self.fixture(True)
        ex.runtime.observe=lambda *_:(_ for _ in ()).throw(ConnectionError('unreachable'))
        build_with_early_prod_preflight(ex,job,lambda *_,early_prod_check:early_prod_check.start())
        self.assertEqual(job['earlyProdOriginCheck']['status'],'warning')
        self.assertEqual(job['earlyProdOriginCheck']['errorType'],'ConnectionError')

    def test_new_build_binds_reserved_tag_before_observing(self):
        ex, job = self.fixture(True)
        tag = job['releaseTag']
        job['releaseTag'] = None
        binding_seen = []
        ex.runtime.observe = lambda _: (binding_seen.append(job['earlyProdOriginCheck']['releaseTag']), self.origin)[1]

        def build(_, current, **options):
            self.assertNotIn('earlyProdOriginCheck', current)
            current['releaseTag'] = tag
            options['early_prod_check'].start()

        build_with_early_prod_preflight(ex, job, build)
        self.assertEqual(binding_seen, [tag])

    def test_build_failure_before_tag_reservation_does_not_observe_production(self):
        ex, job = self.fixture(True)
        job['releaseTag'] = None
        ex.runtime.observe = lambda *_: self.fail('production must not be read')

        def fail_before_freezing(*_, **options):
            raise RuntimeError('source verification failed')

        with self.assertRaisesRegex(RuntimeError, 'source verification failed'):
            build_with_early_prod_preflight(ex, job, fail_before_freezing)
        self.assertNotIn('earlyProdOriginCheck', job)


if __name__=='__main__':
    unittest.main()
