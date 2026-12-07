"""Remove only an unchanged, detached, registered build checkout owned by a job."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid

import psutil

from executor import require
from cleanup_worker import atomic_json

_workers = {}


class CleanupPending(RuntimeError):
    """Deletion is still owned by a durable worker; retry only observes it."""


def _start_removal(repo, target, root, commit, proof, checkpoint):
    operations = root/'.cleanup-operations'
    if operations.exists():
        require(not _linked(operations), 'Cleanup operation directory link must be preserved')
    operations.mkdir(exist_ok=True)
    token = uuid.uuid4().hex
    request_path = operations/(token+'.json')
    request = dict(token=token, repo=str(Path(repo).resolve()), path=str(target), commit=commit)
    # Cross-process exclusion also covers the interval before Git becomes a consumer.
    claim_path = operations/(hashlib.sha256(str(target).casefold().encode('utf-8')).hexdigest()+'.claim.json')
    try:
        with claim_path.open('x', encoding='utf-8') as claim:
            json.dump(request, claim)
            claim.flush(); os.fsync(claim.fileno())
    except FileExistsError:
        raise ValueError('Checkout already has a cleanup operation; resume its saved proof') from None
    atomic_json(request_path, request)
    proof.update(status='pending', removalOperation=dict(request, requestFile=str(request_path)))
    checkpoint(proof)  # Durable launch intent before any subprocess exists.
    process = subprocess.Popen([sys.executable, '-X', 'utf8', '-B',
        str(Path(__file__).with_name('cleanup_worker.py')), str(request_path)],
        cwd=str(root), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    _workers[token] = process
    identity = psutil.Process(process.pid)
    proof['removalOperation'].update(pid=process.pid, createTime=identity.create_time())
    checkpoint(proof)
    atomic_json(request_path.with_suffix('.permit.json'), {'token':token})
    return proof


def _observe_removal(operation, repo, target, root, commit, wait_seconds):
    request_path = Path(operation.get('requestFile', ''))
    require(request_path.parent == root/'.cleanup-operations' and not _linked(request_path.parent)
            and request_path.name == operation.get('token','')+'.json', 'Invalid cleanup operation path')
    expected = dict(token=operation['token'], repo=str(Path(repo).resolve()), path=str(target), commit=commit)
    require(all(operation.get(key) == value for key, value in expected.items()) and
            json.loads(request_path.read_text('utf-8')) == expected, 'Cleanup operation ownership differs')
    deadline = time.monotonic()+wait_seconds
    while True:
        receipt = request_path.with_suffix('.result.json')
        if receipt.exists():
            result = json.loads(receipt.read_text('utf-8'))
            require(all(result.get(key) == value for key, value in expected.items()), 'Cleanup receipt ownership differs')
            require(result.get('status') == 'exited', 'Cleanup worker blocked; inspect operation receipt')
            worker = _workers.pop(operation['token'], None)
            if worker is not None:
                worker.wait(timeout=10)
            return result['gitRemovalExitCode']
        require(operation.get('pid') and operation.get('createTime'),
                'Cleanup launch identity missing; inspect operation before retry')
        try:
            process = psutil.Process(operation['pid'])
            require(process.create_time() == operation['createTime'], 'Cleanup PID was reused; preserved')
        except psutil.NoSuchProcess:
            # A crash cannot certify that descendants have exited. Never start a second delete.
            require(not os.path.lexists(_long(target)) and _registration(repo, target) is None,
                    'Cleanup worker exited without receipt; residual preserved')
            return None
        if time.monotonic() >= deadline:
            raise CleanupPending('Owned checkout deletion still running; retry observes the same operation')
        time.sleep(min(.1, max(0, deadline-time.monotonic())))


def _git(repo, *args):
    result = subprocess.run(['git', '-c', 'core.longpaths=true', '-C', str(repo), *args],
                            capture_output=True, timeout=120)
    require(result.returncode == 0, 'Build worktree Git verification failed; checkout preserved')
    return result.stdout


def _long(path):
    text = str(Path(path).absolute())
    if os.name != 'nt' or text.startswith('\\\\?\\'):
        return text
    return '\\\\?\\UNC\\'+text[2:] if text.startswith('\\\\') else '\\\\?\\'+text


def _linked(path):
    attributes = os.lstat(path)
    return stat.S_ISLNK(attributes.st_mode) or bool(getattr(attributes, 'st_file_attributes', 0) & 0x400)


def _registration(repo, target):
    rows = _git(repo, 'worktree', 'list', '--porcelain', '-z').decode('utf-8').split('\0')
    records = []; current = {}
    for row in rows:
        if row.startswith('worktree '):
            if current: records.append(current)
            current = {'path':Path(row[9:]).resolve()}
        elif row.startswith('HEAD '): current['commit'] = row[5:]
        elif row == 'detached': current['detached'] = True
        elif row.startswith('branch '): current['branch'] = row[7:]
        elif row.startswith('locked'): current['locked'] = True
    if current: records.append(current)
    return next((r for r in records if r['path'] == target), None)


def _consumers(target):
    needle = str(target).replace('\\', '/').casefold()
    for process in psutil.process_iter(['pid']):
        try:
            cwd = process.cwd().replace('\\', '/').casefold().rstrip('/')
            args = process.cmdline()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        # The caller's cwd is checked too; deleting its own source is forbidden.
        if cwd == needle or cwd.startswith(needle+'/') or (process.pid != os.getpid() and any(
                needle in arg.replace('\\', '/').casefold() for arg in args)):
            raise ValueError('Build worktree still has a process consumer; checkout preserved')


def _generated_links(directory):
    """Git's Windows removal can traverse junctions even with longpaths enabled."""
    pending = [str(directory)]; links = []
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                attributes = entry.stat(follow_symlinks=False)
                linked = stat.S_ISLNK(attributes.st_mode) or bool(getattr(attributes,'st_file_attributes',0) & 0x400)
                if linked:
                    links.append((entry.path, bool(getattr(attributes,'st_file_attributes',0) & 0x10)))
                elif entry.is_dir(follow_symlinks=False):
                    pending.append(entry.path)
    return links


def _inspect(target, tree, allow_metadata):
    """Use scandir metadata once; every tracked file is still read and hashed.

    Windows directory enumeration supplies reparse attributes without a separate
    path lstat. os.walk discarded that information, doubling metadata work for
    tens of thousands of source files. Never traverse reparse points here.
    """
    count = 0; links = []
    pending = [(_long(target), '')]
    while pending:
        directory, relative = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                rel = relative+'/'+name if relative else name
                attributes = entry.stat(follow_symlinks=False)
                linked = stat.S_ISLNK(attributes.st_mode) or bool(getattr(attributes, 'st_file_attributes', 0) & 0x400)
                path = Path(entry.path)
                if stat.S_ISDIR(attributes.st_mode):
                    require(name != '.git', 'Embedded Git repository must be preserved')
                    generated = (rel in ('IntRuoyiFronted/node_modules', 'IntRuoyiFronted/dist',
                                        'IntRuoyiFronted/dist-prod', 'IntRuoyiFronted/dist-intruoyi-test', 'IntRuoyiFronted/.vite')
                                 or rel.startswith('IntRuoyiBackend/') and name == 'target')
                    require(not linked, 'Directory link must be preserved: '+rel)
                    if generated:
                        require(not any(p == rel or p.startswith(rel+'/') for p in tree), 'Tracked content in generated directory')
                        links.extend(_generated_links(path))
                    else:
                        pending.append((entry.path, rel))
                    continue
                if rel == '.git' and allow_metadata:
                    require(not linked and stat.S_ISREG(attributes.st_mode), 'Linked Git metadata must be preserved')
                    continue
                require(name != '.git' and not linked and stat.S_ISREG(attributes.st_mode),
                        'Linked file, special file or embedded Git metadata must be preserved')
                if rel in tree:
                    data = path.read_bytes()
                    def blob(value):
                        return hashlib.sha1(b'blob '+str(len(value)).encode()+b'\0'+value).hexdigest()
                    require(blob(data) == tree[rel] or blob(data.replace(b'\r\n', b'\n')) == tree[rel],
                            'Build worktree modified tracked source must be preserved: '+rel)
                    count += 1
                elif rel.startswith('IntRuoyiBackend/') and name == '.flattened-pom.xml':
                    continue
                else:
                    bytecode = re.fullmatch(r'((?:scripts|IntRuoyiBackend/script)(?:/[^/]+)*)/__pycache__/([^/]+)\.cpython-\d+\.pyc', rel)
                    allowed = False
                    if bytecode and bytecode[1]+'/'+bytecode[2]+'.py' in tree:
                        data = path.read_bytes()
                        allowed = len(data) >= 16 and data[:4] == importlib.util.MAGIC_NUMBER and int.from_bytes(data[4:8], 'little') in (0, 1, 3)
                    require(allowed, 'Unknown non-generated build file must be preserved: '+rel)
    return count, links


def cleanup_build_worktree(repo, worktree, build_root, commit, *, prior_proof=None, before_remove=None,
                           integration_branch=None, merged_into=None, wait_seconds=180):
    original = Path(worktree).absolute()
    root = Path(build_root).resolve(strict=True)
    exists = os.path.lexists(_long(original))
    require(original.parent.resolve() == root and original != root and (not exists or not _linked(original)),
            'Unsafe build worktree removal path')
    target = original.resolve()
    require(target != Path(repo).resolve() and not Path(repo).resolve().is_relative_to(target),
            'Source repository cannot be removed')
    resumed_exit = None
    operation = (prior_proof or {}).get('removalOperation')
    if operation:
        require(prior_proof.get('ownershipVerified') is True and prior_proof.get('commit') == commit
                and Path(prior_proof.get('path','')).resolve() == target, 'Cleanup ownership proof differs')
        resumed_exit = _observe_removal(operation, repo, target, root, commit, wait_seconds)
        exists = os.path.lexists(_long(target))
    registered = _registration(repo, target)
    if integration_branch is not None:
        owned_branch = registered.get('branch') if registered else (prior_proof or {}).get('branch')
        require(merged_into and owned_branch == 'refs/heads/'+integration_branch,
                'Integration worktree branch ownership differs; preserved')
        if not registered:
            require((prior_proof or {}).get('mergedInto') == merged_into,
                    'Integration merge proof differs; preserved')
        _git(repo, 'merge-base', '--is-ancestor', commit, merged_into)
    if registered:
        require((registered.get('detached') or integration_branch is not None) and not registered.get('locked')
                and registered.get('commit') == commit, 'Build worktree registration or commit differs; preserved')
        require(exists, 'Registered build worktree is missing; inspect it before removal')
        require(_git(target, 'rev-parse', 'HEAD').decode().strip() == commit, 'Build worktree commit changed')
        require(not _git(target, 'status', '--porcelain', '-z', '--untracked-files=all').strip(),
                'Build worktree is dirty; modified/untracked files preserved')
    else:
        require(isinstance(prior_proof, dict) and prior_proof.get('ownershipVerified') is True
                and prior_proof.get('commit') == commit and Path(prior_proof.get('path','')).resolve() == target,
                'Missing build worktree registration and no prior ownership proof; preserved')
    tree = {}
    for row in _git(repo, 'ls-tree', '-r', '-z', commit).split(b'\0'):
        if row:
            identity, name = row.split(b'\t', 1)
            mode, kind, oid = identity.split()
            require(kind == b'blob' and mode in (b'100644', b'100755'), 'Special tracked entries must be preserved')
            tree[name.decode('utf-8')] = oid.decode()
    _consumers(target)
    verified, links = _inspect(target, tree, registered is not None) if exists else (0, [])
    proof=dict(prior_proof or {}, status='verified', path=str(target), commit=commit, ownershipVerified=True,
               sourceVerified=True, verifiedTrackedFiles=verified)
    if integration_branch is not None:
        proof.update(branch='refs/heads/'+integration_branch,mergedInto=merged_into)
    if before_remove:
        before_remove(proof)
    # All source/unknown-file/consumer checks have passed. Remove only link
    # entries, never their targets, before allowing Git to remove dependencies.
    for link, directory_link in links:
        if directory_link:
            os.rmdir(link)
        else:
            os.unlink(link)
    exit_code = resumed_exit
    if registered:
        require(not operation, 'Previous removal retained registration; inspect before retry')
        proof = _start_removal(repo, target, root, commit, proof, before_remove or (lambda value: None))
        operation = proof['removalOperation']
        exit_code = _observe_removal(operation, repo, target, root, commit, wait_seconds)
    require(_registration(repo, target) is None, 'Build worktree removal did not unregister the checkout; preserved')
    residual = os.path.lexists(_long(target))
    if residual:
        require(not os.path.lexists(_long(target/'.git')), 'Residual Git metadata must be preserved')
        _consumers(target)
        _, residual_links = _inspect(target, tree, False)
        for link, directory_link in residual_links:
            (os.rmdir if directory_link else os.unlink)(link)
        def onerror(function, name, error):
            attributes = os.stat(name, follow_symlinks=False)
            if isinstance(error, PermissionError) and getattr(attributes, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_READONLY:
                os.chmod(name, stat.S_IWRITE)
                function(name)
            else:
                raise error
        shutil.rmtree(_long(target), onexc=onerror)
    require(not os.path.lexists(_long(target)), 'Build worktree physical removal incomplete')
    result = dict(status='passed', path=str(target), commit=commit, verifiedTrackedFiles=verified,
                gitRemovalExitCode=exit_code, residualRemoved=residual, ownershipVerified=True,
                generatedLinksDetached=len(links),
                registeredAfter=False, physicalPathExists=False)
    if integration_branch is None:
        result['producedNewCommits'] = False
    if operation:
        result['removalOperation'] = operation
    return result
