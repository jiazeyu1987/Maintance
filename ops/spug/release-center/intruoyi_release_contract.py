"""Stable source and package identity contracts for one-click IntRuoyi release."""
import datetime as dt
import re
from pathlib import Path

from executor import require, stamp


TAG_PATTERN = re.compile(r'\d{4}(?:-\d{2}){5}')
REMOTE_PATTERN = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')
COMMIT_PATTERN = re.compile(r'[a-f0-9]{40}')
SHA_PATTERN = re.compile(r'[a-f0-9]{64}')


def synchronize_approved_source(executor, commit):
    """Fetch only the approved full object id from a server-owned remote name."""
    require(isinstance(commit, str) and COMMIT_PATTERN.fullmatch(commit),
            'Exact approved full Git commit required')
    remote = executor.c.get('sourceRemote')
    require(isinstance(remote, str) and REMOTE_PATTERN.fullmatch(remote),
            'Approved source remote is not configured')
    repo = executor.c['repo']
    try:
        before_head = executor.run(['git', '-C', repo, 'rev-parse', 'HEAD']).decode('utf-8').strip()
        before_branch = executor.run(['git', '-C', repo, 'rev-parse', '--symbolic-full-name', 'HEAD']).decode('utf-8').strip()
        remote_url = executor.run(['git', '-C', repo, 'remote', 'get-url', remote]).decode('utf-8').strip()
        require(bool(remote_url), 'Approved source remote is unavailable')
        executor.run(['git', '-C', repo, 'fetch', '--no-tags', remote, commit])
        resolved = executor.run(['git', '-C', repo, 'rev-parse', commit + '^{commit}']).decode('utf-8').strip()
        executor.run(['git', '-C', repo, 'cat-file', '-e', commit + '^{commit}'])
        after_head = executor.run(['git', '-C', repo, 'rev-parse', 'HEAD']).decode('utf-8').strip()
        after_branch = executor.run(['git', '-C', repo, 'rev-parse', '--symbolic-full-name', 'HEAD']).decode('utf-8').strip()
    except Exception as error:
        if isinstance(error, ValueError) and str(error) == 'APPROVED_SOURCE_COMMIT_MISMATCH':
            raise
        raise ValueError('APPROVED_SOURCE_FETCH_FAILED') from None
    require(resolved == commit, 'APPROVED_SOURCE_COMMIT_MISMATCH')
    require(before_head == after_head and before_branch == after_branch,
            'Approved source synchronization changed checkout HEAD')
    return dict(remote=remote, commit=commit, headPreserved=True)


def synchronize_before_preparation(executor, job, continue_callable):
    """Sync the approved source and reserve its tag before entering test preparation."""
    if job['payload'].get('synchronizeApprovedSource') is True:
        record = dict(status='running', commit=job['payload'].get('commit'),
                      sourceRemote=executor.c.get('sourceRemote'))
        with executor.lock:
            job['sourceSync'] = record
            job['currentStep'] = 'synchronize-approved-source'
            executor.save()
        try:
            proof = synchronize_approved_source(executor, job['payload'].get('commit'))
        except Exception:
            with executor.lock:
                record.update(status='failed', errorCode='APPROVED_SOURCE_SYNC_FAILED')
                executor.save()
            raise
        with executor.lock:
            record.update(status='passed', headPreserved=proof['headPreserved'])
            job['currentStep'] = 'approved-source-synchronized'
            executor.save()
    if not job.get('releaseTag'):
        allocate_release_tag(executor, job)
    return continue_callable(executor, job)


def _occupied(executor, tag):
    if any(job.get('releaseTag') == tag for job in executor.state.get('jobs', [])):
        return True
    if any(package.get('releaseTag') == tag for package in executor.state.get('packages', [])):
        return True
    package_root = Path(executor.root) / 'packages' / tag
    worktree_root = Path(executor.c['buildWorktreeRoot']) / tag
    return package_root.exists() or worktree_root.exists()


def allocate_release_tag(executor, job):
    """Reserve a unique legacy-format second-level tag before filesystem work."""
    first = stamp()
    require(TAG_PATTERN.fullmatch(first) is not None, 'Executor generated an invalid release tag')
    cursor = dt.datetime.strptime(first, '%Y-%m-%d-%H-%M-%S')
    with executor.lock:
        requested = job.get('releaseTag')
        reservation = job.get('releaseTagReservation')
        if reservation is not None:
            require(isinstance(reservation, dict)
                    and reservation.get('jobId') == job.get('id')
                    and reservation.get('releaseTag') == requested,
                    'Persisted release tag reservation owner differs')
            require(TAG_PATTERN.fullmatch(requested or '') is not None
                    and not _occupied_except_job(executor, requested, job.get('id'), include_package_root=False),
                    'Persisted release tag reservation is no longer unique')
            package_root = Path(executor.root) / 'packages' / requested
            require(package_root.is_dir(), 'Persisted release tag reservation directory is missing')
            return requested
        if requested:
            require(TAG_PATTERN.fullmatch(requested) is not None, 'Reserved release tag has invalid format')
            tag = requested
            require(not _occupied_except_job(executor, tag, job.get('id')),
                    'Reserved release tag is already owned')
        else:
            tag = first
            while _occupied(executor, tag):
                cursor += dt.timedelta(seconds=1)
                tag = cursor.strftime('%Y-%m-%d-%H-%M-%S')
        job['releaseTag'] = tag
        job['releaseTagReservation'] = dict(jobId=job.get('id'), releaseTag=tag)
        executor.save()
        matches = [row for row in executor.state.get('jobs', [])
                   if row.get('releaseTag') == tag]
        require(len(matches) == 1 and matches[0].get('id') == job.get('id')
                and not _occupied_except_job(executor, tag, job.get('id')),
                'Release tag uniqueness could not be persisted')
        package_root = Path(executor.root) / 'packages' / tag
        package_root.parent.mkdir(parents=True, exist_ok=True)
        package_root.mkdir(exist_ok=False)
        require(not _occupied_except_job(executor, tag, job.get('id'), include_package_root=False),
                'Release tag uniqueness changed during reservation')
        return tag


def _occupied_except_job(executor, tag, job_id, *, include_package_root=True):
    if any(package.get('releaseTag') == tag for package in executor.state.get('packages', [])):
        return True
    if any(row.get('releaseTag') == tag and row.get('id') != job_id
           for row in executor.state.get('jobs', [])):
        return True
    return (include_package_root and (Path(executor.root) / 'packages' / tag).exists()) \
        or Path(executor.c['buildWorktreeRoot'], tag).exists()
