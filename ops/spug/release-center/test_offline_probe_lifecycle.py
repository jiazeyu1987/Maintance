"""Bound Docker startup separately; never confuse client and container exits."""
import subprocess
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import build_artifact_guard as guard


class OfflineProbeLifecycleTest(unittest.TestCase):
    def test_timeout_retains_bound_sanitized_state_outside_temporary_probe(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'failure.json'
            trace = {'phase': 'wait', 'elapsedSeconds': 45.1}
            state = dict(Status='running', Running=True, ExitCode=0, Error='secret error',
                         StartedAt='2026-12-02T00:00:00Z', FinishedAt='0001-01-01T00:00:00Z')
            with patch.object(guard.subprocess, 'run', return_value=
                    subprocess.CompletedProcess([], 0, json.dumps(state).encode(), b'private')):
                guard.record_probe_failure(path, 'probe', {'releaseTag': 'tag'}, trace)
            proof = json.loads(path.read_text(encoding='utf8'))
            self.assertEqual(proof['container'], 'probe')
            self.assertEqual(proof['binding'], {'releaseTag': 'tag'})
            self.assertEqual(proof['trace'], trace)
            self.assertTrue(proof['state']['Running'])
            self.assertNotIn('secret', path.read_text(encoding='utf8'))
            self.assertNotIn('private', path.read_text(encoding='utf8'))

    def test_failed_state_inspection_is_explicit_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'failure.json'
            with patch.object(guard.subprocess, 'run', side_effect=subprocess.TimeoutExpired('private', 10)):
                guard.record_probe_failure(path, 'probe', {}, {})
            proof = json.loads(path.read_text(encoding='utf8'))
            self.assertEqual(proof['stateInspection'], 'TimeoutExpired')
            self.assertNotIn('state', proof)

    def test_startup_has_own_budget_and_wait_returns_container_exit(self):
        with patch.object(guard.subprocess, 'run', side_effect=[
                subprocess.CompletedProcess([], 0, b'probe\n', b''),
                subprocess.CompletedProcess([], 0, b'3\n', b'')]) as run:
            self.assertEqual(guard.run_offline_probe('probe'), 3)
        self.assertEqual(run.call_args_list[0].args[0], ['docker', 'start', 'probe'])
        self.assertEqual(run.call_args_list[0].kwargs['timeout'], 120)
        self.assertEqual(run.call_args_list[1].args[0], ['docker', 'wait', 'probe'])
        self.assertEqual(run.call_args_list[1].kwargs['timeout'], 45)

    def test_container_failure_is_not_replaced_with_docker_client_success(self):
        with patch.object(guard.subprocess, 'run', side_effect=[
                subprocess.CompletedProcess([], 0, b'probe', b''),
                subprocess.CompletedProcess([], 0, b'137\n', b'')]):
            self.assertEqual(guard.run_offline_probe('probe'), 137)

    def test_each_stage_timeout_is_sanitized_and_not_retried(self):
        for phase in ('start', 'wait'):
            results = [subprocess.TimeoutExpired('secret-command', 45, output=b'secret')]
            if phase == 'wait':
                results.insert(0, subprocess.CompletedProcess([], 0, b'probe', b''))
            with self.subTest(phase=phase), patch.object(guard.subprocess, 'run', side_effect=results) as run:
                with self.assertRaisesRegex(ValueError, phase + ' timed out') as error:
                    guard.run_offline_probe('probe')
                self.assertNotIn('secret', str(error.exception))
                self.assertEqual(run.call_count, len(results))

    def test_client_failure_and_invalid_wait_output_fail_closed(self):
        for output, code in ((b'', 0), (b'3\n0', 0), (b'not-an-exit', 0), (b'3', 1)):
            with self.subTest(output=output, code=code), patch.object(guard.subprocess, 'run', side_effect=[
                    subprocess.CompletedProcess([], 0, b'probe', b''),
                    subprocess.CompletedProcess([], code, output, b'private stderr')]):
                with self.assertRaises(ValueError) as error:
                    guard.run_offline_probe('probe')
                self.assertNotIn('private', str(error.exception))


if __name__ == '__main__':
    unittest.main()
