"""Role-specific build inputs and durable, independently measured stage attempts."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import shutil
import time


def _now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def measured_stage(executor, job, name):
    record = dict(name=name, status='running', startedAt=_now())
    with executor.lock:
        job.setdefault('buildTimings', []).append(record)
        executor.save()
    started = time.monotonic()
    try:
        yield
    except BaseException as stage_error:
        try:
            with executor.lock:
                record.update(status='failed', finishedAt=_now(), elapsedSeconds=time.monotonic()-started)
                executor.save()
        except BaseException as persistence_error:
            raise BaseExceptionGroup('Build stage and persistence failed', [stage_error, persistence_error]) from None
        raise
    else:
        with executor.lock:
            record.update(status='passed', finishedAt=_now(), elapsedSeconds=time.monotonic()-started)
            executor.save()


def prepare_role_context(root, role, jar, frontend, nginx, release_info):
    if role not in ('backend', 'frontend'):
        raise ValueError('Unknown build context role')
    context = root/role
    context.mkdir()
    encoded = json.dumps(release_info, ensure_ascii=False)
    if role == 'backend':
        shutil.copyfile(jar, context/'app.jar')
        (context/'release-info.json').write_text(encoded, encoding='utf-8')
    else:
        shutil.copytree(frontend, context/'frontend')
        shutil.copyfile(nginx, context/'nginx.conf')
        (context/'frontend/release-info.json').write_text(encoded, encoding='utf-8')
    return context


def prepare_role_contexts(root, jar, frontend, nginx, release_info):
    # Exclusive creation: no prior build context can contaminate this candidate.
    root.mkdir()
    return {role: prepare_role_context(root, role, jar, frontend, nginx, release_info)
            for role in ('backend', 'frontend')}
