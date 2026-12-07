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
    except BaseException:
        with executor.lock:
            record.update(status='failed', finishedAt=_now(), elapsedSeconds=time.monotonic()-started)
            executor.save()
        raise
    else:
        with executor.lock:
            record.update(status='passed', finishedAt=_now(), elapsedSeconds=time.monotonic()-started)
            executor.save()


def prepare_role_contexts(root, jar, frontend, nginx, release_info):
    # Exclusive creation: no prior build context can contaminate this candidate.
    root.mkdir()
    backend = root/'backend'; backend.mkdir()
    web = root/'frontend'; web.mkdir()
    shutil.copyfile(jar, backend/'app.jar')
    shutil.copytree(frontend, web/'frontend')
    shutil.copyfile(nginx, web/'nginx.conf')
    encoded = json.dumps(release_info, ensure_ascii=False)
    (backend/'release-info.json').write_text(encoded, encoding='utf-8')
    (web/'frontend/release-info.json').write_text(encoded, encoding='utf-8')
    return dict(backend=backend, frontend=web)
