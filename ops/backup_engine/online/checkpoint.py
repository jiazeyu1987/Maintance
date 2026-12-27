"""Bounded storage-side primitives for the TEST online checkpoint.

The caller must drain the application before entry, and verify every fence
and snapshot independently. Ending a window never issues a recovery point.
"""
import datetime as dt
import re
import time

UTC = dt.timezone.utc
MAX_SECONDS = 30


class WriteWindowError(RuntimeError):
    pass


def _check(seconds):
    if type(seconds) is not int or not 1 <= seconds <= MAX_SECONDS:
        raise WriteWindowError('INVALID_FENCE_DURATION')


def mysql_lock(seconds):
    """Use a dedicated non-reconnecting idle connection. No keepalives."""
    _check(seconds)
    return ('SET SESSION lock_wait_timeout=1; SET SESSION wait_timeout=%d; '
            'FLUSH TABLES WITH READ LOCK; SELECT CONNECTION_ID();' % seconds)


def redis_pause(seconds):
    _check(seconds)
    return ['CLIENT', 'PAUSE', str(seconds * 1000), 'WRITE']


def object_policy(buckets, now, end):
    """Attach only to a dedicated object writer without admin/bucket rights."""
    if (not isinstance(buckets, (list, tuple)) or not buckets
            or not all(isinstance(b, str) and re.fullmatch('[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', b)
                       and '..' not in b for b in buckets) or len(set(buckets)) != len(buckets)):
        raise WriteWindowError('INVALID_BUCKETS')
    if (now.tzinfo is None or end.tzinfo is None or
            not 1 <= (end - now).total_seconds() <= MAX_SECONDS):
        raise WriteWindowError('INVALID_FENCE_DURATION')
    return {'Version': '2012-10-17', 'Statement': [{
        'Effect': 'Deny',
        'Action': ['s3:PutObject', 's3:DeleteObject', 's3:DeleteObjectVersion',
                   's3:AbortMultipartUpload', 's3:PutObjectTagging', 's3:DeleteObjectTagging',
                   's3:PutObjectRetention', 's3:PutObjectLegalHold'],
        'Resource': ['arn:aws:s3:::' + b + '/*' for b in sorted(buckets)],
        'Condition': {'DateLessThan': {
            'aws:CurrentTime': end.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}}
    }]}


class Window:
    """Single-use timing and cleanup scope, using monotonic time plus UTC.

    The deadline is rounded down to a whole second for the S3 condition.
    An expired lease invalidates observations even if cleanup succeeds.
    """
    def __init__(self, seconds):
        _check(seconds)
        if seconds < 2:
            raise WriteWindowError('WINDOW_TOO_SHORT')
        self._duration = seconds
        self._actions = []
        self.record = {}

    def __enter__(self):
        if self.record:
            raise WriteWindowError('WINDOW_REUSE')
        self._start = int(time.monotonic() * 1e9)
        now = dt.datetime.now(UTC)
        self.end = (now + dt.timedelta(seconds=self._duration)).replace(microsecond=0)
        self._deadline = self._start + int((self.end - now).total_seconds() * 1e9)
        self.record.update(startedAt=now.isoformat(), expiresAt=self.end.isoformat(), outcome='active')
        return self

    def seconds(self):
        if self.record.get('outcome') != 'active':
            raise WriteWindowError('WINDOW_INACTIVE')
        remaining = min((self._deadline - int(time.monotonic() * 1e9)) / 1e9,
                        (self.end - dt.datetime.now(UTC)).total_seconds())
        if remaining < 1:
            raise WriteWindowError('WINDOW_EXPIRED')
        return int(remaining)

    def on_release(self, name, release):
        if self.record.get('outcome') != 'active' or not callable(release):
            raise WriteWindowError('INVALID_RELEASE')
        self._actions.append((name, release))

    def __exit__(self, exc_type, exc_value, traceback):
        errors = []
        while self._actions:
            name, release = self._actions.pop()
            try:
                release()
            except Exception as error:
                errors.append((name, type(error).__name__))
        now = dt.datetime.now(UTC)
        stop = int(time.monotonic() * 1e9)
        self.record.update(elapsedMs=(stop - self._start) // 1000000, cleanupFinishedAt=now.isoformat())
        if errors:
            self.record.update(outcome='release_unknown', errors=errors)
            raise WriteWindowError('RELEASE_FAILED')
        self.record.update(releasedAt=now.isoformat(), outcome='aborted' if exc_type else 'released')
        if stop >= self._deadline or now >= self.end:
            self.record['outcome'] = 'expired'
            raise WriteWindowError('WINDOW_EXPIRED')
        return False
