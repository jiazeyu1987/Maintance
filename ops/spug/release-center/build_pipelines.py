"""Independent role pipelines with fail-closed scheduling and a joined lifetime."""
from datetime import datetime, timezone
import threading

from build_stages import measured_stage


def _now():
    return datetime.now(timezone.utc).isoformat()


def run_build_pipelines(executor, job, pipelines, *, image_stages=(), max_image_builds=1):
    if set(pipelines) != {'backend', 'frontend'} or max_image_builds != 1:
        raise ValueError('Exactly two role pipelines and one image build slot are required')
    cancelled = threading.Event()
    image_slot = threading.Semaphore(max_image_builds)
    schedule_lock = threading.RLock()
    errors = []
    results = {}
    with executor.lock:
        job['buildPipelines'] = {role: dict(status='pending', stage=None) for role in pipelines}
        executor.save()

    def update(role, **values):
        with executor.lock:
            job['buildPipelines'][role].update(values)
            executor.save()

    def record_error(error):
        cancelled.set()
        with schedule_lock:
            errors.append(error)

    def branch(role, stages):
        try:
            update(role, status='running', startedAt=_now())
            value = None
            for name, action in stages:
                with schedule_lock:
                    if cancelled.is_set():
                        update(role, status='cancelled', finishedAt=_now())
                        return
                    update(role, stage=name, waitingFor='image-slot' if name in image_stages else None)
                acquired = False
                try:
                    if name in image_stages:
                        image_slot.acquire()
                        acquired = True
                    # Waiting for another image never grants permission after a failure.
                    with schedule_lock:
                        if cancelled.is_set():
                            update(role, status='cancelled', waitingFor=None, finishedAt=_now())
                            return
                        update(role, waitingFor=None)
                        measured = measured_stage(executor, job, name)
                        measured.__enter__()
                    try:
                        value = action()
                    except BaseException as error:
                        # Cancel immediately, before persistence or releasing the image slot.
                        cancelled.set()
                        measured.__exit__(type(error), error, error.__traceback__)
                        raise
                    else:
                        measured.__exit__(None, None, None)
                except BaseException:
                    cancelled.set()
                    raise
                finally:
                    if acquired:
                        image_slot.release()
            with schedule_lock:
                results[role] = value
            update(role, status='passed', finishedAt=_now())
        except BaseException as error:
            record_error(error)
            try:
                update(role, status='failed', waitingFor=None, finishedAt=_now())
            except BaseException as persistence_error:
                record_error(persistence_error)

    started = []
    try:
        for role, stages in pipelines.items():
            if cancelled.is_set():
                update(role, status='cancelled', finishedAt=_now())
                continue
            thread = threading.Thread(target=branch, args=(role, stages), name='build-'+role)
            thread.start()
            started.append(thread)
    except BaseException as error:
        record_error(error)
    finally:
        # No cleanup/verification may observe the worktree until every owned worker ends.
        for thread in started:
            while thread.is_alive():
                try:
                    thread.join()
                except BaseException as error:
                    record_error(error)
    if cancelled.is_set():
        for role in pipelines:
            try:
                with executor.lock:
                    if job['buildPipelines'][role]['status'] == 'pending':
                        update(role, status='cancelled', finishedAt=_now())
            except BaseException as error:
                record_error(error)
    if len(errors) == 1:
        raise errors[0]
    if errors:
        raise BaseExceptionGroup('Build pipelines failed', errors)
    return results
