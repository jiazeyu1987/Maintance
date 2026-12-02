"""Bounded, sanitized evidence for an owned credential-free offline JVM probe."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time

OUTPUT_LIMIT = 65536  # Per stream; never retain an unbounded Docker/Java response.
DIAGNOSTIC_SECONDS = 20
STATE_FIELDS = ('Status', 'Running', 'ExitCode', 'OOMKilled', 'Pid', 'StartedAt', 'FinishedAt')
INSPECT_FORMAT = ('{"State":{' + ','.join('"'+key+'":{{json .State.'+key+'}}' for key in STATE_FIELDS)
                  + '},"Image":{{json .Image}},"Path":{{json .Path}}}')


def sanitize(value):
    """Discard sensitive lines and key blocks; never publish raw command output."""
    value = re.sub(r'-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?(?:-----END [^-]*PRIVATE KEY-----|\Z)',
                   '[REDACTED KEY]', str(value))
    sensitive = re.compile(r'(?i)password|passwd|pwd\s*[=:]|authorization|bearer\s|token\s*[=:"\s]|'
                           r'secret|jdbc:|connectionstring|api[_-]?key|cookie\s*:')
    lines = []
    for line in value.splitlines():
        if sensitive.search(line):
            lines.append('[REDACTED SENSITIVE LINE]')
        else:
            lines.append(re.sub(r'\b[a-zA-Z][a-zA-Z0-9+.-]*://\S+', '[REDACTED URL]', line))
    return '\n'.join(lines)


def capture(command, timeout):
    """Drain both pipes with fixed memory; stop only this diagnostic client on limits."""
    began = time.monotonic()
    buffers = [bytearray(), bytearray()]
    overflow = threading.Event()
    read_errors = []
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   stdin=subprocess.DEVNULL)
    except OSError as error:
        return dict(status='unavailable', errorType=type(error).__name__, stdout='', stderr='')

    def read(pipe, buffer):
        try:
            while True:
                block = pipe.read(4096)
                if not block:
                    break
                remaining = OUTPUT_LIMIT-len(buffer)
                buffer.extend(block[:remaining])
                if len(block) > remaining:
                    overflow.set()
        except OSError as error:
            read_errors.append(type(error).__name__)
        finally:
            pipe.close()

    readers = [threading.Thread(target=read, args=(pipe, buffer), daemon=True)
               for pipe, buffer in zip((process.stdout, process.stderr), buffers)]
    for reader in readers:
        reader.start()
    status = None
    while process.poll() is None:
        if overflow.is_set():
            status = 'output_limit'
            break
        if time.monotonic()-began >= timeout:
            status = 'timeout'
            break
        time.sleep(.02)
    if process.poll() is None:
        process.kill()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        status = 'client_cleanup_timeout'
    for reader in readers:
        reader.join(timeout=.5)
    if any(reader.is_alive() for reader in readers):
        status = 'pipe_close_timeout'
    elif read_errors:
        status = 'pipe_read_error'
    elif overflow.is_set() and status != 'timeout':
        status = 'output_limit'
    result = dict(status=status or ('passed' if process.returncode == 0 else 'failed'),
                  returnCode=process.returncode, elapsedSeconds=round(time.monotonic()-began, 3),
                  truncated=overflow.is_set())
    for key, buffer in zip(('stdout', 'stderr'), buffers):
        result[key] = sanitize(bytes(buffer).decode('utf-8', errors='replace'))[:OUTPUT_LIMIT]
    return result


class ProbeEvidence:
    def __init__(self, path, probe, binding):
        self.path = Path(path)
        self.began = time.monotonic()
        self.data = dict(schemaVersion='offline-probe-diagnostics/v1', container=probe,
                         binding=binding, events=[], collection={})

    def persist(self):
        temporary = self.path.with_suffix('.json.tmp')
        # Same directory as job evidence; no application environment/configuration is recorded.
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(self.data, stream, ensure_ascii=False, indent=2)
            stream.flush()
        os.replace(temporary, self.path)

    def event(self, phase, status, **details):
        self.data['events'].append(dict(phase=phase, status=status,
            atUtc=datetime.now(timezone.utc).isoformat(),
            elapsedSeconds=round(time.monotonic()-self.began, 3), **details))
        self.persist()

    def command_output(self, phase, result):
        streams = {}
        for key in ('stdout', 'stderr'):
            value = getattr(result, key, None) or b''
            if isinstance(value, bytes):
                value = value[:OUTPUT_LIMIT].decode('utf-8', errors='replace')
            streams[key] = sanitize(value[:OUTPUT_LIMIT])[:OUTPUT_LIMIT]
        streams['returnCode'] = getattr(result, 'returncode', None)
        self.data.setdefault('commands', {})[phase] = streams
        # The next event persists this alongside the matching phase result.

    def collect(self, name, command, deadline):
        remaining = deadline-time.monotonic()
        result = capture(command, min(5, remaining)) if remaining > 0 else {'status':'budget_exhausted'}
        self.data['collection'][name] = result
        self.persist()
        return result

    def state(self, name, deadline):
        result = self.collect(name, ['docker', 'inspect', '--format', INSPECT_FORMAT,
                                    self.data['container']], deadline)
        if result['status'] != 'passed':
            return None
        try:
            value = json.loads(result['stdout'])
            state = value['State']
            if not isinstance(state, dict):
                raise ValueError('Invalid state')
            safe = {key: state[key] for key in STATE_FIELDS if key in state}
            # Only these fields survive; Error, Config, Env, and Args are excluded.
            result.pop('stdout', None)
            result['state'] = safe
            result['imageMatches'] = value.get('Image') == self.data['binding'].get('imageId')
            result['javaEntrypoint'] = value.get('Path') in ('java', '/usr/bin/java', '/opt/java/openjdk/bin/java')
            self.persist()
            return result
        except (ValueError, KeyError, TypeError):
            result.pop('stdout', None)
            result['status'] = 'invalid_state'
            self.persist()
            return None

    def failure(self, error, trace):
        self.data['failure'] = dict(type=type(error).__name__, message=sanitize(str(error)))
        self.data['trace'] = dict(trace)
        self.event(trace.get('phase', 'probe'), 'failed')
        deadline = time.monotonic()+DIAGNOSTIC_SECONDS
        state = self.state('stateBefore', deadline)
        # Only the exact owned image and direct Java entrypoint may receive this diagnostic signal.
        if state and state['imageMatches'] and state['javaEntrypoint'] and state['state'].get('Running'):
            signal = self.collect('threadSignal', ['docker', 'kill', '--signal=QUIT', self.data['container']], deadline)
            if signal['status'] == 'passed':
                time.sleep(min(1, max(0, deadline-time.monotonic())))
        else:
            self.data['collection']['threadSignal'] = {'status':'not_running_bound_java'}
        logs = self.collect('programOutput', ['docker', 'logs', '--timestamps', '--tail', '400',
                                              self.data['container']], deadline)
        logs['threadDumpObserved'] = 'Full thread dump' in logs.get('stdout', '')+logs.get('stderr', '')
        self.state('stateAfter', deadline)
        self.persist()
