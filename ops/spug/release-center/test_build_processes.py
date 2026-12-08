"""Real local process ownership contracts; no remote/build acceptance claim."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest

from parallel_test_build import TestPreparation


class BuildProcessTests(unittest.TestCase):
    def child_command(self, root):
        heartbeat = root/'heartbeat'
        child = "import time;from pathlib import Path;p=Path("+repr(str(heartbeat))+");\nwhile True:p.write_text(str(time.time()));time.sleep(.05)"
        parent = 'import subprocess,sys,time;subprocess.Popen([sys.executable,"-B","-c",'+repr(child)+']);time.sleep(60)'
        return [sys.executable, '-B', '-c', parent], heartbeat

    def assert_stopped(self, heartbeat):
        before = heartbeat.read_bytes()
        time.sleep(.25)
        self.assertEqual(heartbeat.read_bytes(), before, 'descendant kept running after owner returned')

    def test_timeout_terminates_real_descendant(self):
        from build_processes import run_build_command
        with tempfile.TemporaryDirectory() as directory:
            args, heartbeat = self.child_command(Path(directory))
            with self.assertRaises(subprocess.TimeoutExpired):
                run_build_command(SimpleNamespace(password='secret'), args, timeout=1)
            self.assert_stopped(heartbeat)

    def test_caller_logging_failure_terminates_real_descendant(self):
        from build_processes import managed_build_process
        with tempfile.TemporaryDirectory() as directory:
            args, heartbeat = self.child_command(Path(directory))
            with self.assertRaisesRegex(OSError, 'durability unavailable'):
                with managed_build_process(args) as process:
                    deadline = time.monotonic()+5
                    while not heartbeat.exists() and time.monotonic()<deadline:
                        time.sleep(.02)
                    self.assertTrue(heartbeat.exists())
                    raise OSError('durability unavailable')
            self.assert_stopped(heartbeat)
            self.assertIsNotNone(process.poll())

    def test_command_output_input_environment_and_failure(self):
        from build_processes import run_build_command
        ex = SimpleNamespace(password='secret')
        result = run_build_command(ex, [sys.executable, '-B', '-c', 'import os,sys;sys.stdout.buffer.write(sys.stdin.buffer.read()+os.environ["BUILD_TEST_VALUE"].encode())'],
                                   data=b'input-', env=dict(os.environ, BUILD_TEST_VALUE='value'))
        self.assertEqual(result, b'input-value')
        with self.assertRaisesRegex(RuntimeError, r'\[REDACTED\]') as caught:
            run_build_command(ex, [sys.executable, '-B', '-c', 'import sys;print("secret");sys.exit(7)'])
        self.assertNotIn('secret', str(caught.exception))

    def test_service_uses_registered_python_not_service_host(self):
        from build_processes import run_build_command
        from unittest.mock import patch
        ex = SimpleNamespace(c={'executionMode':'windows-service', 'pythonExecutable':sys.executable})
        command = [sys.executable, '-B', '-c', 'print("service-python")']
        with patch('build_processes.sys.executable', 'pythonservice.exe'):
            self.assertEqual(run_build_command(ex, command).strip(), b'service-python')

    @unittest.skipUnless(os.name == 'nt', 'Windows nested service Job Object')
    def test_nested_job_supports_service_owned_process(self):
        from build_processes import run_build_command
        code = ('from types import SimpleNamespace;import sys;'
                'from build_processes import run_build_command;'
                'sys.stdout.buffer.write(run_build_command(SimpleNamespace(), '
                '[sys.executable,"-B","-c","print(123)"]))')
        result = run_build_command(SimpleNamespace(), [sys.executable, '-B', '-c', code],
                                   cwd=Path(__file__).parent)
        self.assertEqual(result.strip(), b'123')

    @unittest.skipUnless(os.name == 'nt', 'Windows pnpm command lifecycle')
    def test_install_log_failure_closes_real_descendants_and_passes_environment(self):
        from intruoyi_build import install_frontend
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args, heartbeat = self.child_command(root)
            script = root/'installer.py'
            script.write_text('import subprocess,time,os\nfrom pathlib import Path\n'
                              'subprocess.Popen('+repr(args)+')\n'
                              'while not Path('+repr(str(heartbeat))+').exists():time.sleep(.02)\n'
                              'assert os.environ["BUILD_INSTALL_TEST"] == "inherited"\n'
                              'print("Progress: resolved 1, reused 1, downloaded 0, added 1")\n', encoding='utf-8')
            command = root/'install.cmd'
            command.write_text('@"'+sys.executable+'" -B "'+str(script)+'"\r\n', encoding='utf-8')
            def log(job, message):
                if message.startswith('Frontend dependencies:'):
                    raise OSError('log persistence failed')
            ex = SimpleNamespace(root=root, log=log)
            with self.assertRaisesRegex(OSError, 'log persistence failed'):
                install_frontend(ex, {'id':'JOB-owned-install'}, str(command), root,
                                 env=dict(os.environ, BUILD_INSTALL_TEST='inherited'))
            self.assert_stopped(heartbeat)

    def test_finish_joins_even_when_persistence_fails(self):
        released, done = threading.Event(), threading.Event()
        def work():
            released.wait(3)
            done.set()
        job = dict(testPreparation={})
        ex = SimpleNamespace(lock=threading.RLock(), save=lambda: (_ for _ in ()).throw(OSError('state unavailable')))
        preparation = TestPreparation(ex, job)
        preparation.worker = threading.Thread(target=work)
        preparation.worker.start()
        timer = threading.Timer(.15, released.set)
        timer.start()
        try:
            with self.assertRaisesRegex(OSError, 'state unavailable'):
                preparation.finish(None)
            self.assertTrue(done.is_set(), 'finish returned before its remote owner joined')
        finally:
            released.set()
            preparation.worker.join(3)
            timer.join()

    def test_base_exception_still_finishes_test_preparation(self):
        from parallel_test_build import build_with_preparation
        from unittest.mock import patch
        ex, job = SimpleNamespace(), {'payload':{'prepareTest':True}}
        error = SystemExit('build interrupted')
        with patch('parallel_test_build.TestPreparation') as factory:
            factory.return_value.finish.side_effect = lambda failure: (_ for _ in ()).throw(failure)
            def build(*args, **kwargs):
                raise error
            with self.assertRaises(SystemExit):
                build_with_preparation(ex, job, build)
            factory.return_value.finish.assert_called_once_with(error)


if __name__ == '__main__':
    unittest.main()
