"""Linux subprocess regression for the FULL data observation time budget."""
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'ops/recovery'), str(ROOT / 'ops/backup_engine/formal')]
from formal_capture_budget import drain_owned_process
from formal_data_evidence import DataMySql
from minimal_capture_support import Budget
from formal_snapshot_linux import FormalSnapshotError
from formal_data_evidence import validate_limits


class CaptureDataDeadlineTests(unittest.TestCase):
    def test_data_row_limit_accepts_observed_database_scale(self):
        value = dict(max_rows=20_000_000, max_nodes=100_000_000,
            max_bytes=16*1024**3, seconds=7200)
        self.assertEqual(validate_limits(value), value)

    def test_data_row_limit_still_rejects_values_above_supported_cap(self):
        value = dict(max_rows=50_000_001, max_nodes=100_000_000,
            max_bytes=16*1024**3, seconds=7200)
        with self.assertRaises(FormalSnapshotError):
            validate_limits(value)

    def test_packaged_capture_query_uses_bounded_backoff(self):
        sys.path.insert(0, str(ROOT / 'ops/backup_engine'))
        from build_variants import standard_sources, safe_fixes
        payload = safe_fixes(standard_sources()[0])
        source = payload['common/repository_minimal.py'].decode('utf-8')
        self.assertIn('time.sleep(min(30.0, 2.0 ** min(query, 4), max(0, deadline.end - time.monotonic())))', source)
        self.assertNotIn('time.sleep(min(0.25, max(0, deadline.end - time.monotonic())))', source)

    def test_data_stream_uses_enclosing_data_observation_deadline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mysql = DataMySql('fixture', 'private-fixture', timeout=1)
            mysql._command = lambda *args: [sys.executable, '-c',
                'import sys,time;sys.stdin.buffer.read();time.sleep(1.4);sys.stdout.buffer.write(b"slow-row\\n")']
            mysql.deadline = time.monotonic() + 4
            budget = Budget(root, dict(workSeconds=8, maxWrittenBytes=65536, minimumFreeBytes=1))
            with budget.activate():
                mysql.data_query_to_file('SELECT 1;', database='app',
                    expected_uuid='11111111-1111-1111-1111-111111111111',
                    path=root/'slow-rows', max_bytes=65536)
            self.assertEqual((root/'slow-rows').read_bytes(), b'slow-row\n')

    def test_native_pipe_still_checks_guard_and_reaps_owned_child(self):
        payload = b'x' * 1_518_704
        child = subprocess.Popen(
            [sys.executable, '-c', f'import os;os.write(1,b"x"*{len(payload)})'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = io.BytesIO()
        checks = []
        result = drain_owned_process(child, b'', output, guard=lambda: checks.append('guard'),
            deadline=time.monotonic()+2, stderr_limit=0)
        self.assertEqual(result['returncode'], 0)
        self.assertEqual(output.getvalue(), payload)
        self.assertGreaterEqual(len(checks), len(payload)//65536)
        self.assertIsNotNone(child.returncode)
        self.assertTrue(child.stdout.closed)
        self.assertTrue(child.stderr.closed)

    def test_data_stream_still_rejects_expired_enclosing_deadline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            class Observer:
                process = None
                def before(self, argv): pass
                def started(self, process, argv): self.process = process
                def finished(self, process): pass

            observer = Observer()
            mysql = DataMySql('fixture', 'private-fixture', timeout=1, process_observer=observer)
            mysql._command = lambda *args: [sys.executable, '-c',
                'import sys,time;sys.stdin.buffer.read();time.sleep(1.5);sys.stdout.buffer.write(b"late\\n")']
            mysql.deadline = time.monotonic()+.25
            budget = Budget(root, dict(workSeconds=8, maxWrittenBytes=65536, minimumFreeBytes=1))
            with budget.activate(), self.assertRaises(FormalSnapshotError):
                mysql.data_query_to_file('SELECT 1;', database='app',
                    expected_uuid='11111111-1111-1111-1111-111111111111',
                    path=root/'late-rows', max_bytes=65536)
            self.assertIsNotNone(observer.process)
            self.assertIsNotNone(observer.process.returncode)
            self.assertTrue(observer.process.stdout.closed)
            self.assertTrue(observer.process.stderr.closed)
            self.assertEqual((root/'late-rows').read_bytes(), b'')

    def test_data_stream_without_enclosing_deadline_keeps_query_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            class Observer:
                process = None
                def before(self, argv): pass
                def started(self, process, argv): self.process = process
                def finished(self, process): pass

            observer = Observer()
            mysql = DataMySql('fixture', 'private-fixture', timeout=1, process_observer=observer)
            mysql._command = lambda *args: [sys.executable, '-c',
                'import sys,time;sys.stdin.buffer.read();time.sleep(1.4);sys.stdout.buffer.write(b"late\\n")']
            budget = Budget(root, dict(workSeconds=8, maxWrittenBytes=65536, minimumFreeBytes=1))
            with budget.activate(), self.assertRaises(FormalSnapshotError):
                mysql.data_query_to_file('SELECT 1;', database='app',
                    expected_uuid='11111111-1111-1111-1111-111111111111',
                    path=root/'query-limited-rows', max_bytes=65536)
            self.assertIsNotNone(observer.process)
            self.assertIsNotNone(observer.process.returncode)
            self.assertEqual((root/'query-limited-rows').read_bytes(), b'')

    def test_standard_backup_package_contains_the_fixed_data_stream(self):
        sys.path.insert(0, str(ROOT/'ops/backup_engine'))
        from build_variants import standard_sources, safe_fixes
        payload, _ = standard_sources()
        package = safe_fixes(payload)
        local = (ROOT/'ops/backup_engine/formal/formal_data_evidence.py').read_bytes()
        self.assertEqual(package['formal/formal_data_evidence.py'], local)
        self.assertIn(b'data_deadline=getattr(self,\'deadline\',None)', package['formal/formal_data_evidence.py'])
        self.assertIn(b"'dataMaxRows': (1, 50000000),", package['formal/minimal_capture_support.py'])
        self.assertIn(b'0 < max_rows <= 50000000', package['formal/formal_source_migration_ledger.py'])


if __name__ == '__main__':
    unittest.main()
