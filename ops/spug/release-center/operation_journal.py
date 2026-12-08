"""Remote receipts for one submitted operation. Never re-execute on reconnect."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from datetime import datetime, timezone


def require(value, message):
    if not value:
        raise ValueError(message)


def process_identity(pid):
    # Linux proc start ticks distinguish PID reuse. Missing proc means exited;
    # unreadable proc is an error, not proof that a worker stopped.
    path = Path('/proc') / str(pid) / 'stat'
    try:
        raw = path.read_text()
    except FileNotFoundError:
        return None
    return raw[raw.rfind(')') + 2:].split()[19]


def location(profile, operation_id):
    require(re.fullmatch(r'OP-[a-f0-9]{20}', operation_id or ''), 'Invalid operation identity')
    root = Path(profile['stagingRoot'])
    require(root.is_absolute() and '..' not in root.parts, 'Explicit staging root required')
    return root / '.operations' / (operation_id + '.json')


def write(path, value):
    temporary = path.with_suffix('.new')
    with temporary.open('w', encoding='utf-8') as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, ensure_ascii=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def inspect(profile, operation_id, job_id):
    path = location(profile, operation_id)
    if not path.exists():
        return dict(operationId=operation_id, jobId=job_id, status='unknown', worker='unknown')
    value = json.loads(path.read_text('utf-8'))
    require(value['operationId'] == operation_id and value['jobId'] == job_id,
            'Remote receipt identity differs')
    value['worker'] = 'running' if process_identity(value['pid']) == value['processStart'] else 'stopped'
    return value


def read_test_preparation(root):
    """Read the durable fence under the caller's common operation lock."""
    root = Path(root)
    require(root.is_absolute() and '..' not in root.parts, 'Invalid preparation root')
    path = root / '.test-build-preparation.json'
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536,
            'Unsafe test preparation reservation')
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        require((before.st_dev, before.st_ino) == (opened.st_dev, opened.st_ino),
                'Test preparation reservation changed while opening')
        raw = stream.read(65537)
        after = os.fstat(stream.fileno())
    final = path.lstat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink, s.st_mode)
    # Windows Python path/descriptor ctime have different creation/change-time
    # semantics. Compare each channel with itself; Linux compares all four.
    ctime_stable = (before.st_ctime_ns == final.st_ctime_ns and opened.st_ctime_ns == after.st_ctime_ns
                    and (os.name == 'nt' or before.st_ctime_ns == opened.st_ctime_ns))
    require(len(raw) <= 65536 and ctime_stable
            and identity(before) == identity(opened) == identity(after) == identity(final),
            'Test preparation reservation changed while reading')
    try:
        value = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeError) as error:
        raise ValueError('Invalid test preparation reservation') from error
    require(isinstance(value, dict) and value.get('schemaVersion') == 'TestBuildPreparationReservation/v1'
            and value.get('status') in ('preparing','prepared','deploying','released','aborted','recovery-required'),
            'Invalid test preparation reservation contract')
    binding = value.get('preparation')
    require(isinstance(binding, dict) and binding.get('version') == 'TestBuildPreparation/v1'
            and re.fullmatch(r'JOB-[a-f0-9]{10}', binding.get('buildJobId', ''))
            and re.fullmatch(r'\d{4}(-\d{2}){5}', binding.get('releaseTag', ''))
            and re.fullmatch(r'[a-f0-9]{40}', binding.get('gitCommit', '')),
            'Invalid test preparation identity')
    for key in ('deploymentJobId','cancelledDeploymentJobId'):
        if value.get(key) is not None:
            require(isinstance(value[key],str) and re.fullmatch(r'JOB-[a-f0-9]{10}', value[key]),
                    'Invalid preparation deployment owner')
    return value


def require_no_test_preparation(root):
    reservation = read_test_preparation(root)
    require(reservation is None or reservation['status'] in ('released','aborted'),
            'Active test preparation prevents automatic service restart')


def guard_test_preparation(payload):
    profile = payload['profile']
    staging = Path(profile['stagingRoot'])
    common = Path(profile.get('operationLockRoot', staging))
    require(staging == common or common in staging.parents, 'Invalid preparation lock root')
    reservation = read_test_preparation(common)
    if reservation is None or reservation['status'] in ('released','aborted'):
        return
    action = payload['action']
    # These operations cannot reopen containers or change database state.
    if action in ('observe','inspect-operation','read-versions','read-database'):
        return
    direct = payload.get('preparation')
    manifest = payload.get('manifest', {}).get('testPreparation')
    require(direct is None or manifest is None or direct == manifest, 'Conflicting test preparation bindings')
    binding = direct if direct is not None else manifest
    require(profile.get('environment') == 'test' and binding == reservation['preparation'],
            'Active test preparation belongs to another operation')
    job = payload.get('workflowJobId')
    require(isinstance(job,str) and re.fullmatch(r'JOB-[a-f0-9]{10}',job), 'Preparation workflow owner required')
    original = reservation['preparation']['buildJobId']
    deployed = reservation.get('deploymentJobId')
    if action == 'prepare-test-build':
        require(job == original and not deployed, 'Test preparation requires original build owner')
    elif action == 'abort-test-preparation':
        # Remote abort additionally proves an unconsumed/moving-only binding,
        # reverses its exact moves, and refuses bound data or migration effects.
        cancel_owner = deployed or reservation.get('cancelledDeploymentJobId')
        require((cancel_owner and payload.get('originalJobId') == cancel_owner)
                or (not cancel_owner and (job == original or payload.get('originalJobId') == original
                                          or payload.get('originalBuildJobId') == original)),
                'Test preparation cancellation owner differs')
    elif action in ('inspect-release-recovery','recover-release','accept-recovery','resume-test-deployment-tail'):
        require(deployed and payload.get('originalJobId') == deployed,
                'Test preparation recovery requires original deployment owner')
    elif action in ('stage-directory','verify-stage','preflight','deploy','verify-test-preparation',
                    'dependencies','prerequisite-resources','acceptance-check'):
        require(not deployed or job == deployed, 'Test preparation deployment owner differs')
        require(reservation['status'] in ('prepared','deploying'), 'Test preparation is not ready')
    else:
        raise ValueError('Active test preparation blocks this operation')


def execute(payload, dispatch):
    import fcntl
    operation_id = payload['operationId']
    path = location(payload['profile'], operation_id)
    require(re.fullmatch(r'JOB-[a-f0-9]{10}', payload.get('workflowJobId', '')), 'Workflow task required')
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    binding = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    # Every journalled operation shares this lock, including automatic cleanup.
    # A second controller cannot deploy while retired payloads are being removed.
    from artifact_files import safe_file
    staging = Path(payload['profile']['stagingRoot'])
    common = Path(payload['profile'].get('operationLockRoot', staging))
    require(staging == common or common in staging.parents, 'Operation lock root differs from registered staging')
    mutation_path = safe_file(common, 'runtime-operation.lock')
    with path.with_suffix('.lock').open('a') as lock, mutation_path.open('a') as mutation_lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(mutation_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        guard_test_preparation(payload)
        if path.exists():
            previous = json.loads(path.read_text('utf-8'))
            require(previous['binding'] == binding, 'Operation payload identity differs')
            # A read-only inspection, not another POST, decides what to do next.
            raise ValueError('Operation already recorded; inspect original task instead of replaying it')
        value = dict(operationId=operation_id, jobId=payload['workflowJobId'], action=payload['action'],
                     binding=binding, status='running', pid=os.getpid(), processStart=process_identity(os.getpid()),
                     startedAt=datetime.now(timezone.utc).isoformat())
        require(value['processStart'], 'Cannot record worker start identity')
        write(path, value)
        try:
            result = dispatch(payload)
        except Exception as error:
            value.update(status='failed', errorType=type(error).__name__, finishedAt=datetime.now(timezone.utc).isoformat())
            write(path, value)
            raise
        value.update(status='succeeded', result=result, finishedAt=datetime.now(timezone.utc).isoformat())
        write(path, value)
        return result
