import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest

from build_stages import measured_stage, prepare_role_contexts


class BuildStageTests(unittest.TestCase):
    def test_role_contexts_exclude_unrelated_payload_and_preserve_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); frontend=root/'frontend';frontend.mkdir()
            (frontend/'index.html').write_bytes(b'web-content')
            (root/'app.jar').write_bytes(b'jar-content')
            (root/'nginx.conf').write_bytes(b'nginx-content')
            info={'releaseTag':'test','sourceCommit':'a'*40}
            roles=prepare_role_contexts(root/'contexts',root/'app.jar',frontend,root/'nginx.conf',info)
            self.assertEqual({p.name for p in roles['backend'].iterdir()},{'app.jar','release-info.json'})
            self.assertEqual({p.name for p in roles['frontend'].iterdir()},{'frontend','nginx.conf'})
            self.assertEqual((roles['backend']/'app.jar').read_bytes(),b'jar-content')
            self.assertEqual((roles['frontend']/'frontend/index.html').read_bytes(),b'web-content')
            self.assertEqual(json.loads((roles['backend']/'release-info.json').read_text()),info)
            self.assertEqual(json.loads((roles['frontend']/'frontend/release-info.json').read_text()),info)
            self.assertFalse((frontend/'release-info.json').exists())
            with self.assertRaises(FileExistsError):
                prepare_role_contexts(root/'contexts',root/'app.jar',frontend,root/'nginx.conf',info)

    def test_success_and_failure_are_durable_without_exception_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'state.json'; job={}
            executor=SimpleNamespace(lock=threading.RLock(),save=lambda:path.write_text(json.dumps(job),encoding='utf8'))
            with measured_stage(executor,job,'compile-backend'):
                self.assertEqual(json.loads(path.read_text())['buildTimings'][0]['status'],'running')
            try:
                with measured_stage(executor,job,'compile-frontend'):
                    raise ValueError('private-secret')
            except ValueError as error:
                self.assertEqual(str(error),'private-secret')
            else:self.fail('failure was swallowed')
            records=json.loads(path.read_text())['buildTimings']
            self.assertEqual([r['status'] for r in records],['passed','failed'])
            self.assertNotIn('private-secret',path.read_text())
            for record in records:
                self.assertGreaterEqual(record['elapsedSeconds'],0)
                self.assertTrue(record['startedAt']);self.assertTrue(record['finishedAt'])

    def test_repeated_stage_preserves_prior_attempt(self):
        job={}; executor=SimpleNamespace(lock=threading.RLock(),save=lambda:None)
        for _ in range(2):
            with measured_stage(executor,job,'docker-backend'):pass
        self.assertEqual(len(job['buildTimings']),2)

    def test_initial_persistence_failure_prevents_stage_effects(self):
        job={}; effects=[]
        def save():raise OSError('disk full')
        executor=SimpleNamespace(lock=threading.RLock(),save=save)
        with self.assertRaisesRegex(OSError,'disk full'):
            with measured_stage(executor,job,'build-image-backend'):
                effects.append('must not run')
        self.assertEqual(effects,[])

    def test_terminal_persistence_failure_is_not_success(self):
        job={};saved=[]
        def save():
            if saved:raise OSError('disk full')
            saved.append(json.dumps(job))
        executor=SimpleNamespace(lock=threading.RLock(),save=save)
        with self.assertRaisesRegex(OSError,'disk full'):
            with measured_stage(executor,job,'build-image-backend'):pass
        self.assertEqual(json.loads(saved[0])['buildTimings'][0]['status'],'running')

    def test_action_and_terminal_persistence_failure_both_survive(self):
        job = {}
        def save():
            if job['buildTimings'][0]['status'] == 'failed':
                raise OSError('state unavailable')
        executor = SimpleNamespace(lock=threading.RLock(), save=save)
        with self.assertRaises(ExceptionGroup) as caught:
            with measured_stage(executor, job, 'compile-backend'):
                raise ValueError('compiler failed')
        self.assertEqual([str(e) for e in caught.exception.exceptions], ['compiler failed', 'state unavailable'])

if __name__=='__main__':unittest.main()
