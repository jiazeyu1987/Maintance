"""Closeout remains visible while a real owned deletion completes."""
import json
import copy
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import subprocess
import sys
import psutil
import build_worktree_cleanup as cleanup
from test_build_worktree_cleanup import BuildWorktreeCleanupTest


class BuildCleanupStateTest(BuildWorktreeCleanupTest):
    def executor(self, proof):
        proof.update(packageSha256='package',manifestSha256='manifest')
        job=dict(id='build-one', action='build-release', status='succeeded', releaseTag='candidate',
                 payload={'commit':self.commit}, buildWorktree=str(self.worktree),
                 sealedPackage={'gitCommit':self.commit,'releaseTag':'candidate','packageSha256':'package','manifestSha256':'manifest'}, buildWorktreeCleanup=proof)
        return SimpleNamespace(c={'repo':str(self.repo),'buildWorktreeRoot':str(self.build_root)},
            state={'jobs':[job]},lock=threading.RLock(),save=lambda:None),job

    def test_unverified_pending_is_blocked(self):
        from build_cleanup_state import reconcile
        ex,job=self.executor({'status':'pending'})
        reconcile(ex)
        self.assertEqual(job['buildWorktreeCleanup']['status'],'blocked')
        self.assertEqual(job['status'],'succeeded')
        self.assertTrue(self.worktree.exists())

    def test_real_deletion_reconciles_without_second_launch(self):
        from build_cleanup_state import reconcile, validate_pending
        proof={}
        def save(value): proof.clear();proof.update(value)
        with self.assertRaises(cleanup.CleanupPending):
            cleanup.cleanup_build_worktree(self.repo,self.worktree,self.build_root,self.commit,
                before_remove=save,wait_seconds=0)
        self.assertTrue(proof['sourceVerified'])
        ex,job=self.executor(proof)
        for key in ('packageSha256','manifestSha256'):
            altered=copy.deepcopy(job);altered['buildWorktreeCleanup'][key]='different'
            with self.assertRaisesRegex(ValueError,'sealed package binding'):
                validate_pending(ex,altered)
        altered=copy.deepcopy(job);altered['sealedPackage']['releaseTag']='different'
        with self.assertRaisesRegex(ValueError,'sealed package binding'):
            validate_pending(ex,altered)
        altered=copy.deepcopy(job);altered['buildWorktreeCleanup']['removalOperation']['commit']='different'
        with self.assertRaisesRegex(ValueError,'request identity'):
            validate_pending(ex,altered)
        deadline=time.monotonic()+30
        while job['buildWorktreeCleanup']['status']=='pending':
            with patch.object(cleanup,'_start_removal',side_effect=AssertionError('duplicate delete')):
                reconcile(ex)
            self.assertLess(time.monotonic(),deadline)
            time.sleep(.05)
        self.assertEqual(job['buildWorktreeCleanup']['status'],'passed')
        self.assertFalse(self.worktree.exists())

    def test_blocked_closeout_refuses_candidate(self):
        from build_cleanup_state import require_candidate_ready, summary
        ex,job=self.executor({'status':'blocked','reason':'unknown file'})
        with self.assertRaisesRegex(ValueError,'closeout'):
            require_candidate_ready(ex,'candidate')
        self.assertEqual(summary(ex)[0]['status'],'blocked')

    def test_pending_without_verified_identity_refuses_candidate(self):
        from build_cleanup_state import require_candidate_ready
        ex,job=self.executor({'status':'pending'})
        with self.assertRaisesRegex(ValueError,'closeout'):
            require_candidate_ready(ex,'candidate')

    def test_launch_window_is_not_reconciled_while_build_is_running(self):
        from build_cleanup_state import reconcile
        ex,job=self.executor({'status':'pending'})
        job['status']='running'
        reconcile(ex)
        self.assertEqual(job['buildWorktreeCleanup']['status'],'pending')

    def test_restart_observer_reconciles_existing_real_worker(self):
        from build_cleanup_state import Coordinator
        proof={}
        def save(value): proof.clear();proof.update(value)
        with self.assertRaises(cleanup.CleanupPending):
            cleanup.cleanup_build_worktree(self.repo,self.worktree,self.build_root,self.commit,
                before_remove=save,wait_seconds=0)
        # Recreate an executor from its serialized receipt, as on restart.
        ex,job=self.executor(json.loads(json.dumps(proof)))
        with patch.object(cleanup,'_start_removal',side_effect=AssertionError('duplicate delete')):
            observer=Coordinator(ex)
            try:
                deadline=time.monotonic()+30
                while job['buildWorktreeCleanup']['status']=='pending':
                    self.assertLess(time.monotonic(),deadline);time.sleep(.1)
            finally: observer.close()
        self.assertFalse(observer.thread.is_alive())
        self.assertEqual(job['buildWorktreeCleanup']['status'],'passed')

    def test_valid_deferred_cleanup_does_not_raise_pending(self):
        import intruoyi_build
        proof={}
        ex,job=self.executor(proof)
        intruoyi_build.cleanup_sealed_build(ex,job,defer_deletion=True)
        self.assertIn(job['buildWorktreeCleanup']['status'],('pending','passed'))
        self.assertNotEqual(job['status'],'failed')
        deadline=time.monotonic()+30
        from build_cleanup_state import reconcile
        while job['buildWorktreeCleanup']['status']=='pending':
            reconcile(ex);self.assertLess(time.monotonic(),deadline);time.sleep(.05)
        self.assertEqual(job['buildWorktreeCleanup']['status'],'passed')

    def test_receipt_observation_does_not_hold_state_lock(self):
        from build_cleanup_state import reconcile
        ex,job=self.executor({'status':'pending'})
        entered=threading.Event();release=threading.Event()
        def read(executor,copied):
            entered.set();release.wait(5);raise ValueError('fixture blocked')
        with patch('build_cleanup_state.validate_pending',side_effect=read):
            worker=threading.Thread(target=reconcile,args=(ex,));worker.start()
            try:
                self.assertTrue(entered.wait(5))
                self.assertTrue(ex.lock.acquire(timeout=.2),'Snapshot/state lock blocked by filesystem read')
                ex.lock.release()
            finally:release.set();worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(job['buildWorktreeCleanup']['status'],'blocked')

class BuildCleanupProcessTest(unittest.TestCase):
    def test_service_stop_unknown_process_observation_stays_draining_and_records_once(self):
        from build_cleanup_state import observe_service_shutdown
        saved=[]
        ex=SimpleNamespace(state={'jobs':[]},lock=threading.RLock(),draining=True,
                           save=lambda:saved.append(True),worker=None)
        with patch('build_cleanup_state.service_shutdown_ready',side_effect=psutil.AccessDenied(pid=1)), \
                patch('sys.stderr') as stderr:
            self.assertFalse(observe_service_shutdown(ex))
            self.assertFalse(observe_service_shutdown(ex))
        self.assertTrue(ex.draining)
        self.assertEqual(len(ex.state['serviceStopErrors']),1)
        self.assertEqual(ex.state['serviceStopErrors'][0]['errorType'],'AccessDenied')
        self.assertEqual(len(saved),1)
        self.assertTrue(stderr.write.called)
        with patch('build_cleanup_state.service_shutdown_ready',return_value=True):
            self.assertTrue(observe_service_shutdown(ex))

    def test_service_stop_failed_error_persistence_still_cannot_exit(self):
        from build_cleanup_state import observe_service_shutdown
        ex=SimpleNamespace(state={'jobs':[]},lock=threading.RLock(),draining=True,
                           save=lambda:(_ for _ in ()).throw(OSError('secret-path')),worker=None)
        with patch('build_cleanup_state.service_shutdown_ready',side_effect=RuntimeError('secret-token')), \
                patch('sys.stderr') as stderr:
            self.assertFalse(observe_service_shutdown(ex))
        self.assertTrue(ex.persistence_failed)
        self.assertNotIn('secret',str(ex.state['serviceStopErrors']))
        self.assertNotIn('secret',str(stderr.write.call_args_list))

    def test_snapshot_exposes_closeout_without_filesystem_observation(self):
        from intruoyi_executor import IntRuoyiExecutor
        from pathlib import Path
        ex=object.__new__(IntRuoyiExecutor)
        ex.c={'targets':{},'applicationId':'app','displayName':'App','repo':'repo'}
        ex.root=Path('.');ex.runtime=SimpleNamespace();ex.lock=threading.RLock();ex.ensure_persistence=lambda:None
        ex.state={'jobs':[{'id':'build','status':'succeeded','releaseTag':'candidate','buildWorktreeCleanup':{'status':'pending'}}],
                  'packages':[],'environments':{}}
        with patch('build_cleanup_state.reconcile',side_effect=AssertionError('GET must not observe filesystem')):
            result=ex.snapshot()
        self.assertEqual(result['buildCloseouts'],[{'jobId':'build','releaseTag':'candidate','status':'pending','reason':None,'completed':False}])

    def test_idle_observer_stays_alive_until_close(self):
        from build_cleanup_state import Coordinator
        ex=SimpleNamespace(state={'jobs':[]},lock=threading.RLock())
        coordinator=Coordinator(ex)
        try:
            time.sleep(1.2)
            self.assertTrue(coordinator.thread.is_alive())
        finally:coordinator.close()
        self.assertFalse(coordinator.thread.is_alive())

    def test_job_id_only_remote_resume_rejects_blocked_closeout_at_submit(self):
        from intruoyi_executor import IntRuoyiExecutor
        ex=object.__new__(IntRuoyiExecutor)
        original={'id':'original','action':'publish-test','releaseTag':'candidate','status':'failed'}
        build={'id':'build','action':'build-release','status':'succeeded','releaseTag':'candidate','buildWorktreeCleanup':{'status':'blocked'}}
        ex.state={'jobs':[original,build],'packages':[]};ex.c={'applicationId':'app'}
        ex.lock=threading.RLock();ex.ensure_persistence=lambda:None
        with patch('executor.Executor.submit',return_value={'status':'incorrectly accepted'}):
            with self.assertRaisesRegex(ValueError,'closeout blocked'):
                ex.submit('resolve-task',{'requestId':'request-123','applicationId':'app','jobId':'original','decision':'retry'},'actor')

    def test_service_shutdown_waits_for_live_blocked_cleanup_worker(self):
        from build_cleanup_state import service_shutdown_ready
        child=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(.7)'])
        try:
            proof={'status':'blocked','removalOperation':{'pid':child.pid,'createTime':psutil.Process(child.pid).create_time()}}
            ex=SimpleNamespace(state={'jobs':[{'status':'succeeded','buildWorktreeCleanup':proof}]},lock=threading.RLock(),worker=None)
            self.assertFalse(service_shutdown_ready(ex))
            child.wait(timeout=5)
            self.assertTrue(service_shutdown_ready(ex))
        finally:child.wait(timeout=5)

    def test_pending_cannot_complete_package(self):
        from build_cleanup_state import require_candidate_ready
        job={'releaseTag':'candidate','buildWorktreeCleanup':{'status':'pending'}}
        ex=SimpleNamespace(state={'jobs':[job]},lock=threading.RLock())
        with patch('build_cleanup_state.reconcile'),patch('build_cleanup_state.validate_pending'):
            with self.assertRaisesRegex(ValueError,'final completion'):
                require_candidate_ready(ex,'candidate',require_closed=True)

    def test_tracker_excludes_only_registered_real_cleanup_process(self):
        from local_processes import Tracker
        owned=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(2)'])
        other=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(2)'])
        try:
            identity=psutil.Process(owned.pid).create_time()
            cleanup_job={'buildWorktreeCleanup':{'status':'pending','removalOperation':{'pid':owned.pid,'createTime':identity}}}
            job={};ex=SimpleNamespace(c={},state={'jobs':[cleanup_job,job]},lock=threading.RLock(),save=lambda:None)
            tracker=Tracker(ex,job)
            try:
                deadline=time.monotonic()+1.5
                while not any(p['pid']==other.pid for p in job.get('localProcesses',[])):
                    self.assertLess(time.monotonic(),deadline);time.sleep(.05)
                self.assertNotIn(owned.pid,[p['pid'] for p in job['localProcesses']])
            finally:tracker.close()
        finally:owned.wait(timeout=5);other.wait(timeout=5)

    def test_observer_exception_is_persisted_and_stops_thread(self):
        from build_cleanup_state import Coordinator
        ex=SimpleNamespace(state={'jobs':[{'buildWorktreeCleanup':{'status':'pending'}}]},lock=threading.RLock(),save=lambda:None)
        with patch('build_cleanup_state.reconcile',side_effect=RuntimeError('read failed')):
            coordinator=Coordinator(ex)
            try:
                deadline=time.monotonic()+3
                while coordinator.thread.is_alive():
                    self.assertLess(time.monotonic(),deadline);time.sleep(.05)
            finally:coordinator.close()
        self.assertEqual(ex.state['jobs'][0]['buildWorktreeCleanup']['status'],'blocked')
        self.assertIn('observer failed',ex.state['jobs'][0]['buildWorktreeCleanup']['reason'])

if __name__=='__main__': unittest.main()
