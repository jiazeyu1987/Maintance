"""Observe durable owned deletion separately from immutable package readiness."""
import os
import copy
import json
from pathlib import Path
import threading
from executor import require, stamp
import build_worktree_cleanup as cleanup


def validate_pending(executor, job):
    proof=job.get('buildWorktreeCleanup',{})
    target=Path(job['buildWorktree']).absolute()
    root=Path(executor.c['buildWorktreeRoot']).resolve()
    seal=job.get('sealedPackage',{})
    require(proof.get('sourceVerified') is True and proof.get('ownershipVerified') is True
            and proof.get('commit')==job['payload']['commit']==job['sealedPackage']['gitCommit']
            and Path(proof.get('path','')).absolute()==target
            and target==root/job['releaseTag'], 'Build closeout verified source binding missing')
    require(seal.get('releaseTag')==job['releaseTag'] and
            all(seal.get(k) and proof.get(k)==seal[k] for k in ('packageSha256','manifestSha256')),
            'Build closeout sealed package binding differs')
    op=proof.get('removalOperation',{})
    require(op.get('pid') and op.get('createTime') and op.get('token'),
            'Build closeout worker identity missing')
    request=Path(op.get('requestFile',''))
    expected=dict(token=op['token'],repo=str(Path(executor.c['repo']).resolve()),path=str(target),commit=proof['commit'])
    require(request.parent==root/'.cleanup-operations' and request.name==op['token']+'.json'
            and all(op.get(k)==v for k,v in expected.items()) and json.loads(request.read_text('utf8'))==expected,
            'Build closeout request identity differs')
    return proof,target,root,op


def reconcile(executor):
    """No new deletion and no full source scans; callers never invoke from GET."""
    with executor.lock:
        if any(j.get('status')=='running' and j.get('action') in ('build-release','resolve-task')
               for j in executor.state['jobs']): return
        candidates=copy.deepcopy([j for j in executor.state['jobs']
                                  if j.get('buildWorktreeCleanup',{}).get('status')=='pending'])
    for copied in candidates:
        try:
            proof,target,root,op=validate_pending(executor,copied)
            code=cleanup._observe_removal(op,executor.c['repo'],target,root,proof['commit'],0)
            require(code==0,'Build closeout deletion did not exit successfully')
            require(not os.path.lexists(cleanup._long(target))
                    and cleanup._registration(executor.c['repo'],target) is None,
                    'Build closeout residual requires explicit investigation')
            result=dict(proof,status='passed',gitRemovalExitCode=code,
                physicalPathExists=False,registeredAfter=False,producedNewCommits=False)
        except cleanup.CleanupPending:
            continue
        except Exception as error:
            result=dict(copied.get('buildWorktreeCleanup',{}),status='blocked',reason=str(error))
        with executor.lock:
            job=next(j for j in executor.state['jobs'] if j['id']==copied['id'])
            if job.get('buildWorktreeCleanup')!=copied.get('buildWorktreeCleanup'):continue
            job['buildWorktreeCleanup']=result
            executor.save()


def require_candidate_ready(executor,tag,*,require_closed=False):
    require(not getattr(executor,'build_cleanup_observer_error',None),'Build closeout observer failed')
    reconcile(executor)
    with executor.lock:
        jobs=copy.deepcopy([job for job in executor.state['jobs']
                            if job.get('releaseTag')==tag and job.get('buildWorktreeCleanup')])
    for job in jobs:
        status=job['buildWorktreeCleanup']['status']
        require(status in ('pending','passed'),'Build closeout blocked; inspect owned worktree')
        require(not require_closed or status=='passed','Build closeout pending; final completion must wait')
        if status=='pending': validate_pending(executor,job)


def summary(executor):
    return [dict(jobId=j['id'],releaseTag=j.get('releaseTag'),
                 status=j['buildWorktreeCleanup']['status'],
                 reason=j['buildWorktreeCleanup'].get('reason'),
                 completed=j['buildWorktreeCleanup']['status']=='passed')
            for j in executor.state['jobs'] if j.get('buildWorktreeCleanup')]


def excluded_processes(executor):
    """Only registered, identity-matching cleanup workers and their descendants."""
    import psutil
    result=set()
    with executor.lock:
        operations=[j['buildWorktreeCleanup'].get('removalOperation',{}) for j in executor.state['jobs']
                    if j.get('buildWorktreeCleanup',{}).get('removalOperation')]
    for op in operations:
        if not op.get('pid') or not op.get('createTime'):continue
        try:
            p=psutil.Process(op['pid'])
            if p.create_time()!=op['createTime']:continue
            result.add((p.pid,p.create_time()))
            for child in p.children(recursive=True):result.add((child.pid,child.create_time()))
        except psutil.NoSuchProcess:continue
        except psutil.AccessDenied as error:
            raise RuntimeError('Build closeout process ownership cannot be inspected') from error
    return result


class Coordinator:
    def __init__(self,executor):
        self.executor=executor;self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,name='build-closeout-observer',daemon=True)
        self.thread.start()

    def run(self):
        while not self.stop.wait(1):
            try:
                reconcile(self.executor)
            except Exception as error:
                record_observer_failure(self.executor,error)
                return

    def close(self):
        self.stop.set();self.thread.join(timeout=125)
        require(not self.thread.is_alive(),'Build closeout observer did not stop')

def pending(executor):
    with executor.lock:
        return any(j.get('buildWorktreeCleanup',{}).get('status')=='pending' for j in executor.state['jobs'])


def service_shutdown_ready(executor):
    """SCM drains owned workers before its kill-on-close process job exits."""
    with executor.lock:
        running=any(j.get('status')=='running' for j in executor.state['jobs'])
        worker=executor.worker
    return not (running or pending(executor) or excluded_processes(executor)
                or (worker and worker.is_alive()))


def observe_service_shutdown(executor):
    """Unknown ownership defers SCM stop; it must never reach kill-on-close."""
    try:
        return service_shutdown_ready(executor)
    except Exception as error:
        error_type=type(error).__name__
        with executor.lock:
            executor.draining=True
            errors=executor.state.setdefault('serviceStopErrors',[])
            if any(item['errorType']==error_type for item in errors):return False
            errors.append(dict(errorType=error_type,time=stamp(),
                reason='Service stop deferred: owned cleanup process observation could not be confirmed'))
            try:executor.save()
            except Exception as save_error:
                executor.persistence_failed=True
                errors[-1]['persistenceErrorType']=type(save_error).__name__
            import sys
            try:print('Service stop deferred: cleanup process observation failed ('+error_type+')',file=sys.stderr,flush=True)
            except Exception as log_error:
                errors[-1]['logErrorType']=type(log_error).__name__
                executor.persistence_failed=True
        return False


def start_observer(executor):
    with executor.lock:
        current=getattr(executor,'build_cleanup_coordinator',None)
        if pending(executor) and (current is None or not current.thread.is_alive()):
            try:executor.build_cleanup_coordinator=Coordinator(executor)
            except Exception as error:
                record_observer_failure(executor,error)
                raise


def record_observer_failure(executor,error):
    # Persist failures independently from the successful immutable build record.
    with executor.lock:
        executor.build_cleanup_observer_error=type(error).__name__
        for job in executor.state['jobs']:
            proof=job.get('buildWorktreeCleanup',{})
            if proof.get('status')=='pending':
                job['buildWorktreeCleanup']=dict(proof,status='blocked',reason='Build closeout observer failed: '+type(error).__name__)
        try:executor.save()
        except Exception:
            # ensure_persistence rejects the whole executor on failed saving.
            executor.persistence_failed=True
