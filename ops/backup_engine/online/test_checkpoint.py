import datetime as dt
import unittest

from checkpoint import Window, WriteWindowError, object_policy, mysql_lock, redis_pause


class WindowTests(unittest.TestCase):
    def test_policy_only_denies_writes_until_deadline(self):
        now = dt.datetime.now(dt.timezone.utc)
        end = now + dt.timedelta(seconds=10)
        doc = object_policy(['online-check', 'archive-bucket'], now, end)
        for rule in doc['Statement']:
            self.assertEqual(rule['Effect'], 'Deny')
            self.assertFalse(any('Get' in s or 'List' in s for s in rule['Action']))
            self.assertEqual(rule['Condition']['DateLessThan']['aws:CurrentTime'],
                             end.strftime('%Y-%m-%dT%H:%M:%SZ'))
            self.assertTrue(all(s.startswith(('arn:aws:s3:::online-check/', 'arn:aws:s3:::archive-bucket/'))
                                for s in rule['Resource']))
        for names in ([], ['*'], ['../escape'], ['online-check', 'online-check']):
            with self.assertRaises(WriteWindowError):
                object_policy(names, now, end)
        for n in (-1, 0, 31):
            with self.assertRaises(WriteWindowError):
                object_policy(['online-check'], now, now + dt.timedelta(seconds=n))

    def test_deadlines_cannot_be_extended(self):
        for n in (-5, 0, 1, 31, True, 3.5):
            with self.assertRaises(WriteWindowError):
                Window(n)
        for n in (0, -1, True, 31, "1;select 1"):
            with self.assertRaises(WriteWindowError):
                mysql_lock(n)
        lease = Window(8)
        with lease:
            self.assertLessEqual(lease.seconds(), 8)
            self.assertIn('wait_timeout=', mysql_lock(lease.seconds()))
            self.assertEqual(redis_pause(lease.seconds())[-1], 'WRITE')
        self.assertEqual(lease.record['outcome'], 'released')
        with self.assertRaises(WriteWindowError):
            with lease:
                pass

    def test_all_release_actions_attempted_after_failure(self):
        trace = []
        def failed_release():
            trace.append('bad')
            raise RuntimeError('sensitive')
        window = Window(8)
        with self.assertRaisesRegex(WriteWindowError, 'RELEASE_FAILED') as error:
            with window:
                window.on_release('mysql', lambda: trace.append('good'))
                window.on_release('redis', failed_release)
                raise ValueError('capture failed')
        self.assertNotIn('sensitive', str(error.exception))
        self.assertEqual(trace, ['bad', 'good'])
        self.assertEqual(window.record['outcome'], 'release_unknown')
        self.assertNotIn('releasedAt', window.record)

    def test_abort_never_counts_as_capture(self):
        window = Window(8)
        with self.assertRaisesRegex(ValueError, 'capture failed'):
            with window:
                raise ValueError('capture failed')
        self.assertEqual(window.record['outcome'], 'aborted')
        self.assertGreaterEqual(window.record['elapsedMs'], 0)
