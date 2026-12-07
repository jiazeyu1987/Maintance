"""Durable deletion receipt; Windows job membership includes all Git descendants."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix+'.tmp')
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False)
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def windows_job():
    if os.name != 'nt':
        return None
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                wintypes.DWORD, ctypes.c_void_p]
    handle = kernel.CreateJobObjectW(None, None)
    if not handle or not kernel.AssignProcessToJobObject(handle, kernel.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    class Accounting(ctypes.Structure):
        _fields_ = [('totalUser', ctypes.c_longlong), ('totalKernel', ctypes.c_longlong),
                    ('periodUser', ctypes.c_longlong), ('periodKernel', ctypes.c_longlong),
                    ('faults', wintypes.DWORD), ('total', wintypes.DWORD),
                    ('active', wintypes.DWORD), ('terminated', wintypes.DWORD)]
    def wait():
        while True:
            info = Accounting()
            if not kernel.QueryInformationJobObject(handle, 1, ctypes.byref(info), ctypes.sizeof(info), None):
                raise ctypes.WinError(ctypes.get_last_error())
            if info.active == 1:
                return
            time.sleep(.1)
    return wait


def main(request_path):
    request_path = Path(request_path)
    request = json.loads(request_path.read_text('utf-8'))
    receipt = request_path.with_suffix('.result.json')
    permit = request_path.with_suffix('.permit.json')
    deadline = time.monotonic()+60
    while not permit.exists():
        if time.monotonic() >= deadline:
            return 2  # No permission means no deletion, including after persistence failure.
        time.sleep(.05)
    if json.loads(permit.read_text('utf-8')) != {'token':request['token']}:
        return 3
    result = dict(request)
    try:
        wait_descendants = windows_job()
        # Non-Windows workers fail closed until an equivalent descendant barrier exists.
        if wait_descendants is None:
            raise RuntimeError('Durable cleanup worker requires Windows job containment')
        with request_path.with_suffix('.git.log').open('xb') as output:
            process = subprocess.Popen(['git', '-c', 'core.longpaths=true', '-C', request['repo'],
                                        'worktree', 'remove', '--force', request['path']],
                                       stdout=output, stderr=subprocess.STDOUT)
            result['gitRemovalExitCode'] = process.wait()
        wait_descendants()
        result['status'] = 'exited'
    except Exception as error:
        result.update(status='blocked', reason=type(error).__name__+': '+str(error))
    atomic_json(receipt, result)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
