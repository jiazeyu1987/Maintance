"""Build step state must not change while another branch snapshots the job."""
import threading
import unittest

from executor import Executor


class BuildStateLockTests(unittest.TestCase):
    def test_step_waits_for_shared_snapshot_lock(self):
        executor = object.__new__(Executor)
        executor.lock = threading.RLock()
        job = {'currentStep': 'before'}
        entered, logged = threading.Event(), threading.Event()
        errors = []

        def log(*_):
            if not executor.lock._is_owned():
                errors.append('step mutated outside shared lock')
            logged.set()

        executor.log = log

        def step():
            entered.set()
            executor.step(job, 'after', effects=True)

        with executor.lock:
            worker = threading.Thread(target=step)
            worker.start()
            self.assertTrue(entered.wait(2))
            changed_during_snapshot = logged.wait(.1)
            before = dict(job)
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertFalse(changed_during_snapshot)
        self.assertEqual(before, {'currentStep': 'before'})
        self.assertEqual(job, {'currentStep': 'after', 'effectsStarted': True})
        self.assertEqual(errors, [])
