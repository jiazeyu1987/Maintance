"""Real Git deletion runs out of process and can resume from durable evidence."""
import time
import json
import subprocess
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import build_worktree_cleanup as cleanup
import intruoyi_build as builder
from test_build_worktree_cleanup import BuildWorktreeCleanupTest


class CleanupResumeTest(BuildWorktreeCleanupTest):
    def test_sealed_package_keeps_pending_operation(self):
        executor = SimpleNamespace(c={'repo':str(self.repo), 'buildWorktreeRoot':str(self.build_root)}, lock=threading.RLock(), save=lambda:None)
        job = dict(buildWorktree=str(self.worktree), releaseTag='candidate',
                   payload={'commit':self.commit}, sealedPackage={'gitCommit':self.commit})
        def pending(*args, **kwargs):
            kwargs['before_remove']({'status':'pending', 'removalOperation':{'token':'owned'}})
            raise cleanup.CleanupPending('active worker')
        with patch.object(builder, 'cleanup_build_worktree', side_effect=pending):
            with self.assertRaises(cleanup.CleanupPending):
                builder.cleanup_sealed_build(executor, job)
        self.assertEqual(job['buildWorktreeCleanup']['status'], 'pending')
        self.assertEqual(job['buildWorktreeCleanup']['removalOperation']['token'], 'owned')
        self.assertEqual(job['sealedPackage'], {'gitCommit':self.commit})

    def test_worker_job_waits_for_real_descendant(self):
        code = ('from cleanup_worker import windows_job; import subprocess,sys,time; '
                'wait=windows_job(); child=subprocess.Popen([sys.executable,"-c","import time; time.sleep(.5)"]); '
                'start=time.monotonic(); wait(); assert time.monotonic()-start>=.3; child.wait()')
        subprocess.run([sys.executable, '-B', '-c', code], check=True, timeout=20)

    def test_pid_reuse_and_receipt_mismatch_preserve_checkout(self):
        directory = self.build_root/'.cleanup-operations'; directory.mkdir()
        request = dict(token='fixture', repo=str(self.repo.resolve()), path=str(self.worktree.resolve()), commit=self.commit)
        path = directory/'fixture.json'
        path.write_text(json.dumps(request), encoding='utf-8')
        operation = dict(request, requestFile=str(path), pid=123, createTime=1)
        with patch.object(cleanup.psutil, 'Process', return_value=SimpleNamespace(create_time=lambda:2)):
            with self.assertRaisesRegex(ValueError, 'PID was reused'):
                cleanup._observe_removal(operation, self.repo, self.worktree, self.build_root, self.commit, 0)
        path.with_suffix('.result.json').write_text(json.dumps(dict(request, token='wrong', status='exited')),
                                                  encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'receipt ownership differs'):
            cleanup._observe_removal(operation, self.repo, self.worktree, self.build_root, self.commit, 0)
        self.assertTrue(self.worktree.exists())

    def test_pending_operation_resumes_without_second_launch(self):
        proof = {}
        def save(value):
            proof.clear(); proof.update(value)
        with self.assertRaises(cleanup.CleanupPending):
            cleanup.cleanup_build_worktree(self.repo, self.worktree, self.build_root, self.commit,
                                           before_remove=save, wait_seconds=0)
        self.assertEqual(proof['status'], 'pending')
        self.assertIn('removalOperation', proof)
        deadline = time.monotonic()+30
        while True:
            try:
                with patch.object(cleanup, '_start_removal', side_effect=AssertionError('duplicate launch')):
                    result = cleanup.cleanup_build_worktree(self.repo, self.worktree, self.build_root,
                        self.commit, prior_proof=dict(proof), before_remove=save, wait_seconds=0)
                break
            except cleanup.CleanupPending:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.1)
        self.assertEqual(result['status'], 'passed')
        self.assertFalse(self.worktree.exists())

    def test_save_failure_does_not_authorize_worker(self):
        def fail(value):
            if value.get('removalOperation'):
                raise OSError('persistence failed')
        with self.assertRaisesRegex(OSError, 'persistence failed'):
            cleanup.cleanup_build_worktree(self.repo, self.worktree, self.build_root, self.commit,
                                           before_remove=fail)
        self.assertTrue(self.worktree.exists())
        with self.assertRaisesRegex(ValueError, 'already has a cleanup operation'):
            self.clean()


if __name__ == '__main__':
    unittest.main()
