"""Build-only process ownership: descendants end before a build stage returns."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def build_python(config):
    if config.get('executionMode') == 'windows-service':
        executable = config.get('pythonExecutable')
        if not (isinstance(executable, str) and Path(executable).is_file()
                and Path(executable).name.lower() == 'python.exe'):
            raise ValueError('Windows service requires an explicit pythonExecutable pointing to python.exe; pythonservice.exe cannot run build scripts')
        return executable
    return sys.executable


class _WindowsJob:
    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes = ctypes
        class BasicLimits(ctypes.Structure):
            _fields_ = [('processTime', ctypes.c_int64), ('jobTime', ctypes.c_int64),
                        ('flags', wintypes.DWORD), ('minWorkingSet', ctypes.c_size_t),
                        ('maxWorkingSet', ctypes.c_size_t), ('activeLimit', wintypes.DWORD),
                        ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD),
                        ('scheduling', wintypes.DWORD)]
        class ExtendedLimits(ctypes.Structure):
            _fields_ = [('basic', BasicLimits), ('io', ctypes.c_uint64 * 6),
                        ('processMemory', ctypes.c_size_t), ('jobMemory', ctypes.c_size_t),
                        ('peakProcessMemory', ctypes.c_size_t), ('peakJobMemory', ctypes.c_size_t)]
        class Accounting(ctypes.Structure):
            _fields_ = [('times', ctypes.c_int64 * 4), ('pageFaults', wintypes.DWORD),
                        ('total', wintypes.DWORD), ('active', wintypes.DWORD),
                        ('terminated', wintypes.DWORD)]
        self.Accounting = Accounting
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        for name, result, args in (
            ('CreateJobObjectW', wintypes.HANDLE, [ctypes.c_void_p, wintypes.LPCWSTR]),
            ('SetInformationJobObject', wintypes.BOOL, [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]),
            ('AssignProcessToJobObject', wintypes.BOOL, [wintypes.HANDLE, wintypes.HANDLE]),
            ('TerminateJobObject', wintypes.BOOL, [wintypes.HANDLE, wintypes.UINT]),
            ('QueryInformationJobObject', wintypes.BOOL, [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]),
            ('CloseHandle', wintypes.BOOL, [wintypes.HANDLE])):
            method = getattr(self.kernel, name)
            method.restype, method.argtypes = result, args
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.kernel.CloseHandle(self.handle)
            raise error

    def assign(self, process):
        if not self.kernel.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise self.ctypes.WinError(self.ctypes.get_last_error())

    def close(self):
        try:
            if not self.kernel.TerminateJobObject(self.handle, 1):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
            deadline = time.monotonic()+15
            while True:
                info = self.Accounting()
                if not self.kernel.QueryInformationJobObject(self.handle, 1, self.ctypes.byref(info), self.ctypes.sizeof(info), None):
                    raise self.ctypes.WinError(self.ctypes.get_last_error())
                if info.active == 0:
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError('Build process descendants did not terminate')
                time.sleep(.02)
        finally:
            self.kernel.CloseHandle(self.handle)


def _terminate_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    process.wait(timeout=15)
    deadline = time.monotonic()+15
    while True:
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        if time.monotonic() >= deadline:
            raise TimeoutError('Build process group termination could not be confirmed')
        time.sleep(.02)


@contextmanager
def managed_build_process(args, *, data=None, cwd=None, env=None, python=None,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE):
    """A supervisor cannot launch the command until its process group is owned.

    This handshake avoids the race in assigning an already-running cmd.exe to a
    Windows Job Object. Closing the owner kills even detached cmd/Java/Node children.
    """
    owner = _WindowsJob() if os.name == 'nt' else None
    process = None
    try:
        process = subprocess.Popen([python or sys.executable, '-B', str(Path(__file__).resolve()), '--worker'],
                                   stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                                   cwd=cwd, env=env, start_new_session=os.name != 'nt')
        if owner:
            owner.assign(process)
        payload = dict(args=[os.fspath(arg) for arg in args],
                       data=base64.b64encode(data).decode('ascii') if data is not None else None)
        process.stdin.write(json.dumps(payload, ensure_ascii=True).encode('ascii')+b'\n')
        process.stdin.close()
        process.stdin = None
        yield process
    finally:
        try:
            if owner:
                owner.close()
            elif process:
                _terminate_process_group(process)
        finally:
            if process:
                if process.poll() is None:
                    process.kill()  # Also covers assignment failure before child activation.
                process.wait(timeout=15)
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream is not None:
                        stream.close()


def run_build_command(executor, args, data=None, cwd=None, timeout=900, env=None):
    with managed_build_process(args, data=data, cwd=cwd, env=env,
                               python=build_python(getattr(executor, 'c', {}))) as process:
        output, error = process.communicate(timeout=timeout)
        if process.returncode:
            detail = (output+error).decode('utf-8', errors='replace')
            password = getattr(executor, 'password', None)
            if password:
                detail = detail.replace(password, '[REDACTED]')
            raise RuntimeError(f'{Path(args[0]).name} build command failed ({process.returncode}): {detail[-2500:]}')
        return output


def _worker():
    payload = json.loads(sys.stdin.buffer.readline())
    data = base64.b64decode(payload['data']) if payload['data'] is not None else None
    process = subprocess.Popen(payload['args'], stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL)
    process.communicate(input=data)
    return process.returncode


if __name__ == '__main__':
    if sys.argv[1:] != ['--worker']:
        raise SystemExit('Build supervisor must be launched by its owner')
    raise SystemExit(_worker())
