import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from build_pipelines import run_build_pipelines


class BuildPipelineTests(unittest.TestCase):
    def executor(self, save=None):
        lock = threading.RLock()
        def checked_save():
            self.assertTrue(lock._is_owned())
            if save:
                save()
        return SimpleNamespace(lock=lock, save=checked_save,
                               step=lambda job, name: checked_save())

    def test_backend_image_starts_while_frontend_compile_is_running(self):
        frontend_running = threading.Event()
        backend_image = threading.Event()
        def compile_backend():
            self.assertTrue(frontend_running.wait(3))
        def image_backend():
            backend_image.set()
            return 'backend-image'
        def compile_frontend():
            frontend_running.set()
            self.assertTrue(backend_image.wait(3), 'backend image waited for frontend compilation')
        job = {}
        result = run_build_pipelines(self.executor(), job, {
            'backend': [('compile-backend', compile_backend), ('build-image-backend', image_backend)],
            'frontend': [('compile-frontend', compile_frontend), ('build-image-frontend', lambda: 'frontend-image')]})
        self.assertEqual(result, {'backend': 'backend-image', 'frontend': 'frontend-image'})
        self.assertEqual([r['status'] for r in job['buildPipelines'].values()], ['passed', 'passed'])
        self.assertTrue(all(r['status'] == 'passed' for r in job['buildTimings']))

    def test_failure_waits_for_active_branch_and_prevents_its_next_stage(self):
        running = threading.Event(); release = threading.Event(); failed = threading.Event()
        exited = threading.Event(); later = []; errors = []
        def compile_backend():
            self.assertTrue(running.wait(3))
            raise ValueError('backend failed')
        def compile_frontend():
            running.set()
            self.assertTrue(release.wait(3))
            exited.set()
        job = {}
        def saved():
            if job.get('buildPipelines', {}).get('backend', {}).get('status') == 'failed':
                failed.set()
        def invoke():
            try:
                run_build_pipelines(self.executor(saved), job, {
                    'backend': [('compile-backend', compile_backend), ('build-image-backend', lambda: later.append('backend'))],
                    'frontend': [('compile-frontend', compile_frontend), ('build-image-frontend', lambda: later.append('frontend'))]})
            except BaseException as error:
                errors.append(error)
        worker = threading.Thread(target=invoke)
        worker.start()
        try:
            self.assertTrue(failed.wait(3))
            self.assertTrue(worker.is_alive(), 'failure escaped before active branch ended')
            self.assertFalse(exited.is_set())
        finally:
            release.set(); worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertTrue(exited.is_set())
        self.assertEqual(later, [])
        self.assertEqual(str(errors[0]), 'backend failed')
        self.assertEqual(job['buildPipelines']['frontend']['status'], 'cancelled')

    def test_simultaneous_failures_are_both_reported(self):
        barrier = threading.Barrier(2)
        def fail(role):
            barrier.wait(3)
            raise ValueError(role)
        with self.assertRaises(ExceptionGroup) as caught:
            run_build_pipelines(self.executor(), {}, {
                role: [(role, lambda role=role: fail(role))] for role in ('backend', 'frontend')})
        self.assertEqual({str(e) for e in caught.exception.exceptions}, {'backend', 'frontend'})

    def test_persistence_failure_prevents_side_effects(self):
        effects = []
        def save():
            raise OSError('state unavailable')
        with self.assertRaisesRegex(OSError, 'state unavailable'):
            run_build_pipelines(self.executor(save), {}, {
                role: [(role, lambda: effects.append(role))] for role in ('backend', 'frontend')})
        self.assertEqual(effects, [])

    def test_image_slot_serializes_images_and_rechecks_cancellation(self):
        first_running = threading.Event(); second_waiting = threading.Event(); effects = []
        job = {}
        def saved():
            if job.get('buildPipelines', {}).get('frontend', {}).get('waitingFor') == 'image-slot':
                second_waiting.set()
        def backend_image():
            first_running.set()
            self.assertTrue(second_waiting.wait(3))
            raise ValueError('image failed')
        def frontend_compile():
            self.assertTrue(first_running.wait(3))
        with self.assertRaisesRegex(ValueError, 'image failed'):
            run_build_pipelines(self.executor(saved), job, {
                'backend': [('build-image-backend', backend_image)],
                'frontend': [('compile-frontend', frontend_compile), ('build-image-frontend', lambda: effects.append('image'))]},
                image_stages={'build-image-backend', 'build-image-frontend'})
        self.assertEqual(effects, [])
        self.assertEqual(job['buildPipelines']['frontend']['status'], 'cancelled')

    def test_thread_start_failure_joins_already_running_branch(self):
        started = threading.Event(); failed_start = threading.Event(); exited = threading.Event()
        real_thread = threading.Thread
        calls = []
        def action():
            started.set()
            self.assertTrue(failed_start.wait(3))
            exited.set()
        def make_thread(**kwargs):
            if calls:
                self.assertTrue(started.wait(3))
                failed_start.set()
                raise RuntimeError('thread unavailable')
            calls.append(True)
            return real_thread(**kwargs)
        with patch('build_pipelines.threading.Thread', side_effect=make_thread):
            with self.assertRaisesRegex(RuntimeError, 'thread unavailable'):
                run_build_pipelines(self.executor(), {}, {
                    'backend': [('compile-backend', action)],
                    'frontend': [('compile-frontend', lambda: None)]})
        self.assertTrue(exited.is_set())


if __name__ == '__main__':
    unittest.main()
