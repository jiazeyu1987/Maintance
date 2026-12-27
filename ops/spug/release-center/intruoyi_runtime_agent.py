"""Remote-only IntRuoyi operations. Transport injects immutable source and JSON.

No credential-bearing Docker JSON, SQL output or stderr is returned to the caller.
Configuration snapshots and SQL recovery files stay mode0600 on the target.
"""
import copy
import hashlib
import http.client
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import socket
import subprocess
import time
import tarfile
import io
import ipaddress
from datetime import datetime, timezone
from urllib.parse import urlsplit, quote
from urllib.request import urlopen
from backend_patch_contract import full_release_config, PATHS, PREFIX as BACKEND_PATCH_LABEL

import intruoyi_remote as remote
from intruoyi_runtime import capture_sql_snapshot, database_snapshot_path, DATABASE_SNAPSHOT_NAMES
from intruoyi_runtime import gxp_release_mode, gxp_migration_sql, validate_gxp_runtime, runtime_recovery_policy
from intruoyi_runtime import (ROUTE_PROSPECTIVE_MIGRATION, ROUTE_PROSPECTIVE_IDENTITY,
    ROUTE_PROSPECTIVE_IDENTITY_SHA256, ROUTE_PROSPECTIVE_PREFLIGHT, ROUTE_PROSPECTIVE_CONTRACT)
from intruoyi_runtime import audit_ledger, require, RuntimeBlocked, sha, migration_id, file_sha, package_identity, validate_release_state, validate_expected_schema, runtime_config_snapshot, validate_migration_handler, migration_execution_sql, validate_quiescence_recovery, validate_storage_budget, ROUTE_SNAPSHOT_MIGRATION, ROUTE_SNAPSHOT_HOOK, ROUTE_LEGACY_MIGRATION, ROUTE_SNAPSHOT_HOOKS, validate_snapshot_cli_report, LEGACY_FORM_SWITCH_MIGRATION, LEGACY_FORM_SWITCH_SHA256

PROTOCOL = 'intruoyi-quiescent-start-v2'
CONTROL_DIRECTORY = '/yudao-server/.release'


def private_json(path, value):
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(value, stream)


def check_fence(profile):
    fields = remote.sql(profile, 'SELECT @@global.read_only,@@global.super_read_only;').split('\t')
    require(fields == ['0', '0'], 'External read_only/super_read_only fence active; operation refused without changing protection')


def read_versions(profile):
    """Inspect the deployed containers only; never read SQL or register a baseline."""
    components, errors = {}, []
    version = None
    maintenance = None
    for role in ('backend', 'frontend'):
        try:
            info = remote.inspect(profile[role])
            components[role] = dict(containerId=info['Id'], name=profile[role],
                                    imageId=info['Image'], image=info['Config']['Image'],
                                    running=info['State']['Running'], startedAt=info['State']['StartedAt'])
            if role == 'backend':
                env = dict(v.split('=', 1) for v in info['Config'].get('Env', []))
                maintenance = effective_maintenance(info)
        except Exception as error:
            errors.append(role + ': container inspection failed (' + type(error).__name__ + ')')
    if components.get('frontend', {}).get('running'):
        try:
            raw = remote.run(['docker', 'exec', profile['frontend'], 'cat',
                              '/usr/share/nginx/html/release-info.json'], timeout=8)
            metadata = json.loads(raw)
            tag = metadata.get('baseReleaseTag', metadata.get('releaseTag'))
            require(isinstance(tag, str) and tag, 'Current frontend version is missing')
            version = dict(releaseTag=tag, frontendPatchTag=metadata.get('frontendPatchTag'),
                           gitCommit=metadata.get('gitCommit'))
            labels=remote.inspect(profile['backend'])['Config'].get('Labels') or {}
            if labels.get(BACKEND_PATCH_LABEL+'tag'):
                jar=remote.run(['docker','exec',profile['backend'],'sha256sum','/yudao-server/app.jar']).decode().split()[0]
                require(jar==labels.get(BACKEND_PATCH_LABEL+'sha256'),'Actual backend patch JAR differs')
                version.update(backendPatchTag=labels[BACKEND_PATCH_LABEL+'tag'],backendJarSha256=jar)
        except Exception as error:
            errors.append('frontend: release-info.json unreadable or invalid (' + type(error).__name__ + ')')
    else:
        errors.append('frontend: not running; current version cannot be read')
    if components.get('backend', {}).get('running') is not True:
        errors.append('backend: not running')
    # Do not combine metadata from one container with images from another
    # when a concurrent deployment or restore replaces the named target.
    for role, component in components.items():
        try:
            after = remote.inspect(profile[role])
            require(after['Id'] == component['containerId'] and after['Image'] == component['imageId']
                    and after['State']['Running'] == component['running']
                    and after['State']['StartedAt'] == component['startedAt'],
                    'Container changed during version inspection')
        except Exception as error:
            version = None
            errors.append(role + ': container changed or could not be rechecked (' + type(error).__name__ + ')')
    return dict(status='ok' if not errors else 'partial', host=profile['host'],
                version=version, components=components, maintenance=maintenance, errors=errors,
                observedAt=datetime.now(timezone.utc).isoformat())


def backend_jar_sha(profile, info):
    """Read the real program, including an owned bind while its container is stopped."""
    labels = info['Config'].get('Labels') or {}
    patched = labels.get(BACKEND_PATCH_LABEL+'tag')
    if info['State']['Running']:
        digest = remote.run(['docker','exec',profile['backend'],'sha256sum',PATHS['app.jar']]).decode().split()[0]
    elif patched:
        config = copy.deepcopy(info['Config'])
        config['HostConfig'] = copy.deepcopy(info['HostConfig'])
        full_release_config(config)  # Reject unknown or parent program overrides.
        root = Path(labels.get(BACKEND_PATCH_LABEL+'root', ''))
        require(root.is_absolute() and root.resolve() == root and not root.is_symlink(), 'Stopped patch root is unsafe')
        for name, destination in PATHS.items():
            path = root / name
            mounts = [m for m in info['Mounts'] if m.get('Destination') == destination]
            require(len(mounts) == 1 and mounts[0].get('Type') == 'bind'
                    and mounts[0].get('Source') == path.as_posix() and mounts[0].get('RW') is False
                    and path.is_file() and not path.is_symlink() and path.resolve() == path,
                    'Stopped patch file/mount ownership differs')
        digest = file_sha(root / 'app.jar')
    else:
        return None
    require(re.fullmatch('[a-f0-9]{64}', digest), 'Actual backend JAR SHA required')
    if patched:
        require(digest == labels.get(BACKEND_PATCH_LABEL+'sha256'), 'Actual patched JAR differs from label')
    after = remote.inspect(profile['backend'])
    require(after['Id'] == info['Id'] and after['Image'] == info['Image']
            and after['State']['Running'] == info['State']['Running']
            and after['State'].get('StartedAt') == info['State'].get('StartedAt')
            and runtime_config_snapshot(after) == runtime_config_snapshot(info), 'Backend changed during JAR observation')
    return digest


def verification_entry(profile, maintenance, through_acceptance=False):
    """Use the acceptance entry only for maintenance or an identity-bound opening."""
    if maintenance or through_acceptance:
        return profile['acceptanceUrl']
    root = Path(profile['stagingRoot'])
    markers = list(root.glob('*/runtime-opening-pending.private.json'))
    if not markers:
        return profile['entryUrl']
    backend = remote.inspect(profile['backend'])
    frontend = remote.inspect(profile['frontend'])
    if frontend['State']['Running']:
        return profile['entryUrl']
    matching = []
    for marker in markers:
        value = json.loads(marker.read_text())
        if value.get('backendId') != backend['Id']:
            continue
        candidate = json.loads((marker.parent / 'deployment-pending.json').read_text())
        expected = dict(releaseTag=marker.parent.name, backendId=backend['Id'],
                        frontendId=frontend['Id'], images=candidate['images'])
        require(value == expected and candidate['releaseTag'] == marker.parent.name
                and all(candidate['images'][role]['id'] == row['Image']
                        for role, row in (('backend', backend), ('frontend', frontend))),
                'Pending opening verification identity differs')
        matching.append(marker)
    require(len(matching) <= 1, 'Pending opening verification is ambiguous')
    return profile['acceptanceUrl'] if matching else profile['entryUrl']


def registered_backend_address(profile, backend):
    network = profile.get('acceptanceNetwork')
    require(isinstance(network, str) and re.fullmatch('[A-Za-z0-9_.-]+', network),
            'Explicit acceptanceNetwork required for backend address')
    endpoints = backend['NetworkSettings']['Networks']
    require(network in endpoints, 'Registered backend network is missing')
    address = endpoints[network].get('IPAddress')
    try:
        parsed = ipaddress.IPv4Address(address)
    except (ValueError, TypeError):
        raise RuntimeBlocked('Registered backend network has no valid IPv4 address') from None
    require(not parsed.is_unspecified and not parsed.is_loopback and not parsed.is_multicast,
            'Registered backend network address is not routable')
    return str(parsed)


def observe(profile):
    # Inspector performs SHOW TABLES/DESCRIBE before metadata/ledger queries.
    raw = remote.observe(profile)
    from registered_operational_events import inspect_events
    event_proof = None
    if profile.get('registeredOperationalEvents') is not None:
        event_proof = inspect_events(raw, profile, remote.operational_event_metadata(profile))
    require(set(raw['migrationLedgers']) == {'infra_release_migration'}, 'Unexpected/missing IntRuoyi migration ledger')
    rows = remote.sql(profile, 'SELECT migration_id,sha256,status FROM infra_release_migration WHERE deleted=b\'0\' ORDER BY id;')
    ledger = []
    for row in rows.splitlines():
        fields = row.split('\t')
        require(len(fields) == 3, 'Malformed migration ledger identity')
        ledger.append(dict(zip(('migrationId', 'sha256', 'status'), fields)))
    readonly = remote.sql(profile, 'SELECT @@global.read_only,@@global.super_read_only;').split('\t')
    require(len(readonly) == 2 and all(v in ('0', '1') for v in readonly), 'Cannot determine database write protection')
    configs = {}
    for role in ('frontend', 'backend', 'database'):
        info = remote.inspect(profile[role])
        configs[role] = runtime_config_snapshot(info)
    backend_env = dict(v.split('=', 1) for v in remote.inspect(profile['backend'])['Config']['Env'])
    maintenance = effective_maintenance(remote.inspect(profile['backend']))
    entry = verification_entry(profile, maintenance)
    require(isinstance(entry, str) and entry, 'Maintenance observation requires registered acceptanceUrl')
    status, metadata_status, release_tag, backend_health = None, None, None, None
    frontend_patch_tag = None
    metadata_error = None
    try:
        with urlopen(entry + '/', timeout=5) as response:
            status = response.status
    except Exception as error:
        status = getattr(error, 'code', None)
    try:
        with urlopen(entry + '/release-info.json', timeout=5) as response:
            metadata_status = response.status
            version = json.load(response)
            release_tag = version.get('baseReleaseTag', version.get('releaseTag'))
            frontend_patch_tag = version.get('frontendPatchTag')
            require(isinstance(release_tag, str) and release_tag, 'Frontend releaseTag missing')
    except Exception as error:
        if metadata_status is None:
            metadata_status = getattr(error, 'code', None)
        metadata_error = type(error).__name__
    try:
        backend_address = registered_backend_address(profile, remote.inspect(profile['backend']))
        with urlopen('http://' + backend_address + ':48081/actuator/health', timeout=5) as response:
            backend_health = {'status': json.load(response).get('status')}
    except Exception as error:
        backend_health = {'observationFailed': True, 'category': type(error).__name__}
    try:
        backend_address = registered_backend_address(profile, remote.inspect(profile['backend']))
        with urlopen('http://' + backend_address + ':48081/actuator/release', timeout=5) as response:
            runtime_state = json.load(response)
        require(runtime_state.get('status') == 'available', 'Release runtime state is unavailable')
        modes = ('FORMAL', 'LOCAL_POLICY', 'DEVELOPMENT_DISABLED')
        require(runtime_state.get('gxpAuditMode') in modes and runtime_state.get('configuredGxpAuditMode') in modes,
                'Backend does not provide valid actual and persisted GxP modes')
        gxp = dict(mode=runtime_state['gxpAuditMode'], configuredMode=runtime_state['configuredGxpAuditMode'],
                   pendingRestart=runtime_state['gxpAuditMode'] != runtime_state['configuredGxpAuditMode'])
    except Exception as error:
        gxp = dict(observationFailed=True, category=type(error).__name__, message=str(error))
    backend_env = dict(v.split('=', 1) for v in remote.inspect(profile['backend'])['Config']['Env'])
    images = {role: raw['components'][role]['imageId'] for role in ('backend', 'frontend')}
    fingerprint = sha({'images': images, 'schemaSha256': raw['schemaSha256'], 'ledgerSha256': sha(ledger), 'runtimeConfigSha256': sha(configs)})
    backend_info=remote.inspect(profile['backend'])
    patch_labels=backend_info['Config'].get('Labels') or {}
    backend_patch_tag=patch_labels.get(BACKEND_PATCH_LABEL+'tag')
    jar_sha=backend_jar_sha(profile, backend_info)
    if backend_patch_tag:
        require(jar_sha==patch_labels.get(BACKEND_PATCH_LABEL+'sha256'),'Actual patched JAR differs from label')
        fingerprint=sha({'origin':fingerprint,'backendPatchTag':backend_patch_tag,'backendJarSha256':jar_sha})
    return dict(host=profile['host'], entryUrl=profile['entryUrl'], observedEntryUrl=entry, components=raw['components'],
                backendPatchTag=backend_patch_tag,backendJarSha256=jar_sha,
                images={role: raw['components'][role]['imageId'] for role in ('backend', 'frontend')},
                schemaSha256=raw['schemaSha256'], ledger=ledger, ledgerSha256=sha(ledger),
                **({'operationalEventProof': event_proof} if event_proof is not None else {}),
                releaseTag=release_tag, frontendPatchTag=frontend_patch_tag, ledgerRecords=ledger, imageIds=images, fingerprint=fingerprint,
                backendHealth=backend_health, frontendHttpStatus=status, gxpAudit=gxp,
                metadataHTTPstatus=metadata_status, frontendObservationError=metadata_error,
                maintenance=maintenance,
                runtimeOpeningPending=bool(release_tag and
                    (directory(profile, release_tag) / 'runtime-opening-pending.private.json').is_file()),
                backupSourceBindingPending=bool(profile.get('backupSourceBinding') and release_tag
                    and (directory(profile, release_tag) / 'backup-source-binding-pending.private.json').is_file()),
                observedAt=datetime.now(timezone.utc).isoformat(),
                runtimeConfigSha256=sha(configs), databaseIdentity=raw['databaseIdentity'],
                readOnly=dict(zip(('read_only', 'super_read_only'), [v == '1' for v in readonly])),
                identityConflictCount=len(raw['identityConflicts'].splitlines()))


def dependencies(profile):
    result = {}
    for role in ('frontend', 'backend', 'database'):
        info = remote.inspect(profile[role])
        names = sorted(v.split('=', 1)[0] for v in info['Config']['Env'])
        networks = {}
        for name in info['NetworkSettings']['Networks']:
            net = json.loads(remote.run(['docker', 'network', 'inspect', name]))[0]
            networks[name] = {'internal': net['Internal'], 'containers': sorted(v['Name'] for v in net.get('Containers', {}).values())}
        result[role] = dict(envNames=names, mounts=[{k: m.get(k) for k in ('Type', 'Source', 'Destination', 'RW')} for m in info['Mounts']],
                            networks=networks, portBindings=info['HostConfig']['PortBindings'],
                            commandSha256=sha({'Entrypoint': info['Config']['Entrypoint'], 'Cmd': info['Config']['Cmd']}))
    return result


class DockerConnection(http.client.HTTPConnection):
    def __init__(self):
        super().__init__('localhost', timeout=180)
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect('/var/run/docker.sock')


def docker(method, path, value=None):
    connection = DockerConnection()
    try:
        connection.request(method, path, None if value is None else json.dumps(value), {'Content-Type': 'application/json'})
        response = connection.getresponse()
        raw = response.read()
        require(response.status < 300, 'Docker API operation refused; HTTP=' + str(response.status))
        return json.loads(raw) if raw else None
    finally:
        connection.close()


def container_json(container_id, path):
    """Read a bounded regular JSON file from a running or stopped container."""
    connection = DockerConnection()
    try:
        connection.request('GET', '/containers/' + quote(container_id) + '/archive?path=' + quote(path, safe=''))
        response = connection.getresponse()
        raw = response.read(32769)
        if response.status == 404:
            return None
        require(response.status == 200 and len(raw) <= 32768, 'Cannot read bounded container release control file')
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:*') as archive:
            entries = archive.getmembers()
            require(len(entries) == 1 and entries[0].isfile() and entries[0].size <= 4096,
                    'Container release control file is not a bounded regular file')
            return json.loads(archive.extractfile(entries[0]).read().decode('utf-8'))
    finally:
        connection.close()


def effective_maintenance(backend):
    environment = dict(v.split('=', 1) for v in backend['Config']['Env'])
    if environment.get('INTRUOYI_RELEASE_MAINTENANCE') != 'true':
        return False
    marker = container_json(backend['Id'], CONTROL_DIRECTORY + '/business-enabled.json')
    if marker is None:
        return True
    metadata = container_json(backend['Id'], '/yudao-server/release-info.json')
    require(isinstance(marker, dict) and marker.get('protocol') == PROTOCOL and marker.get('state') == 'enabled'
            and isinstance(metadata, dict) and marker.get('releaseTag') == metadata.get('releaseTag')
            and re.fullmatch(r'\d{4}(-\d{2}){5}', marker.get('releaseTag', '')),
            'Durable backend activation identity differs from packaged release')
    return False


def directory(profile, tag):
    require(isinstance(tag, str) and re.fullmatch(r'\d{4}(-\d{2}){5}', tag), 'Invalid releaseTag')
    base = profile.get('stagingRoot')
    require(isinstance(base, str) and base.startswith('/') and '..' not in Path(base).parts, 'Explicit stagingRoot required')
    return Path(base) / tag


def verify_files(root, files):
    for item in files:
        name = item['name']
        path = (root / name).resolve()
        require(root.resolve() in path.parents and path.is_file(), 'Staged artifact missing or unsafe')
        digest = file_sha(path)
        require(digest == item['sha256'], 'Staged artifact SHA256 mismatch: ' + name)


def unpack_original_package(root, manifest, evidence):
    """Verify the original transport archive; never extract links or arbitrary members."""
    archive_path = root / 'release.tar'
    require(not root.is_symlink() and archive_path.is_file() and not archive_path.is_symlink(),
            'Original release archive missing or unsafe')
    for key in ('sha256', 'manifestSha256'):
        require(isinstance(evidence.get(key), str) and re.fullmatch('[0-9a-f]{64}', evidence[key]),
                'Original archive and manifest checksums required')
    require(file_sha(archive_path) == evidence['sha256'], 'Original release archive checksum mismatch')
    expected = {'manifest.json': evidence['manifestSha256']}
    for item in manifest['files']:
        name = item['name']
        require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_./-]+', name)
                and name == PurePosixPath(name).as_posix() and not name.startswith('/')
                and '..' not in PurePosixPath(name).parts and name not in ('manifest.json', 'release.tar'),
                'Unsafe original package member')
        require(name not in expected, 'Duplicate manifest member: ' + name)
        require(re.fullmatch('[0-9a-f]{64}', item['sha256']), 'Invalid artifact checksum')
        expected[name] = item['sha256']
    require(not any(str(parent) in expected for name in expected for parent in PurePosixPath(name).parents
                    if str(parent) != '.'), 'Package file/directory member conflict')
    with tarfile.open(archive_path, 'r:') as archive:
        members = archive.getmembers()
        names = [item.name for item in members]
        require(len(names) == len(set(names)) and set(names) == set(expected),
                'Archive member list differs from the original manifest')
        require(all(item.isfile() and not item.issparse() for item in members),
                'Original archive must contain only regular non-sparse files; links and special members refused')
        manifest_member = archive.getmember('manifest.json')
        require(manifest_member.size <= 16 * 1024 * 1024, 'Original manifest exceeds bounded metadata size')
        manifest_bytes = archive.extractfile(manifest_member).read()
        require(hashlib.sha256(manifest_bytes).hexdigest() == evidence['manifestSha256']
                and json.loads(manifest_bytes) == manifest, 'Archive manifest identity differs from staging request')
        # All member identities/types are checked before writing any extracted file.
        for member in members:
            destination = root / member.name
            require(root.resolve() in destination.resolve().parents, 'Archive destination escapes staging root')
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(all(not parent.is_symlink() for parent in destination.parents if parent == root or root in parent.parents),
                    'Archive destination contains a link')
            checksum = hashlib.sha256()
            descriptor = os.open(str(destination), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'wb') as output, archive.extractfile(member) as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    checksum.update(chunk)
                    output.write(chunk)
            require(checksum.hexdigest() == expected[member.name], 'Archive artifact checksum mismatch: ' + member.name)
    return {'archiveSha256': evidence['sha256'], 'manifestSha256': evidence['manifestSha256'], 'fileCount': len(members)}


def reuse_verified_stage(root, payload):
    """Read-only reuse of an intact staged package before deployment ever began."""
    manifest, evidence, files = payload['manifest'], payload['archive'], payload['files']
    require(not root.is_symlink() and root.is_dir(), 'Existing stage is not a safe directory')
    require(root.name == manifest['releaseTag'] and files == [
        {'name': item['name'], 'sha256': item['sha256']} for item in manifest['files']],
        'Existing stage request differs from manifest')
    expected = {item['name'] for item in files} | {'release.tar', 'manifest.json', 'stage-verified.json'}
    expected_dirs = {str(parent) for name in expected for parent in PurePosixPath(name).parents if str(parent) != '.'}
    for path in root.rglob('*'):
        name = path.relative_to(root).as_posix()
        require(not path.is_symlink() and ((path.is_file() and name in expected)
                or (path.is_dir() and name in expected_dirs)),
                'Existing stage contains deployment evidence or unrecognized contents; reuse refused')
    require(all((root / name).is_file() for name in expected), 'Existing stage is incomplete; reuse refused')
    require(file_sha(root / 'release.tar') == evidence['sha256'], 'Existing stage archive checksum differs')
    require(file_sha(root / 'manifest.json') == evidence['manifestSha256']
            and json.loads((root / 'manifest.json').read_text('utf-8')) == manifest, 'Existing stage manifest differs')
    receipt = json.loads((root / 'stage-verified.json').read_text('utf-8'))
    require(receipt == {'manifestSha256': package_identity(manifest), 'files': files,
                       'archive': {'archiveSha256': evidence['sha256'], 'manifestSha256': evidence['manifestSha256'],
                                   'fileCount': len(files) + 1},
                       'validatedPreflights': payload['validatedPreflights']}, 'Existing stage verification receipt differs')
    verify_files(root, files)
    for role in ('backend', 'frontend'):
        image = manifest['images'][role]['id']
        require(remote.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image]).decode().strip() == image,
                'Existing stage image identity differs')
    return {'directory': str(root), 'verified': True, 'reused': True, 'manifestSha256': package_identity(manifest)}


def migration_plan(profile, manifest, obs):
    audit = audit_ledger(obs, manifest)
    environment = profile.get('environment')
    effective_environment = profile.get('sourceEnvironment', environment)
    require(environment in ('test', 'prod', 'backup', 'rehearsal'), 'Explicit target environment required')
    planned = manifest.get('executionPlans', {}).get(environment)
    require(isinstance(planned, dict) and planned.get('status') == 'passed', 'Passed per-target IntRuoyi executionPlan missing')
    require(planned.get('targetEnvironment') == profile.get('sourceEnvironment', environment), 'Execution plan targets another environment')
    plan = planned.get('items')
    require(isinstance(plan, list), 'Audited executionPlan items missing')
    executable = {migration_id(m) for m in manifest['migrations'] if m.get('type') in ('schema', 'data', 'menu', 'config', 'permission', 'seed')}
    require(set(audit['missing']) & executable <= {entry.get('migrationId') for entry in plan}, 'Execution plan must explain each missing executable migration')
    require(len({e.get('migrationId') for e in plan}) == len(plan), 'Duplicate execution plan migration')
    known = {migration_id(m): m for m in manifest['migrations']}
    require(len(known) == len(manifest['migrations']), 'Duplicate manifest migration')
    successors = {}
    for successor_id, source in known.items():
        for predecessor_id in source.get('supersedes', []):
            require(predecessor_id in known, 'Unknown superseded migration: ' + predecessor_id)
            require(predecessor_id not in successors, 'Ambiguous migration successor: ' + predecessor_id)
            successors[predecessor_id] = successor_id

    def terminal(mid):
        visited = set()
        while mid in successors:
            require(mid not in visited, 'Cyclic migration successor: ' + mid)
            visited.add(mid)
            mid = successors[mid]
        return mid

    for mid in known:
        terminal(mid)
    actions = {entry['migrationId']: entry.get('action') for entry in plan}
    completed = set(audit['applied'])
    for entry in plan:
        mid = entry['migrationId']
        require(mid in known, 'Execution plan contains unknown migration')
        source = known[mid]
        action = entry.get('action')
        require(mid in known, 'Execution plan contains unknown migration')
        require(action in ('APPLY', 'SKIP_ALREADY_APPLIED', 'SKIP_ENV_NOT_ALLOWED', 'SKIP_SCOPE_EXCLUDED', 'SKIP_IMMUTABLE'), 'Unrecognized migration action: ' + mid)
        if action == 'SKIP_ALREADY_APPLIED':
            require(mid in completed, 'Migration claimed already applied without ledger proof: ' + mid)
        elif action == 'SKIP_ENV_NOT_ALLOWED':
            require(effective_environment not in source.get('allowedEnvironments', []), 'Invalid environment exclusion: ' + mid)
        elif action == 'SKIP_SCOPE_EXCLUDED':
            scopes = source.get('allowedPublishScopes', [])
            require(scopes and manifest.get('publishScope') not in scopes, 'Unexplained publish-scope exclusion: ' + mid)
        elif action == 'SKIP_IMMUTABLE':
            endpoint = terminal(mid)
            require(endpoint != mid and (endpoint in completed or actions.get(endpoint) == 'APPLY'),
                    'Unexplained superseded migration: ' + mid)
        else:
            require(mid not in successors, 'Superseded migration cannot be applied: ' + mid)
            require(source.get('type') in ('schema', 'data', 'menu', 'config', 'permission', 'seed'), 'Evidence-only SQL cannot be executed as application migration')
            require(mid not in audit['applied'], 'Applied migration cannot be replayed')
            require(effective_environment in source.get('allowedEnvironments', []), 'Migration environment not allowed: ' + mid)
            validate_migration_handler(source)
            require(all(dep in known for dep in source.get('dependsOn', [])), 'Unknown migration dependency: ' + mid)
            dependencies = {terminal(dep) for dep in source.get('dependsOn', [])}
            require(dependencies <= completed, 'Migration dependency not applied before: ' + mid)
            require(not (source.get('requiresTargetPreflight') or source.get('type') != 'schema') or isinstance(entry.get('targetPreflight'), dict), 'Required target preflight missing: ' + mid)
            if entry.get('targetPreflight') is not None:
                require(entry['targetPreflight'] == source.get('targetPreflight'), 'Target preflight differs from immutable manifest: ' + mid)
            completed.add(mid)
    return plan


def acceptance_spec(profile, stopped_origin=False, prepared_backend=None):
    network = profile.get('acceptanceNetwork')
    require(isinstance(network, str) and re.fullmatch('[A-Za-z0-9_.-]+', network), 'Explicit acceptanceNetwork required before any application is stopped')
    net = json.loads(remote.run(['docker', 'network', 'inspect', network]))[0]
    require(net.get('Driver') == 'bridge', 'Acceptance network must be a registered bridge network')
    backend = remote.inspect(profile['backend'])
    frontend = remote.inspect(profile['frontend'])
    addresses = [entry['IPAddress'] for entry in backend['NetworkSettings']['Networks'].values() if entry.get('IPAddress')]
    if stopped_origin:
        require(not backend['State']['Running'] and not frontend['State']['Running'] and not addresses,
                'Stopped acceptance origin changed')
        endpoints = backend['NetworkSettings']['Networks']
        if prepared_backend is not None:
            require(prepared_backend['Id'] == backend['Id']
                    and runtime_config_snapshot(prepared_backend) == runtime_config_snapshot(backend),
                    'Prepared backend network identity changed')
            address = registered_backend_address(profile, prepared_backend)
        else:
            require(set(endpoints) == {network}, 'Stopped backend network is ambiguous')
            address = endpoints[network].get('IPAMConfig', {}).get('IPv4Address')
            require(isinstance(address,str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+){3}',address),
                    'Stopped backend requires an explicitly configured static address')
        addresses = [address]
    if not stopped_origin:
        addresses = [registered_backend_address(profile, backend)]
    require(len(addresses) == 1 and network in backend['NetworkSettings']['Networks'], 'Acceptance network must reach the registered backend')
    archive = remote.run(['docker', 'cp', profile['frontend'] + ':/etc/nginx/conf.d/default.conf', '-'])
    with tarfile.open(fileobj=io.BytesIO(archive)) as contents:
        members = [entry for entry in contents if entry.isfile()]
        require(len(members) == 1, 'Cannot identify exact frontend nginx configuration')
        nginx = contents.extractfile(members[0]).read().decode('utf-8')
    # Public host-network nginx may contain several independent HTTP servers.
    # The acceptance instance exposes only the registered public application's server.
    blocks = []
    for start in re.finditer(r'(?m)^\s*server\s*\{', nginx):
        opening = nginx.index('{', start.start())
        depth, ending = 1, opening + 1
        while ending < len(nginx) and depth:
            depth += (nginx[ending] == '{') - (nginx[ending] == '}')
            ending += 1
        require(depth == 0, 'Nginx server block is unbalanced')
        blocks.append(nginx[start.start():ending])
    entry_port = urlsplit(profile['entryUrl']).port or 80
    if profile.get('environment') == 'rehearsal':
        public_port = 80
    elif frontend['HostConfig']['NetworkMode'] == 'host':
        public_port = entry_port
        labels = frontend.get('Config',{}).get('Labels') or {}
        if 'intruoyi.online.port' in labels:
            public_port = int(labels['intruoyi.online.port'])
            require(profile['environment']=='test' and profile['host']=='172.30.30.58'
                    and public_port in range(39101,39108)
                    and 'listen 127.0.0.1:'+str(public_port)+';' in nginx,
                    'Invalid TEST private application listener')
    else:
        mappings = {int(port.split('/')[0]) for port, bindings in (frontend['HostConfig'].get('PortBindings') or {}).items()
                    if re.fullmatch(r'[0-9]+/tcp',port) and any(
                        binding.get('HostPort') == str(entry_port)
                        and binding.get('HostIp') in ('','0.0.0.0',profile['host']) for binding in bindings or [])}
        require(len(mappings) == 1, 'Registered public entry requires a unique Docker TCP listener mapping')
        public_port = next(iter(mappings))
    selected = [block for block in blocks if re.search(r'\blisten\s+(?:[0-9.]+:)?' + str(public_port) + r'(?:\s|;)', block)]
    require(len(selected) == 1, 'Cannot identify unique public nginx server for registered entryUrl')
    nginx = selected[0]
    allowed = {addresses[0], '127.0.0.1', 'localhost', profile['host'], profile['backend']}
    from intruoyi_rehearsal_agent import source_upstream_hosts
    registered_backend = {'NetworkSettings': {'Networks': {network: backend['NetworkSettings']['Networks'][network]}}}
    allowed.update(source_upstream_hosts(registered_backend, frontend, profile['backend']))
    replaced = [0]
    def upstream(match):
        host = match.group(1)
        require(host in allowed, 'Nginx backend upstream is not registered; acceptance configuration refused')
        replaced[0] += 1
        return 'http://' + addresses[0] + ':48081'
    nginx = re.sub(r'http://([A-Za-z0-9_.-]+):48081', upstream, nginx)
    require(replaced[0] > 0, 'No explicit registered backend :48081 upstream in nginx configuration')
    rehearsal = profile.get('environment') == 'rehearsal'
    listener = '80'
    if not rehearsal:
        url = urlsplit(profile.get('acceptanceUrl', ''))
        bind = profile.get('acceptanceBindAddress')
        require(url.scheme == 'http' and url.hostname == bind == profile['host']
                and isinstance(bind, str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+){3}', bind)
                and url.port and url.port != entry_port, 'Registered acceptance host address and distinct port required')
        listener = bind + ':' + str(url.port)
    nginx, listens = re.subn(r'(?m)(\blisten\s+)(?:[0-9.]+:)?[0-9]+(\s*(?:default_server)?\s*;)',
                            lambda m: m[1] + listener + m[2], nginx)
    require(listens > 0 and not re.search(r'\blisten\s+\[', nginx), 'Acceptance nginx listen configuration is unsupported')
    seen_listeners = set()
    def unique_listener(match):
        value = match.group(0)
        if value in seen_listeners:
            return ''
        seen_listeners.add(value)
        return value
    nginx = re.sub(r'\blisten\s+' + re.escape(listener) + r'\s*(?:default_server)?\s*;', unique_listener, nginx)
    return {'network': network if rehearsal else 'host', 'backendNetwork': network,
            'backendIp': addresses[0], 'nginx': nginx}


def check_storage(profile, images_imported=False):
    base = Path(profile['stagingRoot'])
    require(base.is_absolute() and base.is_dir(), 'Registered staging filesystem directory must exist')
    filesystem = os.statvfs(str(base))
    staging_unit = filesystem.f_frsize
    staging_free = filesystem.f_bavail * filesystem.f_frsize
    validate_storage_budget(profile, staging_free)
    budget_key = 'minimumDockerRuntimeFreeBytes' if images_imported else 'minimumDockerFreeBytes'
    minimum = profile.get(budget_key)
    require(isinstance(minimum, int) and not isinstance(minimum, bool) and minimum > 0,
            'Explicit Docker image storage free-space budget required: ' + budget_key)
    docker_root = Path(remote.run(['docker', 'info', '--format', '{{.DockerRootDir}}']).decode().strip())
    require(docker_root.is_absolute() and docker_root.is_dir(), 'DockerRootDir must identify an existing filesystem directory')
    filesystem = os.statvfs(str(docker_root))
    free = filesystem.f_bavail * filesystem.f_frsize
    phase = 'after verified import' if images_imported else 'before staging'
    require(free >= minimum, 'Insufficient Docker image storage ' + phase + ': freeBytes='
            + str(free) + ', requiredBytes=' + str(minimum))
    return dict(scope='generic-only', candidateChecked=False,
                staging=dict(path=str(base), freeBytes=staging_free, requiredBytes=profile['minimumStagingFreeBytes'],
                             device=base.stat().st_dev, allocationUnitBytes=staging_unit),
                docker=dict(path=str(docker_root), freeBytes=free, requiredBytes=minimum,
                            device=docker_root.stat().st_dev, allocationUnitBytes=filesystem.f_frsize))


def check_candidate_capacity(profile, payload, phase, storage=None):
    from release_capacity import validate_capacity, storage_plan
    facts = payload.get('capacity')
    validate_capacity(facts, payload.get('manifest'), payload.get('archive'))
    require(isinstance(payload.get('manifest'),dict) and isinstance(payload.get('archive'),dict),
            'Candidate capacity manifest and archive identity required')
    runtime_manifest = dict(payload['manifest'])
    if payload.get('capacityPolicy') is not None:
        runtime_manifest['workflowPolicy'] = payload['capacityPolicy']
    mode = runtime_recovery_policy(profile['environment'],runtime_manifest)
    storage = storage if storage is not None else check_storage(profile,images_imported=phase == 'before-stop')
    return storage_plan(profile,facts,phase,mode,storage['staging'],storage['docker'])


def staged_capacity(profile, root, manifest, receipt):
    from release_capacity import package_capacity
    original = json.loads((root/'manifest.json').read_text('utf-8'))
    require(package_identity(original) == package_identity(manifest), 'Staged capacity manifest identity differs')
    identity = dict(sha256=receipt['archive']['archiveSha256'],manifestSha256=receipt['archive']['manifestSha256'])
    facts = package_capacity(root,original,identity)
    return check_candidate_capacity(profile,dict(manifest=manifest,archive=identity,capacity=facts),'before-stop')


def prerequisite_resources(profile, candidate=None, preparation=None):
    """Independent diagnostics without staging, importing, SQL writes or stop/start."""
    from intruoyi_recovery_agent import inventory
    prepared_backend = None
    if preparation:
        from test_preparation_agent import verify, load, read_original
        verify(profile, preparation, globals())
        reservation, preparation_root = load(profile, preparation)
        prepared_backend = read_original(profile, reservation, preparation_root)[profile['backend']]
    def writers():
        names = profile.get('writers')
        require(profile.get('writerInventoryConfirmed') is True and isinstance(names, list)
                and profile['backend'] in names, '完整写入进程清单尚未确认')
        for name in names + [profile['frontend']]:
            require(re.fullmatch('[A-Za-z0-9_.-]+', name), '写入进程名称无效')
            require(remote.inspect(name)['State']['Running'] is (not bool(preparation)), '登记容器状态与准备凭证不符：'+name)
        return {'containers': names + [profile['frontend']], 'state': 'prepared-stopped' if preparation else 'running'}
    checks = []
    for identity, label, callback in (
        ('storage', '发布暂存、恢复及 Docker 空间', lambda: check_candidate_capacity(profile,candidate,'before-upload')
         if candidate is not None else check_storage(profile)),
        ('writers', '登记应用与写入进程', writers),
        ('recovery', '恢复资源配置与挂载归属', lambda: inventory(profile, globals())),
        ('startup', '启动超时配置', lambda: startup_timeout(profile)),
        ('acceptance', '维护验收网络配置', lambda: {'configured': bool(acceptance_spec(profile,
            stopped_origin=bool(preparation), prepared_backend=prepared_backend))}),
    ):
        try:
            checks.append(dict(id=identity, label=label, status='passed', detail='检查通过', evidence=callback()))
        except RuntimeBlocked as error:
            checks.append(dict(id=identity, label=label, status='failed', detail=str(error)))
        except Exception as error:
            checks.append(dict(id=identity, label=label, status='failed', detail=type(error).__name__+'：资源检查未完成'))
    return {'checks': checks, 'businessMutations': False}


def check_acceptance_port(address, port):
    with socket.socket() as sock:
        # Match Linux listeners: a closed nonce probe may leave TIME_WAIT,
        # which is not an occupied listener. This does not enable SO_REUSEPORT.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((address, port))
        except OSError as error:
            raise RuntimeBlocked('Acceptance port cannot be bound (errno='
                                 + str(error.errno) + '); no container changed') from None


def inspect_stopped_origin(profile, manifest, incident, require_repair=True):
    """Re-read the failed worker, immutable repair and actual stopped containers."""
    from intruoyi_runtime import validate_stopped_forward_origin
    from operation_journal import inspect as inspect_operation
    import io
    import tarfile
    require(profile['environment'] == 'prod' and runtime_recovery_policy('prod', manifest) == 'external',
            'Reviewed stopped-origin recovery is restricted to external production recovery')
    observation = observe(profile)
    plan = migration_plan(profile, manifest, observation)
    tag = validate_stopped_forward_origin(incident, observation, plan, manifest['releaseTag'])
    require(profile.get('writerInventoryConfirmed') is True and profile.get('writers') == [profile['backend']],
            'Reviewed incident requires the confirmed sole backend writer')
    common = Path(profile.get('operationLockRoot', profile['stagingRoot']))
    old_staging = common/'attempts'/incident['originalJobId']
    root = old_staging/incident['failedReleaseTag']
    require(str(old_staging) == incident.get('stagingRoot') and root.resolve() == root and not root.is_symlink(),
            'Original failed staging root differs')
    receipt = inspect_operation(dict(profile, stagingRoot=str(old_staging)),
                                incident['originalOperationId'], incident['originalJobId'])
    require(receipt.get('action') == 'deploy' and receipt.get('status') == 'failed' and receipt.get('worker') == 'stopped',
            'Original failed deployment worker is not confirmed stopped')
    require(not (root/'deployment-pending.json').exists() and not any(root.glob('*-before-*.private.json')),
            'Original deployment switched programs; zero-SQL forward recovery refused')
    old_manifest = root/'manifest.json'
    require(old_manifest.is_file() and file_sha(old_manifest) == incident['manifestSha256'],
            'Original failed package manifest differs')
    repair = {}
    if require_repair:
        repair_root = root/'route-import-index-correction-v1'
        repair = json.loads((repair_root/'report.private.json').read_text('utf-8'))
        plan_path = repair_root/'plan.private.json'
        require(repair.get('status') == 'CORRECTED' and repair.get('rowCount') == 5
                and repair.get('indexCount') == 74 and repair.get('updatedCount') == 5
                and repair.get('planSha256') == file_sha(plan_path), 'Bound snapshot correction evidence missing')
        correction = json.loads(plan_path.read_text('utf-8'))
        require(correction.get('contract') == 'mes-route-import-index-correction/v1'
                and len(correction.get('corrections', [])) == 5, 'Reviewed correction scope required')
        for row in correction['corrections']:
            require(re.fullmatch('[0-9]+', str(row['id'])) and re.fullmatch('[a-f0-9]{64}', row['correctedSha256'])
                    and re.fullmatch('[a-f0-9]{64}', row['originalSha256']), 'Correction identity malformed')
            sql = "SELECT COUNT(*) FROM mes_pro_route_version v JOIN controlled_content_version_ref r ON r.native_version_id=v.id AND r.content_type='MES_ROUTE' JOIN controlled_content_transition_audit a ON a.version_ref_id=r.id WHERE v.id="+str(row['id'])+" AND v.tenant_id=163 AND v.route_snapshot_sha256='"+row['correctedSha256']+"' AND a.action='CORRECT_IMPORTED_SNAPSHOT_INDEX' AND a.event_key='route-import-index-correction:v1:"+str(row['id'])+":"+row['originalSha256']+"' AND LOCATE('planSha256="+repair['planSha256']+"',a.reason)>0;"
            require(remote.sql(profile, sql) == '1', 'Correction audit or frozen identity changed')
    check_fence(profile)
    require(remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.INNODB_TRX;') == '0',
            'Active transactions block stopped-origin recovery')
    # docker cp reads the retained stopped container, without starting an old application.
    archive = remote.run(['docker','cp',profile['frontend']+':/usr/share/nginx/html/release-info.json','-'], timeout=20)
    require(len(archive) <= 1024*1024, 'Stopped frontend metadata exceeds limit')
    with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
        members = stream.getmembers()
        require(len(members) == 1 and members[0].isfile() and members[0].size <= 65536,
                'Stopped frontend metadata archive invalid')
        metadata = json.load(stream.extractfile(members[0]))
    require(metadata.get('baseReleaseTag',metadata.get('releaseTag')) == tag, 'Stopped frontend release identity differs')
    after = observe(profile)
    validate_stopped_forward_origin(incident, after, migration_plan(profile,manifest,after), manifest['releaseTag'])
    require(after['fingerprint'] == observation['fingerprint'], 'Stopped origin changed during inspection')
    observation.update(releaseTag=tag, releaseMetadataSource='verified-stopped-container',
                       stoppedOriginRecovery=dict(originalJobId=incident['originalJobId'],
                           planSha256=repair.get('planSha256'), metadataSha256=sha(metadata)))
    return observation


def correct_imported_snapshots(profile, payload):
    """Explicit maintenance command; same host lock, pinned image and transaction audit."""
    manifest, incident = payload['manifest'], payload['incident']
    require(re.fullmatch('OP-[a-f0-9]{20}',payload.get('operationId','')) and payload.get('workflowJobId'),
            'Journalled maintenance operation and common lock required')
    inspect_stopped_origin(profile,manifest,incident,require_repair=False)
    root = directory(profile,manifest['releaseTag'])
    stage = json.loads((root/'stage-verified.json').read_text('utf-8'))
    require(stage.get('manifestSha256') == package_identity(manifest), 'Correction requires the staged new package')
    image = manifest['images']['backend']['id']
    require(re.fullmatch('sha256:[a-f0-9]{64}',image)
            and remote.run(['docker','image','inspect','--format','{{.Id}}',image]).decode().strip()==image,
            'Pinned correction backend image required')
    repair_root = Path(incident['stagingRoot'])/incident['failedReleaseTag']/'route-import-index-correction-v1'
    require(not repair_root.exists(), 'Correction artifacts already exist; inspect original outcome, do not replay')
    plan_bytes = payload['planJson'].encode('utf-8')
    require(len(plan_bytes) <= 4*1024*1024 and hashlib.sha256(plan_bytes).hexdigest() == payload['planSha256'],
            'Original correction plan bytes changed')
    repair_root.mkdir(mode=0o700)
    plan_path = repair_root/'plan.private.json'
    with plan_path.open('xb') as stream:
        stream.write(plan_bytes);stream.flush();os.fsync(stream.fileno())
    plan_path.chmod(0o400)
    require(file_sha(plan_path)==payload['planSha256'], 'Sealed original correction plan readback failed')
    database = remote.inspect(profile['database'])
    environment = dict(value.split('=',1) for value in database['Config']['Env'])
    name,password = environment.get('MYSQL_DATABASE'),environment.get('MYSQL_ROOT_PASSWORD')
    require(isinstance(name,str) and re.fullmatch('[A-Za-z0-9_-]+',name)
            and isinstance(password,str) and password and not any(c in password for c in '\r\n\0'),
            'Explicit supported private JDBC configuration required')
    credentials = repair_root/'jdbc.private.env'
    descriptor = os.open(str(credentials),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8') as stream:
        stream.write('MES_SNAPSHOT_JDBC_URL=jdbc:mysql://127.0.0.1:3306/'+name+'?useSSL=false&allowPublicKeyRetrieval=true\n'
            +'MES_SNAPSHOT_JDBC_USER=root\nMES_SNAPSHOT_JDBC_PASSWORD='+password+'\n'
            +'MES_SNAPSHOT_ARTIFACT_PATH='+str(plan_path)+'\n')
    try:
        for mode,filename in (('--dry-run','dry-run.private.json'),('--apply','report.private.json')):
            container='intruoyi-route-correction-'+secrets.token_hex(8)
            command=['docker','run','--rm','--pull=never','--name',container,
                '--network','container:'+database['Id'],'--read-only','--cap-drop','ALL',
                '--security-opt','no-new-privileges','--tmpfs','/tmp:rw,nosuid,size=64m',
                '--env-file',str(credentials),'--mount','type=bind,src='+str(repair_root)+',dst=/runtime-reports',
                '--entrypoint','java',image,
                '-Dloader.main=cn.iocoder.yudao.module.mes.service.pro.route.MesRouteImportedSnapshotCorrectionCommand',
                '-cp','/yudao-server/app.jar','org.springframework.boot.loader.launch.PropertiesLauncher',
                '--plan=/runtime-reports/plan.private.json','--report=/runtime-reports/'+filename,mode]
            try:
                process=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
            except subprocess.TimeoutExpired:
                remote.run(['docker','rm','-f',container])
                raise RuntimeBlocked('Correction outcome uncertain; inspect sealed plan and database audit before any further action') from None
            report=json.loads((repair_root/filename).read_text('utf-8'))
            require(process.returncode==0 and report.get('status')==('READY' if mode=='--dry-run' else 'CORRECTED')
                    and report.get('planSha256')==payload['planSha256'] and report.get('rowCount')==5
                    and report.get('indexCount')==74 and report.get('updatedCount')==(0 if mode=='--dry-run' else 5),
                    'Correction command blocked; inspect private report and preserve original artifacts')
            (repair_root/filename).chmod(0o400)
    finally:
        credentials.unlink()
    verified = inspect_stopped_origin(profile,manifest,incident)
    snapshot_precheck(profile,manifest,migration_plan(profile,manifest,verified))
    return dict(status='CORRECTED',rowCount=5,indexCount=74,planSha256=payload['planSha256'],
                artifactPath=str(plan_path),reportSha256=file_sha(repair_root/'report.private.json'))


def upgrade_origin(profile, manifest):
    if manifest.get('testPreparation'):
        from test_preparation_agent import verify
        return verify(profile, manifest['testPreparation'], globals())['origin']
    incident = manifest.get('workflowPolicy', {}).get('stoppedOriginRecovery')
    return inspect_stopped_origin(profile, manifest, incident) if incident else observe(profile)


def preflight(profile, manifest):
    preparation = manifest.get('testPreparation')
    prepared_observation = None
    if preparation:
        from test_preparation_agent import verify
        prepared_observation = verify(profile, preparation, globals())['origin']
    validate_fenbeitong_profile(profile)
    validate_invoice_print_profile(profile)
    validate_onlyoffice_file_url(remote.inspect(profile['backend'])['Config'])
    if profile.get('environment') in ('test', 'prod', 'backup'):
        from release_runtime_metadata import read_environment
        read_environment(profile)
    runtime_recovery_policy(profile['environment'], manifest)
    from intruoyi_recovery_agent import inventory, validate_database_identity
    inventory(profile, globals())
    validate_database_identity(remote.sql(profile, 'SELECT DATABASE(),DEFAULT_CHARACTER_SET_NAME,DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=DATABASE();').split('\t'))
    if 'fenbeitongAssistantHost' in profile or 'invoiceVoucherPrintAssistantUrl' in profile:
        backend = remote.inspect(profile['backend'])
        command = ' '.join((backend['Config'].get('Entrypoint') or []) + (backend['Config'].get('Cmd') or []))
        require('JAVA_OPTS' in command, 'Registered backend launch command must consume JAVA_OPTS for assistant configuration')
    startup_timeout(profile)
    if not preparation:
        check_fence(profile)
    check_storage(profile, images_imported=True)
    require(manifest.get('maintenanceProtocol') == PROTOCOL, 'Candidate lacks verified IntRuoyi quiescent startup protocol')
    writers = profile.get('writers')
    require(profile.get('writerInventoryConfirmed') is True and isinstance(writers, list) and profile['backend'] in writers,
            'All database/background writer containers must be explicitly registered and confirmed')
    stopped_recovery = manifest.get('workflowPolicy', {}).get('stoppedOriginRecovery')
    stopped_observation = inspect_stopped_origin(profile,manifest,stopped_recovery) if stopped_recovery else None
    for name in writers + [profile['frontend']]:
        require(re.fullmatch('[A-Za-z0-9_.-]+', name), 'Invalid registered writer')
        require(remote.inspect(name)['State']['Running'] is (stopped_recovery is None and not preparation),
                'Registered writer state differs from the verified deployment origin')
    url = urlsplit(profile.get('acceptanceUrl', ''))
    require(url.scheme == 'http' and url.hostname == profile['host'] and url.port and url.port != urlsplit(profile['entryUrl']).port,
            'Explicit separate registered acceptanceUrl required')
    require(profile.get('acceptanceBindAddress') in ('0.0.0.0', '127.0.0.1', profile['host']), 'Explicit acceptance bind address required')
    require(re.fullmatch('[A-Za-z0-9_.-]+', profile.get('acceptanceFrontend', '')), 'Dedicated acceptance frontend container name required')
    # Inspect socket bindings on the actual host. Binding port 0 cannot prove availability of the requested port.
    if profile.get('environment') == 'rehearsal':
        gateway = remote.inspect('intruoyi-release-rehearsal-gateway')
        require(gateway['State']['Running'] and gateway['Config'].get('Labels', {}).get('intruoyi.release.rehearsal') == 'intruoyi-release-rehearsal',
                'Owned isolation ingress must be running')
    else:
        check_acceptance_port(profile['acceptanceBindAddress'], url.port)
    require(profile['acceptanceFrontend'] not in remote.run(['docker', 'ps', '-a', '--format', '{{.Names}}']).decode().splitlines(), 'Acceptance container name already exists; reconcile before deployment')
    if preparation:
        from test_preparation_agent import load, read_original
        reservation, preparation_root = load(profile, preparation)
        originals = read_original(profile, reservation, preparation_root)
        acceptance_spec(profile,stopped_origin=True,prepared_backend=originals[profile['backend']])
    elif stopped_recovery:
        acceptance_spec(profile,stopped_origin=True)
    else:
        acceptance_spec(profile)
    obs = prepared_observation or stopped_observation or observe(profile)
    plan = migration_plan(profile, manifest, obs)
    snapshot_checks = snapshot_precheck(profile, manifest, plan)
    return {'migrationAudit': audit_ledger(obs, manifest), 'plan': plan, 'acceptanceUrl': profile['acceptanceUrl'],
            'snapshotChecks': snapshot_checks}


def reviewed_snapshot_migrations(manifest):
    """Select the exact reviewed successor, never an arbitrary supersedes bypass."""
    migrations = manifest['migrations']
    identities = {ROUTE_SNAPSHOT_MIGRATION, ROUTE_LEGACY_MIGRATION, ROUTE_PROSPECTIVE_MIGRATION}
    matches = [item for item in migrations if item.get('migrationId') in identities]
    require(len({item['migrationId'] for item in matches}) == len(matches), 'Reviewed snapshot migration duplicated')
    for item in migrations:
        if identities.intersection(item.get('supersedes', [])):
            require((item.get('migrationId') == ROUTE_LEGACY_MIGRATION and
                     item.get('supersedes') == [ROUTE_SNAPSHOT_MIGRATION]) or
                    (item.get('migrationId') == ROUTE_PROSPECTIVE_MIGRATION and
                     item.get('supersedes') == [ROUTE_LEGACY_MIGRATION]), 'Unreviewed route snapshot supersession')
    for item in matches:
        validate_migration_handler(item)
    prospective = [item for item in matches if item['migrationId'] == ROUTE_PROSPECTIVE_MIGRATION]
    if prospective:
        require({item['migrationId'] for item in matches} == identities,
                'Original immutable route enforcement chain must remain in prospective package')
        triggers = [item for item in migrations if item.get('migrationId') == ROUTE_PROSPECTIVE_IDENTITY]
        require(len(triggers) == 1 and triggers[0].get('sha256') == ROUTE_PROSPECTIVE_IDENTITY_SHA256,
                'Reviewed prospective trigger source required')
        require(prospective[0].get('targetPreflight') == ROUTE_PROSPECTIVE_PREFLIGHT,
                'Reviewed prospective target preflight required')
        descriptor = manifest.get('databaseContract', {})
        require(descriptor.get('schemaVersion') == 'ApplicationDatabaseContract/v1' and
                [check for check in descriptor.get('checks', [])
                 if check.get('id') == ROUTE_PROSPECTIVE_CONTRACT['id']] == [ROUTE_PROSPECTIVE_CONTRACT],
                'Reviewed prospective database contract required')
        require([entry.get('sha256') for entry in manifest.get('files', [])
                 if entry.get('name') == ROUTE_PROSPECTIVE_CONTRACT['file']] == [ROUTE_PROSPECTIVE_CONTRACT['sha256']],
                'Prospective database contract must be bound to package files')
        return prospective
    successor = [item for item in matches if item['migrationId'] == ROUTE_LEGACY_MIGRATION]
    if successor:
        require(any(item['migrationId'] == ROUTE_SNAPSHOT_MIGRATION for item in matches),
                'Original immutable route enforcement must remain in successor package')
        return successor
    return matches


def snapshot_precheck(profile, manifest, plan):
    """Run the candidate's canonicalizer before stopping any business container."""
    selected = reviewed_snapshot_migrations(manifest)
    applied = {entry['migrationId'] for entry in plan if entry['action'] == 'APPLY'}
    if any(item['migrationId'] == ROUTE_PROSPECTIVE_MIGRATION for item in selected):
        require(not {ROUTE_SNAPSHOT_MIGRATION, ROUTE_LEGACY_MIGRATION}.intersection(applied),
                'Superseded route enforcement cannot execute')
        item = selected[0]
        entries = [entry for entry in plan if entry['migrationId'] == ROUTE_PROSPECTIVE_MIGRATION]
        require(len(entries) == 1 and entries[0]['action'] in ('APPLY', 'SKIP_ALREADY_APPLIED'),
                'Prospective migration must apply or have ledger proof')
        root = directory(profile, manifest['releaseTag'])
        from ops.release.release_database_contract import validate_package
        validate_package(root, manifest)
        run_target_preflight(profile, root, item, item['targetPreflight'])
        if entries[0]['action'] == 'SKIP_ALREADY_APPLIED':
            verify_database_contract(profile, root, 'prospective-precheck', manifest)
        return [dict(migrationId=ROUTE_PROSPECTIVE_MIGRATION, status='PASS',
                     mode='STRUCTURAL_PREFLIGHT', historicalSnapshotsRewritten=False)]
    if any(item['migrationId'] == ROUTE_LEGACY_MIGRATION for item in selected):
        require(ROUTE_SNAPSHOT_MIGRATION not in applied, 'Superseded route enforcement cannot execute')
    # Recheck snapshots imported after the schema migration; never repeat BACKFILL.
    return [run_snapshot_cli(profile, directory(profile, manifest['releaseTag']), manifest, item, 'PRECHECK')
            for item in selected]


def run_snapshot_cli(profile, root, manifest, migration, mode, recovery=None):
    validate_migration_handler(migration)
    require(migration.get('approvedHook') in ROUTE_SNAPSHOT_HOOKS and mode in ('PRECHECK', 'BACKFILL', 'READINESS'),
            'Reviewed route snapshot hook and explicit mode required')
    if mode != 'PRECHECK':
        require_migration_maintenance(profile, root, recovery)
    staged = json.loads((root/'stage-verified.json').read_text())
    require(staged['manifestSha256'] == package_identity(manifest), 'Route snapshot hook staged package identity differs')
    image = manifest['images']['backend']['id']
    require(re.fullmatch('sha256:[a-f0-9]{64}', image), 'Pinned candidate backend image required for snapshot hook')
    require(remote.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image]).decode().strip() == image,
            'Route snapshot candidate image identity differs')
    database = remote.inspect(profile['database'])
    require(database['State']['Running'] and re.fullmatch('[a-f0-9]{64}', database['Id']), 'Registered database is not running')
    environment = dict(value.split('=', 1) for value in database['Config']['Env'])
    name = environment.get('MYSQL_DATABASE')
    require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_-]+', name), 'Explicit safe target database required')
    if environment.get('MYSQL_ROOT_PASSWORD_FILE'):
        password = remote.run(['docker', 'exec', profile['database'], 'cat', environment['MYSQL_ROOT_PASSWORD_FILE']]).decode().rstrip('\r\n')
    else:
        password = environment.get('MYSQL_ROOT_PASSWORD')
    require(isinstance(password, str) and password and not any(char in password for char in '\r\n\0'),
            'Supported private database credential source required for snapshot CLI')
    operation = secrets.token_hex(12)
    report_root = root/('snapshot-'+mode.lower()+'-'+operation)
    report_root.mkdir(mode=0o700)
    credential_path = report_root/'jdbc.private.env'
    descriptor = os.open(str(credential_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        stream.write('MES_SNAPSHOT_JDBC_URL=jdbc:mysql://127.0.0.1:3306/'+name+'?useSSL=false&allowPublicKeyRetrieval=true\n'
                     'MES_SNAPSHOT_JDBC_USER=root\nMES_SNAPSHOT_JDBC_PASSWORD='+password+'\n')
    expected = dict(mode=mode, releaseTag=manifest['releaseTag'], migrationId=migration['migrationId'], imageId=image,
                    operationId=operation, packageIdentity=package_identity(manifest), targetDatabase=name)
    container = 'intruoyi-snapshot-'+operation
    command = ['docker', 'run', '--rm', '--pull=never', '--name', container,
               '--network', 'container:'+database['Id'], '--read-only', '--cap-drop', 'ALL',
               '--security-opt', 'no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,size=64m',
               '--env-file', str(credential_path), '--mount', 'type=bind,src='+str(report_root)+',dst=/runtime-reports',
               '--entrypoint', 'java', image,
               '-Dloader.main=cn.iocoder.yudao.module.mes.service.pro.route.MesRouteSnapshotMigrationCli',
               '-cp', '/yudao-server/app.jar', 'org.springframework.boot.loader.launch.PropertiesLauncher',
               '--mode='+mode, '--report=/runtime-reports/report.json', '--release-tag='+expected['releaseTag'],
               '--migration-id='+expected['migrationId'], '--image-id='+image, '--operation-id='+operation,
               '--package-identity='+expected['packageIdentity']]
    try:
        try:
            process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        except subprocess.TimeoutExpired:
            # Terminate only this invocation's owned standalone CLI, never a business container.
            remote.run(['docker', 'rm', '-f', container])
            raise RuntimeBlocked('Route snapshot CLI timed out; owned CLI stopped, no readiness granted') from None
    finally:
        credential_path.unlink()
    report_path = report_root/'report.json'
    require(report_path.is_file() and not report_path.is_symlink() and report_path.stat().st_size <= 1024*1024,
            'Route snapshot CLI did not return a bounded report; raw process output is not exposed')
    report_path.chmod(0o600)
    try:
        report = json.loads(report_path.read_text('utf-8'))
    except (ValueError, UnicodeError):
        raise RuntimeBlocked('Route snapshot CLI report is not valid JSON') from None
    report = validate_snapshot_cli_report(report, expected, process.returncode)
    evidence = dict(expected, reportSha256=file_sha(report_path), reportPath=str(report_path),
                    databaseContainerId=database['Id'], status=report['status'], scannedCount=report.get('scannedCount'),
                    updatedCount=report.get('updatedCount'), blockerCount=report.get('blockerCount'))
    private_json(report_root/'binding.json', evidence)
    reasons = sorted({entry['reasonCode'] for entry in report.get('blockers', [])})
    if report.get('errorCode'):
        reasons.append(report['errorCode'])
    require(report['status'] == 'READY', 'Route snapshot '+mode+' blocked: count='+str(report.get('blockerCount', 'unknown'))+
            '; reasons='+','.join(reasons)+'; report='+str(report_path))
    return evidence


def require_migration_maintenance(profile, root, recovery):
    if recovery and recovery.get('mode') == 'external':
        record = root/'external-recovery.private.json'
        require(profile['environment'] == 'prod' and recovery.get('operatorConfirmed') is True
                and recovery.get('releaseTag') == root.name and recovery.get('originFingerprint')
                and re.fullmatch('[0-9a-f]{64}', recovery.get('packageIdentity', ''))
                and record.is_file() and not record.is_symlink() and json.loads(record.read_text()) == recovery,
                'Bound external production recovery acknowledgement required for reviewed migration')
    else:
        require(recovery and database_snapshot_path(root, recovery).name in DATABASE_SNAPSHOT_NAMES
                and re.fullmatch('[0-9a-f]{64}', recovery.get('sha256',''))
                and (root/'recovery-record.private.json').is_file(), 'Completed recovery record required for reviewed migration')
    check_fence(profile)
    require(all(not remote.inspect(name)['State']['Running'] for name in profile['writers']),
            'Writer restarted before reviewed migration')


def verify_superseded_test_stop(profile, payload):
    """Read-only proof for the specific stop-before-checkpoint incident class."""
    from operation_journal import inspect as inspect_operation
    require(profile['environment'] == 'test', 'Historical stop reconciliation is test-only')
    root = directory(profile, payload['releaseTag'])
    receipt = inspect_operation(profile, payload['originalOperationId'], payload['originalJobId'])
    require(receipt.get('status') == 'failed' and receipt.get('worker') == 'stopped'
            and receipt.get('action') == 'deploy', 'Original failed deployment worker must be stopped')
    progress = json.loads((root/'deployment-progress.private.json').read_text())
    require(progress.get('jobId') == payload['originalJobId'] and progress.get('releaseTag') == payload['releaseTag']
            and progress.get('phase') == 'failed', 'Original deployment progress differs')
    require((root/'stage-verified.json').is_file() and (root/'application-before-stop.private.json').is_file(),
            'Original staged candidate and pre-stop capture required')
    forbidden = ('recovery-record.private.json', 'external-recovery.private.json', 'recovery-containers.private.json',
                 'deployment-pending.json', 'business-opened.private.json', 'runtime-opening-pending.private.json')
    require(not any((root/name).exists() for name in forbidden)
            and not any(p.name != 'application-before-stop.private.json' for p in root.glob('*-before-*.private.json'))
            and not any(root.glob('recovery-*')),
            'Checkpoint, migration or candidate replacement evidence prevents stop-only reconciliation')
    require(remote.sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='" + payload['releaseTag'] + "';") == '0',
            'Original candidate has migration ledger effects')
    originals = json.loads((root/'application-before-stop.private.json').read_text())
    resumed = {}
    def utc_time(value):
        require(value.endswith('Z') or value.endswith('+00:00'), 'Original incident timestamp must be UTC')
        value = value[:-1] if value.endswith('Z') else value[:-6]
        value = re.sub(r'(\.\d{6})\d*$', r'\1', value)
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%S.%f').replace(tzinfo=timezone.utc)
    failed_at = utc_time(progress['observedAt'])
    for role in ('backend', 'frontend'):
        old = originals[role]
        current = remote.inspect(old['Id'])
        require(current['Id'] == old['Id'] and current['Image'] == old['Image'], 'Original container identity differs')
        started = utc_time(current['State']['StartedAt'])
        require(started > failed_at, 'Original container has no post-failure resumption evidence')
        resumed[role] = dict(id=current['Id'], image=current['Image'], resumedAt=current['State']['StartedAt'])
    observation = observe(profile)
    require(observation.get('fingerprint') == payload['expectedFingerprint']
            and observation.get('releaseTag') == payload['successor']['releaseTag']
            and observation.get('images') == payload['expectedImages']
            and observation.get('backendHealth', {}).get('status') == 'UP'
            and observation.get('frontendHttpStatus') == 200 and observation.get('maintenance') is False
            and observation.get('readOnly') == dict(read_only=False, super_read_only=False),
            'Verified current successor changed or is not healthy/open')
    return dict(verified=True, originalJobId=payload['originalJobId'], operationId=payload['originalOperationId'],
                successor=payload['successor'], fingerprint=observation['fingerprint'], originalContainers=resumed,
                preStopCaptureSha256=file_sha(root/'application-before-stop.private.json'), mutations=False)


def stop_writers(profile):
    names = list(dict.fromkeys([profile['frontend']] + profile['writers']))
    for name in names:
        remote.run(['docker', 'stop', '--time', '90', name], timeout=120)
        state = remote.inspect(name)['State']
        require(not state['Running'] and state['ExitCode'] != 137, 'Writer did not stop gracefully: ' + name)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.INNODB_TRX;') == '0':
            return
        time.sleep(1)
    raise RuntimeBlocked('Database transactions still active; SQL migration refused')


def backup(profile, root):
    check_storage(profile, images_imported=True)
    database = profile['database']
    # Credentials are expanded only in the existing container shell.
    env = dict(v.split('=', 1) for v in remote.inspect(database)['Config']['Env'])
    if 'MYSQL_ROOT_PASSWORD_FILE' in env:
        auth = 'export MYSQL_PWD="$(cat "$MYSQL_ROOT_PASSWORD_FILE")"; '
    elif env.get('MYSQL_ROOT_PASSWORD'):
        auth = 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; '
    else:
        raise RuntimeBlocked('Root credential source not configured')
    require(not any((root/name).exists() for name in DATABASE_SNAPSHOT_NAMES),
            'Recovery snapshot already exists; reconcile earlier operation')
    return capture_sql_snapshot(['docker', 'exec', database, 'sh', '-c', auth +
        'exec mysqldump -uroot --single-transaction --routines --events --triggers --hex-blob --set-gtid-purged=OFF "$MYSQL_DATABASE"'],
        root/'recovery.sql.gz')


def clone_config(original, image, maintenance=None):
    config = copy.deepcopy(original['Config'])
    config['Image'] = image
    if maintenance is not None:
        # Environment is private, retained entirely on host. Property is explicit and overrides profile defaults.
        environment = [v for v in config['Env'] if not v.startswith('INTRUOYI_RELEASE_MAINTENANCE=')]
        environment.append('INTRUOYI_RELEASE_MAINTENANCE=' + str(maintenance).lower())
        config['Env'] = environment
    config['HostConfig'] = copy.deepcopy(original['HostConfig'])
    config['HostConfig'].pop('ContainerIDFile', None)
    endpoints = {}
    for name, entry in original['NetworkSettings']['Networks'].items():
        if name in ('host', 'none'):
            continue
        endpoint = {}
        if name != 'bridge':
            # Stopped containers may have no observed IPAddress while their
            # explicitly assigned addresses remain in IPAMConfig.
            if entry.get('IPAMConfig') is not None:
                endpoint['IPAMConfig'] = copy.deepcopy(entry['IPAMConfig'])
            elif entry.get('IPAddress') and name == config['HostConfig'].get('NetworkMode',name):
                endpoint['IPAMConfig'] = {'IPv4Address': entry['IPAddress']}
            if entry.get('Aliases'):
                endpoint['Aliases'] = entry['Aliases']
        endpoints[name] = endpoint
    if endpoints:
        config['NetworkingConfig'] = {'EndpointsConfig': endpoints}
    return config


def validate_fenbeitong_profile(profile):
    if 'fenbeitongAssistantHost' not in profile and 'fenbeitongAssistantUrl' not in profile:
        return
    require(profile.get('environment') in ('test', 'prod', 'backup'),
            'Fenbeitong endpoint requires an explicit business target')
    url = profile.get('fenbeitongAssistantUrl')
    require(isinstance(url, str) and re.fullmatch(r'https?://[A-Za-z0-9.-]+:18734/?', url),
            'Fenbeitong public URL must be an explicit HTTP(S) root endpoint on port 18734')
    require(urlsplit(url).hostname == profile.get('host'),
            'Fenbeitong public endpoint must match the registered target host')
    require(isinstance(profile.get('fenbeitongAssistantHost'), str)
            and re.fullmatch(r'[A-Za-z0-9.-]+', profile['fenbeitongAssistantHost']),
            'Fenbeitong requires a valid registered internal assistant host')


def configure_fenbeitong(config, profile):
    """Keep browser and internal assistant addresses explicit and independent."""
    validate_fenbeitong_profile(profile)
    if 'fenbeitongAssistantHost' not in profile:
        return
    host = profile['fenbeitongAssistantHost']
    env = dict(item.split('=', 1) for item in config['Env'])
    for suffix, value in [('assistant-host', host), ('public-url', profile['fenbeitongAssistantUrl'])]:
        property_name = 'yudao.erp.fenbeitong-assistant.' + suffix
        for key, prefix in [('INTRUOYI_EXTRA_ARGS', '--'), ('ARGS', '--'), ('JAVA_OPTS', '-D')]:
            pattern = r'(?<!\S)' + re.escape(prefix + property_name + '=') + r'\S+'
            if key in env or key == 'JAVA_OPTS':
                env[key] = re.sub(pattern, '', env.get(key, '')).strip()
        env['JAVA_OPTS'] = (env['JAVA_OPTS'] + ' -D' + property_name + '=' + value).strip()
    config['Env'] = [key + '=' + value for key, value in env.items()]


def validate_invoice_print_profile(profile):
    if 'invoiceVoucherPrintAssistantUrl' not in profile:
        return
    require(profile.get('environment') in ('test', 'prod', 'backup'),
            'Invoice print endpoint requires an explicit business target')
    url = profile['invoiceVoucherPrintAssistantUrl']
    require(isinstance(url, str) and re.fullmatch(r'https?://[A-Za-z0-9.-]+:18733/?', url),
            'Invoice print public URL must be an explicit HTTP(S) root endpoint on port 18733')
    require(urlsplit(url).hostname == profile.get('host'),
            'Invoice print public endpoint must match the registered target host')


def configure_invoice_print(config, profile):
    validate_invoice_print_profile(profile)
    if 'invoiceVoucherPrintAssistantUrl' not in profile:
        return
    property_name = 'yudao.erp.invoice-voucher-print-assistant.public-url'
    env = dict(item.split('=', 1) for item in config['Env'])
    # Remove prior CLI overrides so the reviewed JVM property is authoritative.
    for key, prefix in (('INTRUOYI_EXTRA_ARGS', '--'), ('ARGS', '--'), ('JAVA_OPTS', '-D')):
        value = env.get(key, '')
        pattern = r'(?<!\S)' + re.escape(prefix + property_name + '=') + r'\S+'
        cleaned = re.sub(pattern, '', value).strip()
        if key in env or key == 'JAVA_OPTS':
            env[key] = cleaned
    env['JAVA_OPTS'] = (env['JAVA_OPTS'] + ' -D' + property_name + '=' +
                        profile['invoiceVoucherPrintAssistantUrl']).strip()
    config['Env'] = [key + '=' + value for key, value in env.items()]


def validate_onlyoffice_file_url(config):
    """Reject development-only file origins before inheriting server settings."""
    property_name = 'yudao.dcc.preview.onlyoffice.public-file-base-url'
    env = dict(item.split('=', 1) for item in config.get('Env', []))
    values = []
    if 'DCC_ONLYOFFICE_PUBLIC_FILE_BASE_URL' in env:
        values.append(env['DCC_ONLYOFFICE_PUBLIC_FILE_BASE_URL'])
    for value in [*(env.get(key, '') for key in ('ARGS', 'INTRUOYI_EXTRA_ARGS', 'JAVA_OPTS',
                                                'JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS')),
                  *(config.get('Entrypoint') or []), *(config.get('Cmd') or [])]:
        values.extend(re.findall(r'(?:--|-D)' + re.escape(property_name) + r'=([^\s]+)', value))
    for value in values:
        url = urlsplit(value)
        require(url.scheme in ('http', 'https') and url.hostname and not url.username and not url.password
                and url.path in ('', '/') and not url.query and not url.fragment,
                'OnlyOffice file origin must be an explicit HTTP(S) origin')
        host = url.hostname.lower().rstrip('.')
        require(host not in ('host.docker.internal', 'localhost', '0.0.0.0', '::'),
                'OnlyOffice server file origin points to a development or loopback host')
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        require(address is None or not address.is_loopback,
                'OnlyOffice server file origin points to a loopback address')
    require(len(set(value.rstrip('/') for value in values)) <= 1,
            'OnlyOffice file origins conflict across backend launch configuration')


def preserve_stopped_networks(stopped, before):
    require(not stopped['State']['Running'] and stopped['Id']==before['Id']
            and stopped['Image']==before['Image'], 'Pre-stop container identity changed')
    current=stopped['NetworkSettings']['Networks']
    observed=before['NetworkSettings']['Networks']
    require(set(current)==set(observed) and all(
        current[name].get('NetworkID')==entry.get('NetworkID') for name,entry in observed.items()),
        'Pre-stop network identity changed')
    result=copy.deepcopy(stopped)
    result['NetworkSettings']['Networks']=copy.deepcopy(observed)
    return result


def online_site(profile, root, original, config, tag):
    """Bind a new immutable site file, retaining the previous site's rollback mount."""
    labels = config.get('Labels') or {}
    if profile.get('environment') != 'test' or 'intruoyi.online.port' not in labels:
        return
    old = labels['intruoyi.online.tag']
    port = int(labels['intruoyi.online.port'])
    require(re.fullmatch(r'\d{4}(-\d{2}){5}', old) and port in range(39101,39108)
            and labels['intruoyi.online.role'] == 'frontend', 'Invalid private TEST listener')
    source, = [m for m in original['Mounts'] if m['Destination']=='/etc/nginx/conf.d/default.conf']
    path = Path(source['Source'])
    require(path.is_file() and not path.is_symlink() and path.resolve() == path
            and Path(profile.get('operationLockRoot',profile['stagingRoot'])) in path.parents and source['RW'] is False
            and config['HostConfig']['Binds'] == [str(path)+':/etc/nginx/conf.d/default.conf:ro'],
            'Private site mount changed')
    site = path.read_text('utf-8')
    header = 'add_header X-Intruoyi-Release "'+old+'"'
    require(site.count(header) == 1 and 'listen 127.0.0.1:'+str(port)+';' in site, 'Private site identity changed')
    target = root/'private-site.conf'
    with target.open('x',encoding='utf-8') as stream:
        os.chmod(str(target),0o600)
        stream.write(site.replace(header, 'add_header X-Intruoyi-Release "'+tag+'"'))
    config['HostConfig']['Binds'] = [str(target)+':/etc/nginx/conf.d/default.conf:ro']
    labels['intruoyi.online.tag'] = tag
    return dict(source, Source=str(target))


def align_test_gateway(profile, root, candidate):
    if profile.get('environment') != 'test' or not (root/'private-site.conf').is_file():
        return
    import online
    base = Path(profile.get('operationLockRoot',profile['stagingRoot']))/'.online-test'
    require((base/'gateway.private.json').is_file(), 'Registered TEST gateway required')
    front, _ = online.original(globals(),profile,base)
    saved = json.loads((root/'frontend-before-initial.private.json').read_text())
    labels = saved['Config']['Labels']
    port = int(labels['intruoyi.online.port'])
    ip = registered_backend_address(profile,remote.inspect(profile['backend']))
    master = (base/'original.conf').read_bytes()
    def versioned(tag):
        return master.replace(b'include /etc/nginx/conf.d/*.conf;', online.gateway(port,ip,tag).encode())
    old = versioned(labels['intruoyi.online.tag'])
    new = versioned(candidate['releaseTag'])
    current = remote.run(['docker','exec',front['Id'],'cat',online.MASTER])
    require(current in (old,new), 'Registered TEST gateway changed')
    if current != new:
        online.reload_site(globals(),front,new,old,candidate['releaseTag'],profile['entryUrl'],root)


def replace(profile, root, role, image, tag, maintenance=None, snapshot_suffix='initial', before_stop=None, detached=None):
    name = profile[role]
    if detached is not None:
        require(role == 'backend' and profile['environment']=='test' and maintenance is True
                and snapshot_suffix=='initial' and before_stop is None, 'Invalid detached switch')
        verify_detached_backend(detached, remote.inspect(name+'-before-'+tag))
        original = detached
    else:
        original = remote.inspect(name)
    require(not original['State']['Running'], 'Original application must be stopped before replacement')
    if before_stop is not None:
        original=preserve_stopped_networks(original,before_stop)
    if detached is None:
        private_json(root / (role + '-before-' + snapshot_suffix + '.private.json'), original)
    config = clone_config(original, image, maintenance)
    removed_program_mounts = set()
    if role == 'backend':
        # A new full image must supply its own JAR. Old patch files remain
        # referenced by the retained original container for explicit recovery.
        patched = bool((config.get('Labels') or {}).get(BACKEND_PATCH_LABEL+'root'))
        config = full_release_config(config)
        if patched:
            removed_program_mounts = set(PATHS.values())
            image_config=json.loads(remote.run(['docker','image','inspect',image]))[0]['Config']
            for field in ('Entrypoint','Cmd','WorkingDir'):
                config[field]=image_config.get(field)
        configure_fenbeitong(config, profile)
        configure_invoice_print(config, profile)
        validate_onlyoffice_file_url(config)
    # An unmounted default.conf would otherwise be replaced by the generic image config.
    if role == 'frontend' and not any(m['Destination'] == '/etc/nginx/conf.d/default.conf' for m in original['Mounts']):
        nginx = root / 'nginx.conf'
        remote.run(['docker', 'cp', name + ':/etc/nginx/conf.d/default.conf', str(nginx)])
        nginx.chmod(0o600)
        config['HostConfig']['Binds'] = (config['HostConfig'].get('Binds') or []) + [str(nginx) + ':/etc/nginx/conf.d/default.conf:ro']
    site = online_site(profile,root,original,config,tag) if role == 'frontend' else None
    if role == 'backend' and profile.get('environment')=='test' and 'intruoyi.online.tag' in (config.get('Labels') or {}):
        config['Labels']['intruoyi.online.tag'] = tag
    if detached is None:
        retained = name + '-before-' + tag
        docker('POST', '/containers/' + quote(name) + '/rename?name=' + quote(retained))
        for network in original['NetworkSettings']['Networks']:
            if network not in ('host', 'none'):
                docker('POST', '/networks/' + quote(network) + '/disconnect', {'Container': original['Id'], 'Force': True})
    created = docker('POST', '/containers/create?name=' + quote(name), config)
    actual = remote.inspect(created['Id'])
    require(actual['Image'] == image and actual['HostConfig']['PortBindings'] == original['HostConfig']['PortBindings'], 'Replacement identity/ports differ')
    mounts = [site if site and m['Destination']==site['Destination'] else m for m in original['Mounts']]
    require({json.dumps(m, sort_keys=True) for m in mounts if m['Destination'] not in removed_program_mounts} <=
            {json.dumps(m, sort_keys=True) for m in actual['Mounts']}, 'Replacement lost or changed a runtime mount')
    require(not any(m['Destination'] in removed_program_mounts for m in actual['Mounts']), 'Full release still masks the new image JAR')
    return created['Id']


def repair_assistant_configuration(profile, payload):
    """Apply the registered endpoint to the installed test candidate, without SQL."""
    require(profile['environment'] == 'test', 'Configuration repair is restricted to the test candidate')
    root = directory(profile, payload['releaseTag'])
    require(re.fullmatch(r'JOB-[a-f0-9]{10}', payload.get('repairJobId', '')), 'Explicit configuration repair identity required')
    progress = json.loads((root/'deployment-progress.private.json').read_text())
    require(progress['jobId'] == payload['originalDeploymentJobId'] and progress['phase'] == 'succeeded',
            'Completed original deployment receipt required')
    observation = observe(profile)
    require(observation['releaseTag'] == payload['releaseTag'] and observation['images']['backend'] == payload['imageId']
            and observation['maintenance'] is False, 'Installed open candidate identity differs')
    original = remote.inspect(profile['backend'])
    require('JAVA_OPTS' in ' '.join((original['Config'].get('Entrypoint') or []) + (original['Config'].get('Cmd') or [])),
            'Backend launch command does not consume JAVA_OPTS')
    config = clone_config(original, payload['imageId'], False)
    configure_fenbeitong(config, profile)
    private_json(root/('assistant-connection-'+payload['repairJobId']+'-before.private.json'), original)
    remote.run(['docker','stop','--time','90',profile['backend']], timeout=120)
    require(not remote.inspect(profile['backend'])['State']['Running'], 'Original backend did not stop')
    retained = profile['backend'] + '-before-assistant-' + payload['repairJobId']
    docker('POST', '/containers/' + quote(profile['backend']) + '/rename?name=' + quote(retained))
    for network in original['NetworkSettings']['Networks']:
        if network not in ('host','none'):
            docker('POST','/networks/'+quote(network)+'/disconnect',{'Container':original['Id'],'Force':True})
    created = docker('POST', '/containers/create?name=' + quote(profile['backend']), config)
    docker('POST','/containers/'+quote(created['Id'])+'/start')
    result = health(profile, payload['releaseTag'], False)
    private_json(root/('assistant-connection-'+payload['repairJobId']+'-repaired.private.json'), dict(originalDeploymentJobId=payload['originalDeploymentJobId'],
        previousContainerId=original['Id'], containerId=created['Id'], imageId=payload['imageId'],
        assistantHost=profile['fenbeitongAssistantHost'], databaseChanged=False, health=result))
    return dict(imageId=payload['imageId'], containerId=created['Id'], databaseChanged=False, health=result)


def acceptance_frontend(profile, root, resume=False):
    original = remote.inspect(profile['frontend'])
    spec = acceptance_spec(profile)
    path = root / 'acceptance-nginx.conf'
    if resume:
        receipt=json.loads((root/'receipt.private.json').read_text())
        require(receipt['phase']=='restoring-program' and root.name=='recovery-'+receipt['jobId'],
                'Recovery acceptance continuation requires its replacement journal')
    if resume and path.exists():
        require(not path.is_symlink() and path.read_text()==spec['nginx'], 'Recovery acceptance configuration changed')
    else:
        descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as output:
            output.write(spec['nginx'])
    # Formal/test ingress is explicitly host-networked. An internal backend
    # bridge cannot publish host ports. Isolated rehearsal retains bridge:80.
    config = copy.deepcopy(original['Config'])
    config['Image'] = original['Image']
    config['Labels'] = dict(config.get('Labels') or {}, **{'intruoyi.release.acceptance': 'true'})
    if resume:
        config['Labels']['intruoyi.release.acceptance.recovery']=receipt['jobId']
    config['ExposedPorts'] = {'80/tcp': {}}
    config['HostConfig'] = {'NetworkMode': spec['network'], 'Binds': [str(path) + ':/etc/nginx/conf.d/default.conf:ro'],
                          'PortBindings': {},
                          'RestartPolicy': {'Name': 'no'}}
    if profile.get('environment') == 'rehearsal':
        config['NetworkingConfig'] = {'EndpointsConfig': {spec['network']: {}}}
    existing=[]
    if resume:
        existing=[item for item in docker('GET','/containers/json?all=1')
                  if '/'+profile['acceptanceFrontend'] in item.get('Names',[])]
        require(len(existing)<=1, 'Ambiguous recovery acceptance container')
    if existing:
        actual=remote.inspect(existing[0]['Id'])
        require(actual['Image']==config['Image'] and actual['Config'].get('Labels')==config['Labels']
                and actual['HostConfig']['NetworkMode']==spec['network']
                and actual['HostConfig'].get('Binds')==config['HostConfig']['Binds'],
                'Recovery acceptance container belongs to another configuration')
        created={'Id':actual['Id']}
    else:
        created = docker('POST', '/containers/create?name=' + quote(profile['acceptanceFrontend']), config)
    if not existing or not actual['State']['Running']:
        docker('POST', '/containers/' + created['Id'] + '/start')
    return created['Id']


def startup_timeout(profile):
    value = profile.get('startupTimeout', 600)
    require(type(value) in (int, float) and math.isfinite(value) and value > 0,
            'startupTimeout must be an explicit positive finite number of seconds')
    return value


class ActivationFailed(RuntimeBlocked):
    pass


def health(profile, tag, maintenance, through_acceptance=False, expected_gxp_mode=None, expected_protocol=None):
    entry = verification_entry(profile, maintenance, through_acceptance)
    deadline = time.monotonic() + startup_timeout(profile)
    last_error = 'No observation attempted'
    while time.monotonic() < deadline:
        try:
            with urlopen(entry + '/release-info.json', timeout=5) as response:
                metadata = json.load(response)
                require(response.status == 200 and metadata.get('baseReleaseTag',metadata['releaseTag']) == tag, 'Frontend releaseTag mismatch')
            backend_url = 'http://' + registered_backend_address(profile, remote.inspect(profile['backend'])) + ':48081'
            with urlopen(backend_url + '/actuator/release', timeout=5) as response:
                state = json.load(response)
            if state.get('activationState') == 'failed':
                raise ActivationFailed('Backend activation failed; public entry remains closed; operational reconciliation required')
            validate_release_state(state, tag, maintenance, expected_protocol)
            if expected_gxp_mode is not None:
                validate_gxp_runtime(state, expected_gxp_mode)
            with urlopen(backend_url + '/actuator/health', timeout=5) as response:
                require(json.load(response).get('status') == 'UP', 'Backend database health not UP')
            return {'releaseTag': tag, 'maintenance': maintenance, 'entryUrl': entry, 'writerControls': state}
        except ActivationFailed:
            raise
        except Exception as error:
            last_error = str(error) if isinstance(error, RuntimeBlocked) else type(error).__name__ + (':' + str(error.code) if hasattr(error, 'code') else '')
            time.sleep(2)
    raise RuntimeBlocked('Runtime verification timed out; last error: ' + last_error)


def deploy(profile, manifest):
    preparation = manifest.get('testPreparation')
    require(isinstance(manifest.get('databaseContract'), dict), 'Database contract required; rebuild old package for forward deployment')
    recovery_mode = runtime_recovery_policy(profile['environment'], manifest)
    gxp_release_mode(manifest)
    preflight(profile, manifest)
    root = directory(profile, manifest['releaseTag'])
    require((root / 'stage-verified.json').is_file(), 'Immutable package not staged')
    staged = json.loads((root / 'stage-verified.json').read_text())
    require(staged['manifestSha256'] == package_identity(manifest), 'Staged manifest identity differs')
    verify_files(root, staged['files'])
    from ops.release.release_database_contract import validate_package
    validate_package(root, manifest)
    for role in ('backend', 'frontend'):
        image = manifest['images'][role]['id']
        require(remote.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image]).decode().strip() == image, 'Candidate image not loaded')
    expected_schema = manifest.get('expectedSchemaSha256')
    validate_expected_schema(profile['environment'], expected_schema, manifest.get('workflowPolicy'))
    obs = upgrade_origin(profile, manifest)
    plan = migration_plan(profile, manifest, obs)
    validate_direct_target_origin(profile, manifest, obs, plan)
    if not preparation:
        check_fence(profile)
    staged_capacity(profile,root,manifest,staged)
    if profile.get('registeredOperationalEvents') is not None:
        # Persist the complete reviewed identity before stopping any writer.
        private_json(root/'registered-events-basis.private.json',dict(
            releaseTag=manifest['releaseTag'],packageIdentity=package_identity(manifest),
            observation=obs['operationalEventProof']))
    if preparation:
        from test_preparation_agent import load, read_original
        reservation, preparation_root = load(profile, preparation)
        originals = read_original(profile, reservation, preparation_root)
        before_stop = {role: originals[profile[role]] for role in ('backend','frontend')}
    else:
        before_stop={role:remote.inspect(profile[role]) for role in ('backend','frontend')}
    if profile['environment']=='prod':
        from release_backup_source import preflight as source_preflight
        source_preflight(profile,run=remote.run,inspect=remote.inspect)
    private_json(root/'application-before-stop.private.json',before_stop)
    if preparation:
        from test_preparation_agent import bind
        recovery = bind(profile, manifest, root, globals())
    else:
        stop_writers(profile)
    if preparation:
        from release_capacity import verify_checkpoint_budget
        verify_checkpoint_budget(profile,root)
        check_storage(profile,images_imported=True)
    elif recovery_mode == 'external':
        recovery = dict(mode='external', policyVersion=manifest['workflowPolicy']['version'],
                        releaseTag=manifest['releaseTag'], packageIdentity=package_identity(manifest),
                        originFingerprint=obs['fingerprint'], operatorConfirmed=True,
                        note=manifest['workflowPolicy']['note'])
        # This records responsibility, never claims an external backup was
        # inspected or fabricates a restorable Spug checkpoint.
        private_json(root/'external-recovery.private.json', recovery)
    else:
        from intruoyi_recovery_agent import capture
        recovery = capture(profile, root, manifest, obs, globals())
        from release_capacity import verify_checkpoint_budget
        verify_checkpoint_budget(profile,root)
        check_storage(profile,images_imported=True)
    # Repeat against stopped writers, immediately before any SQL mutation.
    stopped_origin = observe(profile)
    plan = migration_plan(profile, manifest, stopped_origin)
    validate_direct_target_origin(profile, manifest, stopped_origin, plan, quiescent=True)
    apply_migration_plan(profile, root, manifest, plan, recovery=recovery)
    persist_gxp_release_mode(profile, manifest)
    # Later data migrations must not invalidate identities verified by an earlier
    # hook. This is a check only: failure keeps writers stopped, without repair.
    terminal_snapshot_readiness(profile, root, manifest, recovery)
    verify_database_contract(profile, root, 'after-migrations', manifest)
    actual_schema = observe(profile)['schemaSha256']
    require(not expected_schema or actual_schema == expected_schema, 'Actual upgraded schema differs from verified upgrade basis; applications remain stopped')
    replace(profile, root, 'backend', manifest['images']['backend']['id'], manifest['releaseTag'], True, before_stop=before_stop['backend'])
    replace(profile, root, 'frontend', manifest['images']['frontend']['id'], manifest['releaseTag'], before_stop=before_stop['frontend'])
    docker('POST', '/containers/' + quote(profile['backend']) + '/start')
    acceptance_frontend(profile, root)
    verified_health = health(profile, manifest['releaseTag'], True, expected_protocol=PROTOCOL)
    validate_gxp_runtime(verified_health['writerControls'], gxp_release_mode(manifest))
    private_json(root / 'deployment-pending.json', {'releaseTag': manifest['releaseTag'], 'images': manifest['images'], 'maintenanceProtocol': PROTOCOL, 'releaseSettings': manifest['releaseSettings']})
    # Test users need the normal write path before functional acceptance. Formal
    # targets and the isolated rehearsal retain their explicit acceptance gate.
    result = reopen(profile) if profile['environment'] == 'test' else observe(profile)
    if preparation:
        from test_preparation_agent import released
        released(profile, preparation)
    if profile['environment'] != 'test':
        result['verifiedHealth'] = verified_health
    result['externalRecovery' if recovery_mode == 'external' else 'recoveryPoint'] = recovery
    result['schemaSha256'] = actual_schema
    return result


def validate_direct_target_origin(profile, manifest, observation, plan, quiescent=False):
    policy = manifest.get('workflowPolicy')
    if policy is None or profile['environment'] not in ('prod', 'backup'):
        return
    runtime_recovery_policy(profile['environment'], manifest)
    basis = policy.get('validationBasis', {})
    from registered_operational_events import read_contract, bind_event_basis, require_release_window
    if read_contract(profile) is not None:
        event_basis = bind_event_basis(observation.get('operationalEventProof'),
            basis.get('sourceVerifiedSchemaSha256'), dict(status='passed', items=plan), profile, manifest['releaseTag'])
        require(event_basis == basis.get('operationalEvents')
                and event_basis['expectedFullSchemaSha256'] == manifest.get('expectedSchemaSha256'),
                'Remote operational event binding differs')
        if event_basis['version']=='registered-operational-events-v1':
            require(event_basis['expectedFullSchemaSha256'] == observation['schemaSha256'],
                    'Remote pending event full schema differs')
        require_release_window(event_basis['observation'], 1 if quiescent else profile['operationalEventOperationSeconds'])
    else:
        require('operationalEvents' not in basis, 'Remote operational event registration missing')
    require(basis.get('targetEnvironment') == profile['environment']
            and basis.get('migrationPlanSha256') == sha(plan), 'Direct upgrade target plan binding differs')
    if quiescent:
        check_fence(profile)
        require(all(not remote.inspect(name)['State']['Running'] for name in profile['writers'] + [profile['frontend']]),
                'Original applications must remain stopped for quiescent origin verification')
    for key in ('releaseTag', 'images', 'fingerprint', 'schemaSha256', 'ledgerSha256'):
        if quiescent and key == 'releaseTag' and observation.get(key) is None:
            # The original frontend has deliberately stopped. Its already
            # verified version remains bound by the original image/config hash.
            require(basis.get('targetOrigin', {}).get(key), 'Bound original release tag missing')
            continue
        require(basis.get('targetOrigin', {}).get(key) and basis['targetOrigin'][key] == observation.get(key),
                'Direct upgrade target origin changed: ' + key)


def verify_registered_event_opening(profile, root):
    from registered_operational_events import inspect_events, require_release_window
    if profile.get('registeredOperationalEvents') is None:
        require(not (root/'registered-events-basis.private.json').exists(),
                'Opening operational event registration was removed')
        return
    stored=json.loads((root/'manifest.json').read_text('utf-8'))
    receipt=json.loads((root/'registered-events-basis.private.json').read_text('utf-8'))
    require(receipt.get('releaseTag') == stored['releaseTag']
            and receipt.get('packageIdentity') == package_identity(stored),
            'Opening operational event candidate differs')
    raw=remote.observe(profile)
    proof=inspect_events(raw,profile,remote.operational_event_metadata(profile))
    require(proof == receipt.get('observation'), 'Opening operational event or full schema changed')
    if proof.get('version')=='completed-operational-events-v2':
        require(raw['schemaSha256']==proof['expectedFullSchemaSha256'],
                'Opening schema differs from tested upgrade plus retained completed events')
    require_release_window(proof,1)


def verify_database_contract(profile, root, phase, manifest=None):
    if phase in ('before-backend-open','before-public-open'):
        verify_registered_event_opening(profile,root)
    from ops.release.release_database_contract import verify
    staged = json.loads((root / 'stage-verified.json').read_text('utf-8'))
    stored = json.loads((root / 'manifest.json').read_text('utf-8'))
    require(staged['manifestSha256'] == package_identity(stored), 'Database contract manifest differs from staged package')
    if manifest is not None:
        require(package_identity(manifest) == package_identity(stored), 'Database contract candidate differs from staged package')
    def execute(query):
        return remote.sql(profile, 'SET SESSION TRANSACTION READ ONLY;\nSTART TRANSACTION READ ONLY;\n' + query + '\nROLLBACK;')
    try:
        # Before migrations, only the already-applied, pinned route invariant
        # exists. The complete candidate contract remains mandatory afterwards.
        if phase == 'prospective-precheck':
            proof = verify(root, stored, execute, required_checks=[ROUTE_PROSPECTIVE_CONTRACT])
        else:
            proof = verify(root, stored, execute)
    except (ValueError, OSError, RuntimeError) as error:
        # Contract errors contain only IDs/paths or the existing sanitized MySQL error.
        raise RuntimeBlocked('Database contract blocked at ' + phase + ': ' + str(error)) from error
    proof.update(phase=phase, releaseTag=stored['releaseTag'], manifestSha256=staged['manifestSha256'])
    # Each actual invocation has its own receipt; never overwrite earlier checks.
    import uuid
    private_json(root / ('database-contract-' + phase + '-' + uuid.uuid4().hex + '.json'), proof)
    return proof


def terminal_snapshot_readiness(profile, root, manifest, recovery):
    """Verify frozen identities after all SQL, even when enforcement was applied."""
    for item in reviewed_snapshot_migrations(manifest):
        if item['migrationId'] == ROUTE_PROSPECTIVE_MIGRATION:
            verify_database_contract(profile, root, 'prospective-readiness', manifest)
        else:
            run_snapshot_cli(profile, root, manifest, item, 'READINESS', recovery)


def apply_migration_plan(profile, root, manifest, plan, recovery=None):
    """Execute target checks immediately before their migration, after earlier schema steps."""
    sources = {migration_id(m): m for m in manifest['migrations']}
    for entry in plan:
        if entry['action'] != 'APPLY':
            continue
        item = sources[entry['migrationId']]
        path = (root / item['file']).resolve()
        require(root.resolve() in path.parents and path.is_file(), 'Migration source not staged')
        require(file_sha(path) == item['sha256'], 'Migration source checksum changed')
        if item.get('approvedHook') in ROUTE_SNAPSHOT_HOOKS:
            validate_migration_handler(item)
            run_snapshot_cli(profile, root, manifest, item, 'BACKFILL', recovery)
            run_snapshot_cli(profile, root, manifest, item, 'READINESS', recovery)
        if item.get('migrationId') == LEGACY_FORM_SWITCH_MIGRATION:
            require_legacy_form_switch_zero_scope(profile, root, manifest, item, recovery)
        if item.get('requiresTargetPreflight') or item.get('type') != 'schema':
            run_target_preflight(profile, root, item, entry['targetPreflight'])
        require(re.fullmatch('[A-Za-z0-9_.-]+', item['migrationId']), 'Invalid migration identity')
        sql_file = item['file']
        require(re.fullmatch('[A-Za-z0-9_./-]+', sql_file), 'Unsafe migration file name')
        tag, mid = manifest['releaseTag'], item['migrationId']
        op = tag + '-' + profile['environment']
        remote.sql(profile, "INSERT INTO infra_release_migration(release_tag,migration_id,file_name,sha256,target_environment,status,operation_id,creator,updater) VALUES('" + tag + "','" + mid + "','" + sql_file + "','" + item['sha256'] + "','" + profile['environment'] + "','RUNNING','" + op + "','release-center','release-center');")
        try:
            maintenance_ready = False
            if validate_migration_handler(item):
                require_migration_maintenance(profile, root, recovery)
                maintenance_ready = True
            remote.sql(profile, gxp_migration_sql(manifest, item,
                       migration_execution_sql(item, path.read_text('utf-8-sig'), maintenance_ready)))
        except Exception as error:
            remote.sql(profile, "UPDATE infra_release_migration SET status='FAILED',finished_at=NOW(),error_message='Target SQL or postcheck failed; investigate private snapshot' WHERE operation_id='" + op + "' AND migration_id='" + mid + "' AND status='RUNNING';")
            raise RuntimeBlocked('Migration execution failed: '+mid+'; '+str(error)) from error
        remote.sql(profile, "UPDATE infra_release_migration SET status='APPLIED',finished_at=NOW() WHERE operation_id='" + op + "' AND migration_id='" + mid + "' AND status='RUNNING';")


def persist_gxp_release_mode(profile, manifest):
    """Called with writers stopped and the explicit recovery policy recorded."""
    mode = gxp_release_mode(manifest)
    tables = set(remote.sql(profile, 'SHOW TABLES;').splitlines())
    require('infra_config' in tables, 'GxP configuration migration has not created infra_config')
    columns = {line.split('\t')[0] for line in remote.sql(profile, 'DESCRIBE infra_config;').splitlines()}
    require({'config_key', 'value', 'type', 'visible', 'deleted', 'updater', 'update_time'} <= columns,
            'GxP configuration columns are missing')
    selection = "SELECT value,type,visible+0 FROM infra_config WHERE config_key='system.gxp.audit-mode' AND deleted=b'0'"
    rows = remote.sql(profile, selection + ';').splitlines()
    require(len(rows) == 1 and rows[0] in (m+'\t1\t1' for m in ('FORMAL', 'LOCAL_POLICY', 'DEVELOPMENT_DISABLED')),
            'A unique, visible, valid GxP configuration is required before applying release mode')
    # The immutable package is authoritative for every target and retry.
    remote.sql(profile, "UPDATE infra_config SET value='" + mode + "',updater='release-center',update_time=NOW() "
               "WHERE config_key='system.gxp.audit-mode' AND deleted=b'0' AND BINARY value<>'" + mode + "';")
    require(remote.sql(profile, selection + ';').splitlines() == [mode+'\t1\t1'],
            'Persisted GxP mode does not match the release package')


def require_legacy_form_switch_zero_scope(profile, root, manifest, migration, recovery):
    """Only run the immutable, known-defective conversion when its exact scopes are zero."""
    require(migration['migrationId'] == LEGACY_FORM_SWITCH_MIGRATION and
            migration['sha256'] == LEGACY_FORM_SWITCH_SHA256, 'Exact reviewed legacy conversion required')
    require_migration_maintenance(profile, root, recovery)
    required = {
        'mes_pro_route_flow_process_batch_record': {'deleted','form_template_id','batch_record_report_id'},
        'mes_pro_route_version': {'id','deleted','route_snapshot_json'},
        'bpm_form_template_version': {'deleted','batch_record_report_id'},
        'mes_pro_batch_record_report': {'report_id','deleted'},
        'jimu_report': {'id','del_flag'},
    }
    tables = set(remote.sql(profile, 'SHOW TABLES;').splitlines())
    for table, columns in required.items():
        require(table in tables, 'Legacy conversion scope prerequisite table missing: '+table)
        description = remote.sql(profile, 'DESCRIBE `'+table+'`;')
        actual = {row.split('\t')[0] for row in description.splitlines()}
        require(columns <= actual, 'Legacy conversion scope prerequisite columns missing: '+table+':'+','.join(sorted(columns-actual)))
    binding = "SELECT 'binding',COUNT(*) FROM mes_pro_route_flow_process_batch_record WHERE deleted=b'0' AND form_template_id IS NOT NULL AND batch_record_report_id IS NULL"
    snapshot = "SELECT 'snapshot',COUNT(*) FROM mes_pro_route_version rv JOIN JSON_TABLE(CASE WHEN JSON_VALID(rv.route_snapshot_json)=1 THEN rv.route_snapshot_json ELSE JSON_OBJECT() END,'$.configSnapshots.batchUseConfigs[*]' COLUMNS(config_json JSON PATH '$')) cfg JOIN JSON_TABLE(COALESCE(JSON_EXTRACT(cfg.config_json,'$.formBindings'),JSON_ARRAY()),'$[*]' COLUMNS(form_template_id BIGINT PATH '$.formTemplateId' NULL ON EMPTY)) item WHERE rv.deleted=b'0' AND rv.route_snapshot_json IS NOT NULL AND JSON_VALID(rv.route_snapshot_json)=1 AND item.form_template_id IS NOT NULL"
    jimu = "SELECT 'jimu',COUNT(*) FROM bpm_form_template_version tv JOIN mes_pro_batch_record_report r ON r.report_id=tv.batch_record_report_id AND r.deleted=b'0' LEFT JOIN jimu_report jr ON jr.id=tv.batch_record_report_id AND jr.del_flag=0 WHERE tv.deleted=b'0' AND tv.batch_record_report_id LIKE 'FORMTPL:%' AND jr.id IS NULL"
    raw = remote.sql(profile, 'SET SESSION TRANSACTION READ ONLY;START TRANSACTION READ ONLY;'+binding+' UNION ALL '+snapshot+' UNION ALL '+jimu+';ROLLBACK;')
    rows = [row.split('\t') for row in raw.splitlines()]
    require(len(rows) == 3 and all(len(row) == 2 and re.fullmatch('[0-9]+',row[1]) for row in rows)
            and [row[0] for row in rows] == ['binding','snapshot','jimu'], 'Exact legacy conversion scope counts missing')
    counts = {name:int(count) for name,count in rows}
    private_json(root/'legacy-form-switch-scope.private.json', dict(releaseTag=manifest['releaseTag'],
                 packageIdentity=package_identity(manifest), migrationId=migration['migrationId'],
                 sha256=migration['sha256'], environment=profile['environment'], counts=counts,
                 checkedBeforeSql=True))
    require(all(count == 0 for count in counts.values()), 'Known legacy conversion requires reviewed successor; scopeCounts='+json.dumps(counts,sort_keys=True))
    return counts


def run_target_preflight(profile, root, migration, check):
    """Use the existing release_target_data_preflight pass-sentinel contract."""
    relative = check.get('reference', check.get('file', ''))
    path = (root / relative).resolve()
    require(relative and root.resolve() in path.parents and path.is_file(), 'Target data preflight SQL not packaged')
    require(file_sha(path) == check.get('sha256'), 'Target data preflight checksum mismatch')
    staged = json.loads((root / 'stage-verified.json').read_text())
    approved = [value for value in staged.get('validatedPreflights', []) if value['file'] == relative]
    require(len(approved) == 1 and approved[0]['sha256'] == check.get('sha256') and approved[0]['migrationId'] == migration['migrationId'], 'Exact target preflight bytes were not validated by existing source contract during staging')
    content = path.read_text('utf-8')
    environment = profile.get('sourceEnvironment', profile['environment'])
    require(environment in approved[0]['allowedEnvironments'], 'Target preflight is not approved for this environment')
    try:
        output = remote.sql(profile, 'SET SESSION TRANSACTION READ ONLY;\nSTART TRANSACTION READ ONLY;\n' + content + '\nROLLBACK;')
    except RuntimeError as error:
        raise RuntimeBlocked('Target preflight query failed: '+migration['migrationId']+'; '+str(error)) from error
    require(output == 'TARGET_PREFLIGHT_PASS:' + migration['migrationId'], 'Target data preflight did not pass: '+migration['migrationId'])


def reopen(profile):
    check_fence(profile)
    backend = remote.inspect(profile['backend'])
    environment = dict(v.split('=', 1) for v in backend['Config']['Env'])
    # Find exactly one pending immutable candidate for the current image.
    candidates = []
    for record in Path(profile['stagingRoot']).glob('*/deployment-pending.json'):
        value = json.loads(record.read_text())
        if value['images']['backend']['id'] == backend['Image']:
            candidates.append((record.parent, value))
    require(len(candidates) == 1, 'Pending candidate cannot be identified uniquely')
    root, candidate = candidates[0]
    require(candidate.get('maintenanceProtocol') == PROTOCOL, 'Candidate does not support verified single-start activation')
    verify_database_contract(profile, root, 'before-backend-open')
    if not effective_maintenance(backend):
        pending = root / 'runtime-opening-pending.private.json'
        legacy = root / 'backup-source-binding-pending.private.json'
        markers = [p for p in (pending, legacy) if p.is_file()]
        activation = root / 'activation-request.private.json'
        require((markers and (pending.is_file() or profile.get('backupSourceBinding'))) or activation.is_file(),
                'Candidate is not in maintenance; reconcile instead of blindly reopening')
        if activation.is_file():
            validate_activation_identity(root, candidate, backend)
        legacy_identity = dict(releaseTag=candidate['releaseTag'], backendId=backend['Id'], images=candidate['images'])
        for marker in markers:
            identity = (dict(legacy_identity, frontendId=remote.inspect(profile['frontend'])['Id'])
                        if marker == pending else legacy_identity)
            require(json.loads(marker.read_text()) == identity, 'Source binding retry target changed')
        require(all(remote.inspect(profile[role])['Image'] == candidate['images'][role]['id']
                    for role in ('backend', 'frontend')), 'Source binding retry images changed')
        health(profile, candidate['releaseTag'], False,
               through_acceptance=not remote.inspect(profile['frontend'])['State']['Running'],
               expected_gxp_mode=gxp_release_mode(candidate), expected_protocol=PROTOCOL)
        return finish_reopen(profile, candidate)
    require(not remote.inspect(profile['frontend'])['State']['Running'], 'Public frontend unexpectedly open during candidate acceptance')
    verified = health(profile, candidate['releaseTag'], True, expected_gxp_mode=gxp_release_mode(candidate), expected_protocol=PROTOCOL)
    activate_backend(profile, root, candidate, backend, verified['writerControls'])
    health(profile, candidate['releaseTag'], False, through_acceptance=True, expected_gxp_mode=gxp_release_mode(candidate), expected_protocol=PROTOCOL)
    require(remote.inspect(profile['backend'])['Id'] == backend['Id'], 'Backend changed during single-start activation')
    return finish_reopen(profile, candidate)


def activate_backend(profile, root, candidate, backend, state):
    validate_release_state(state, candidate['releaseTag'], True, PROTOCOL)
    instance = state.get('instanceId', '')
    require(re.fullmatch(r'[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}', instance), 'Backend process identity missing')
    identity = dict(protocol=PROTOCOL, releaseTag=candidate['releaseTag'], images=candidate['images'],
                    backendId=backend['Id'], instanceId=instance)
    marker = root / 'activation-request.private.json'
    snapshot = root / 'backend-before-reopen.private.json'
    if marker.is_file():
        require(json.loads(marker.read_text()) == identity, 'Activation request belongs to a different process/candidate')
        require(snapshot.is_file() and json.loads(snapshot.read_text())['Id'] == backend['Id'], 'Activation snapshot differs')
    else:
        require(not snapshot.exists(), 'Unbound activation snapshot requires reconciliation')
        private_json(snapshot, backend)
        private_json(marker, identity)
    require(remote.inspect(profile['backend'])['Id'] == backend['Id'] and effective_maintenance(backend) is True,
            'Candidate changed or already opened before activation request')
    request = dict(releaseTag=candidate['releaseTag'], instanceId=instance)
    target = CONTROL_DIRECTORY + '/activate-' + instance + '.json'
    existing = container_json(backend['Id'], target)
    if existing is not None:
        require(existing == request, 'Container activation request identity differs')
    else:
        script = 'set -eu\numask 077\nmkdir -p ' + CONTROL_DIRECTORY + '\ncat > ' + target + '.tmp\nmv ' + target + '.tmp ' + target + '\n'
        remote.run(['docker', 'exec', '-i', backend['Id'], 'sh', '-c', script],
                   data=json.dumps(request).encode('utf-8'), timeout=30)


def validate_activation_identity(root, candidate, backend):
    record = json.loads((root/'activation-request.private.json').read_text())
    require(record.get('protocol') == PROTOCOL and record.get('releaseTag') == candidate['releaseTag']
            and record.get('images') == candidate['images'] and record.get('backendId') == backend['Id'],
            'Activated backend identity differs from the recorded candidate')
    marker = container_json(backend['Id'], CONTROL_DIRECTORY + '/business-enabled.json')
    require(isinstance(marker, dict) and marker.get('protocol') == PROTOCOL and marker.get('state') == 'enabled'
            and marker.get('releaseTag') == candidate['releaseTag'] and marker.get('instanceId') == record.get('instanceId')
            and not effective_maintenance(backend), 'Durable activation evidence differs')


def finish_reopen(profile, candidate):
    """Open only the entry and remaining writers after normal backend validation."""
    root = directory(profile, candidate['releaseTag'])
    verify_database_contract(profile, root, 'before-public-open')
    opening_pending = root / 'runtime-opening-pending.private.json'
    opening_identity = dict(releaseTag=candidate['releaseTag'], backendId=remote.inspect(profile['backend'])['Id'],
                            frontendId=remote.inspect(profile['frontend'])['Id'], images=candidate['images'])
    if opening_pending.exists():
        require(json.loads(opening_pending.read_text()) == opening_identity, 'Opening retry target changed')
    else:
        private_json(opening_pending, opening_identity)
    opened = root / 'business-opened.private.json'
    if opened.exists():
        require(json.loads(opened.read_text()).get('releaseTag') == candidate['releaseTag'], 'Business opening marker differs')
    else:
        private_json(opened, dict(releaseTag=candidate['releaseTag'],time=datetime.now(timezone.utc).isoformat()))
    for writer in profile['writers']:
        if writer != profile['backend']:
            if not remote.inspect(writer)['State']['Running']:
                docker('POST', '/containers/' + quote(writer) + '/start')
            require(remote.inspect(writer)['State']['Running'], 'Registered writer did not resume: ' + writer)
    # Only normal-mode healthy backend may expose public frontend again.
    if not remote.inspect(profile['frontend'])['State']['Running']:
        docker('POST', '/containers/' + quote(profile['frontend']) + '/start')
    remote.run(['docker', 'stop', '--time', '30', profile['acceptanceFrontend']])
    try:
        verified_health = health(profile, candidate['releaseTag'], False, expected_gxp_mode=gxp_release_mode(candidate), expected_protocol=PROTOCOL)
        align_test_gateway(profile,root,candidate)
    except Exception:
        remote.run(['docker', 'stop', '--time', '30', profile['frontend']])
        raise
    from release_runtime_metadata import align as align_runtime_metadata
    metadata = ({'status':'NOT_APPLICABLE', 'reason':'isolated-rehearsal'}
                if profile.get('environment') == 'rehearsal' else
                align_runtime_metadata(profile, candidate, root/'runtime-env-metadata', inspect=remote.inspect, run=remote.run))
    from release_backup_source import synchronize as synchronize_backup_source
    if profile.get('backupSourceBinding'):
        binding_pending = root / 'backup-source-binding-pending.private.json'
        identity = dict(releaseTag=candidate['releaseTag'],
                        backendId=remote.inspect(profile['backend'])['Id'], images=candidate['images'])
        if binding_pending.exists():
            require(json.loads(binding_pending.read_text()) == identity, 'Source binding retry identity changed')
        else:
            private_json(binding_pending, identity)
    binding = synchronize_backup_source(profile, candidate, run=remote.run, inspect=remote.inspect,
                                       stage_program=BACKUP_SOURCE_PROGRAM)
    require(remote.inspect(profile['acceptanceFrontend'])['Config'].get('Labels', {}).get('intruoyi.release.acceptance') == 'true', 'Acceptance resource ownership cannot be proved')
    remote.run(['docker', 'rm', profile['acceptanceFrontend']])
    # The acceptance tail is consumed; subsequent reopen must reconcile.
    binding_pending = root / 'backup-source-binding-pending.private.json'
    if binding_pending.exists():
        binding_pending.unlink()
    opening_pending.unlink()
    result = observe(profile)
    result['verifiedHealth'] = verified_health
    result['backupSourceBinding'] = binding
    result['runtimeMetadata'] = metadata
    return result


def validate_opening_tail(profile, root, manifest, opening, observation, recovery, original_plan, runtime_pending=False):
    """Bind an opening continuation to the retained deployment and live identities."""
    tag = manifest['releaseTag']
    candidate = {'releaseTag':tag, 'images':manifest['images'], 'maintenanceProtocol':PROTOCOL, 'releaseSettings':manifest['releaseSettings']}
    require((root / 'deployment-pending.json').is_file() and (root / 'backend-before-reopen.private.json').is_file(),
            'Opening pending/snapshot evidence missing; explicit technical restoration required')
    require(json.loads((root / 'deployment-pending.json').read_text()) == candidate,
            'Opening candidate pending identity differs')
    require(all(record.get('schemaSha256') == observation['schemaSha256']
                and record.get('ledgerSha256') == observation['ledgerSha256']
                and record.get('recoverySha256') == recovery['sha256']
                and record.get('originalPlanSha256') == sha(original_plan) for _, record in opening),
            'Opening receipt schema/ledger/recovery/plan evidence differs')
    before = json.loads((root / 'backend-before-reopen.private.json').read_text())
    backend = remote.inspect(profile['backend'])
    validate_activation_identity(root, candidate, backend)
    require(before['Image'] == manifest['images']['backend']['id'] and before.get('Name') == '/' + profile['backend']
            and before['State']['Running']
            and dict(v.split('=',1) for v in before['Config']['Env']).get('INTRUOYI_RELEASE_MAINTENANCE') == 'true',
            'Pre-activation backend snapshot differs')
    require(backend['Id'] == before['Id'] and backend.get('Name') == '/' + profile['backend']
            and backend['Image'] == manifest['images']['backend']['id'] and backend['State']['Running']
            and backend['Config'] == before['Config']
            and backend['HostConfig']['NetworkMode'] == before['HostConfig']['NetworkMode']
            and backend['HostConfig']['PortBindings'] == before['HostConfig']['PortBindings']
            and sorted(backend['Mounts'],key=lambda m:m['Destination']) == sorted(before['Mounts'],key=lambda m:m['Destination']),
            'Normal backend identity/configuration differs from the reopening snapshot')
    require(backend['NetworkSettings']['Networks'] == before['NetworkSettings']['Networks'],
            'Activated backend network identity differs')
    acceptance = remote.inspect(profile['acceptanceFrontend'])
    owned_configs = {str(path.parent / 'acceptance-nginx.conf') for path, _ in opening}
    frontend_id = None
    if runtime_pending:
        frontend_id = validate_runtime_opening_tail(profile, root, manifest, backend, observation)
        require(all(record.get('writerControls', {}).get('frontendId') == frontend_id
                    for _, record in opening if record.get('resumeMode') == 'runtime-opening-finalization'),
                'Runtime opening frontend identity changed since previous continuation')
        owned_configs.add(str(root / 'acceptance-nginx.conf'))
    mounts = acceptance['Mounts']
    require(acceptance['Image'] == manifest['images']['frontend']['id']
            and (not acceptance['State']['Running'] if runtime_pending else acceptance['State']['Running'])
            and not acceptance['State'].get('Paused') and not acceptance['State'].get('Restarting')
            and acceptance['Config'].get('Labels', {}).get('intruoyi.release.acceptance') == 'true'
            and acceptance['HostConfig']['NetworkMode'] == 'host' and not acceptance['HostConfig']['PortBindings']
            and len(mounts) == 1 and mounts[0].get('Source') in owned_configs
            and mounts[0].get('Destination') == '/etc/nginx/conf.d/default.conf' and mounts[0].get('RW') is False,
            'Opening acceptance resource is not owned by the recorded attempt')
    require(Path(mounts[0]['Source']).read_text() == acceptance_spec(profile)['nginx'], 'Opening acceptance configuration differs')
    writers = {name:remote.inspect(name) for name in profile['writers']}
    require(all(info['State'].get('Status') in ('running','exited','created')
                and not info['State'].get('Paused') and not info['State'].get('Restarting') for info in writers.values()),
            'Registered writer state is not stable for opening finalization')
    verified = health(profile, tag, False, through_acceptance=not runtime_pending, expected_gxp_mode=gxp_release_mode(manifest), expected_protocol=PROTOCOL)
    return dict(backendId=backend['Id'], frontendId=frontend_id, maintenanceBackendId=before['Id'], acceptanceId=acceptance['Id'],
                writerStates={name:{'id':info['Id'],'running':info['State']['Running']} for name,info in writers.items()},
                verifiedHealth=verified)


def validate_runtime_opening_tail(profile, root, manifest, backend, observation):
    """An open healthy application alone is never evidence of a resumable tail."""
    frontend = remote.inspect(profile['frontend'])
    marker = json.loads((root / 'runtime-opening-pending.private.json').read_text())
    require(marker == dict(releaseTag=manifest['releaseTag'], backendId=backend['Id'],
                           frontendId=frontend['Id'], images=manifest['images']),
            'Runtime opening pending identity differs')
    opened = root / 'business-opened.private.json'
    require(opened.is_file() and json.loads(opened.read_text()).get('releaseTag') == manifest['releaseTag'],
            'Runtime business opening evidence differs')
    require(observation['maintenance'] is False and observation['frontendHttpStatus'] == 200,
            'Runtime opening public entry is not healthy')
    if manifest.get('expectedSchemaSha256'):
        require(manifest['expectedSchemaSha256'] == observation['schemaSha256'], 'Runtime opening schema differs')
    before = json.loads((root / 'frontend-before-initial.private.json').read_text())
    expected = clone_config(before, manifest['images']['frontend']['id'])
    expected_config = {key:value for key,value in expected.items() if key not in ('HostConfig','NetworkingConfig')}
    require(frontend['Id'] != before['Id'] and frontend.get('Name') == '/' + profile['frontend']
            and frontend['Image'] == manifest['images']['frontend']['id'] and frontend['State']['Running']
            and frontend['State'].get('Status') == 'running'
            and not frontend['State'].get('Paused') and not frontend['State'].get('Restarting')
            and frontend['Config'] == expected_config
            and frontend['HostConfig']['NetworkMode'] == before['HostConfig']['NetworkMode']
            and frontend['HostConfig']['PortBindings'] == before['HostConfig']['PortBindings']
            and set(frontend['NetworkSettings']['Networks']) == set(before['NetworkSettings']['Networks']),
            'Normal frontend identity/configuration differs from the deployment snapshot')
    previous_mounts = {json.dumps(m, sort_keys=True) for m in before['Mounts']}
    current_mounts = {json.dumps(m, sort_keys=True) for m in frontend['Mounts']}
    require(previous_mounts <= current_mounts, 'Normal frontend lost a retained runtime mount')
    additional = [json.loads(value) for value in current_mounts - previous_mounts]
    copied_nginx = not any(m['Destination'] == '/etc/nginx/conf.d/default.conf' for m in before['Mounts'])
    require((not additional and not copied_nginx) or (copied_nginx and len(additional) == 1
            and additional[0].get('Source') == str(root / 'nginx.conf')
            and additional[0].get('Destination') == '/etc/nginx/conf.d/default.conf'
            and additional[0].get('RW') is False and (root / 'nginx.conf').is_file()),
            'Normal frontend added an unrecorded runtime mount')
    metadata = root / 'runtime-env-metadata'
    if metadata.exists():
        intent = metadata / 'intent.json'
        require(intent.is_file(), 'Runtime metadata intent is incomplete')
        binding = json.loads(intent.read_text()).get('binding', {})
        require(binding.get('releaseTag') == manifest['releaseTag'] and binding.get('images') == manifest['images']
                and binding.get('containers') == {'backend':backend['Id'], 'frontend':frontend['Id']},
                'Runtime metadata container identity differs')
    return frontend['Id']


def resume_receipt(path, value):
    temporary = path.with_name(path.name + '.' + secrets.token_hex(6))
    private_json(temporary, value)
    os.replace(str(temporary), str(path))


def resume_backend_health(profile, tag):
    backend = remote.inspect(profile['backend'])
    require(backend['State']['Running'], 'Maintenance candidate backend is stopped')
    environment = dict(v.split('=', 1) for v in backend['Config']['Env'])
    require(environment.get('INTRUOYI_RELEASE_MAINTENANCE') == 'true', 'Maintenance candidate required before tail resume')
    base = 'http://' + registered_backend_address(profile, backend) + ':48081'
    with urlopen(base + '/actuator/release', timeout=5) as response:
        require(response.status == 200, 'Maintenance release endpoint unavailable')
        state = json.load(response)
    validate_release_state(state, tag, True, PROTOCOL)
    with urlopen(base + '/actuator/health', timeout=5) as response:
        require(response.status == 200 and json.load(response).get('status') == 'UP', 'Maintenance backend health not UP')
    return state


def verify_detached_backend(snapshot, current):
    require(not current['NetworkSettings']['Networks'] and not current['State']['Running']
            and not snapshot['State']['Running'] and current['Id'] == snapshot['Id']
            and current['Image'] == snapshot['Image'] and current['RestartCount'] == snapshot['RestartCount']
            and all(current['State'][k] == snapshot['State'][k] for k in ('StartedAt','FinishedAt'))
            and runtime_config_snapshot(current) == dict(runtime_config_snapshot(snapshot), Networks=[]),
            'Detached backend identity or stop boundary changed')


def prepared_switch_observation(profile, binding, original):
    """Read an interrupted rename without substituting a running container for the missing service."""
    from test_preparation_agent import load, read_original
    reservation, folder = load(profile, binding)
    require(reservation['status'] == 'deploying' and reservation.get('bindingPhase') == 'ready'
            and reservation.get('deploymentJobId') == original, 'Bound original deployment required')
    tag = binding['releaseTag']
    root = directory(profile, tag)
    progress = json.loads((root/'deployment-progress.private.json').read_text())
    require(progress['operationId'] == reservation['deploymentOperationId'] and progress['phase'] == 'failed'
            and progress['jobId'] == original and progress['releaseTag'] == tag, 'Failed original deployment required')
    from operation_journal import inspect as inspect_operation
    operation = inspect_operation(profile, progress['operationId'], original)
    require(operation['status'] == 'failed' and operation['action'] == 'deploy'
            and operation['worker'] == 'stopped', 'Original deployment not stopped')
    names = {name for row in docker('GET','/containers/json?all=true') for name in row['Names']}
    if '/'+profile['backend'] in names:
        return observe(profile)
    retained = profile['backend']+'-before-'+tag
    require('/'+retained in names and '/'+profile['frontend'] in names
            and '/'+profile['acceptanceFrontend'] not in names
            and not any((root/n).exists() for n in ('frontend-before-initial.private.json','deployment-pending.json',
                 'business-opened.private.json','acceptance-nginx.conf','runtime-opening-pending.private.json'))
            and not list(root.glob('resume-JOB-*')), 'Not at the initial backend creation boundary')
    proof = json.loads((folder/'deployment-binding.private.json').read_text())
    require(proof['deploymentJobId'] == original and proof['root'] == str(root)
            and proof['recoveryRecordSha256'] == file_sha(root/'recovery-record.private.json'),
            'Bound recovery receipt changed')
    saved = read_original(profile, reservation, folder)
    before = json.loads((root/'backend-before-initial.private.json').read_text())
    verify_detached_backend(before, remote.inspect(retained))
    source = saved[profile['backend']]
    require(source['NetworkSettings']['Networks'] == before['NetworkSettings']['Networks'],
            'Pre-stop networks changed')
    for name, old in saved.items():
        current = before if name == profile['backend'] else remote.inspect(name)
        require(current['Id'] == old['Id'] and current['Image'] == old['Image']
                and runtime_config_snapshot(current) == runtime_config_snapshot(old)
                and (current['State']['Running'] if name in (profile['redis'],profile['minio']) else
                     current['State']['StartedAt'] == old['State']['StartedAt'])
                and current['RestartCount'] == old['RestartCount'], 'Prepared container changed: '+name)
        if name in profile['writers']+[profile['frontend']]:
            require(not current['State']['Running'], 'Prepared writer started')
    require(profile['writerInventoryConfirmed'] is True and profile['backend'] in profile['writers'],
            'Writer inventory incomplete')
    registered_backend_address(profile, source)
    for name, endpoint in source['NetworkSettings']['Networks'].items():
        network = docker('GET','/networks/'+quote(name))
        require(network['Id'] == endpoint['NetworkID'] and network['Driver'] == 'bridge'
                and not any(x['IPv4Address'].split('/')[0] == endpoint['IPAddress']
                            for x in network['Containers'].values()), 'Network or address ownership changed')
    check_fence(profile)
    obs = observe(dict(profile,backend=retained))
    require(obs['databaseIdentity'] == reservation['origin']['databaseIdentity'],
            'Prepared database identity changed')
    obs['detachedBackend'] = before['Id']
    return obs


def check_prepared_switch(profile, payload, root, recovery, observation):
    from intruoyi_recovery_agent import read_bound
    manifest = payload['manifest']
    origin = manifest['baselines']['test']
    require(payload['preparation'] == recovery['preparation'] and payload['preparation']['gitCommit'] == manifest['gitCommit']
            and payload['preparation']['releaseTag'] == manifest['releaseTag']
            and recovery['packageIdentity'] == package_identity(manifest)
            and recovery['manifestSha256'] == payload['manifestSha256']
            and observation['images'] == origin['images'] and all(origin[k] and origin[k] == recovery['origin'][k]
                for k in ('fingerprint','images','schemaSha256','ledgerSha256')), 'Prepared switch origin differs')
    bound_root, bound = read_bound(profile,dict(releaseTag=manifest['releaseTag'],originalJobId=payload['originalJobId'],
        packageSha256=payload['packageSha256'],originFingerprint=origin['fingerprint']),globals())
    require(bound_root == root and bound == recovery, 'Prepared checkpoint changed')
    require(remote.sql(profile, "SELECT value,type,visible+0 FROM infra_config WHERE config_key='system.gxp.audit-mode' AND deleted=b'0';")
            == gxp_release_mode(manifest)+'\t1\t1', 'Prepared GxP mode changed')
    require(remote.sql(profile, "SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID<>CONNECTION_ID() AND DB=DATABASE() AND COMMAND<>'Sleep';") == '0'
            and remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.INNODB_TRX;') == '0',
            'Active statements or transactions prevent continuation')
    fresh = prepared_switch_observation(profile,payload['preparation'],payload['originalJobId'])
    require(all(fresh.get(k) and fresh[k] == observation[k] for k in
                ('fingerprint','schemaSha256','ledgerSha256','images','detachedBackend')), 'Prepared switch state changed')
    return json.loads((root/'backend-before-initial.private.json').read_text())


def resume_test_deployment_tail(profile, payload):
    # Linux flock is released by the kernel even on transport/process failure.
    # It prevents two authorized retries from racing container rename/opening.
    import fcntl
    require(profile.get('environment') == 'test', 'Tail resume is restricted to test')
    root = directory(profile, payload['manifest']['releaseTag'])
    require(root.is_dir(), 'Original staged deployment missing')
    descriptor = os.open(str(root / 'deployment-resume.lock'), os.O_WRONLY | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeBlocked('Another tail resume is active') from error
        return resume_test_tail_locked(profile, payload, root)


def resume_test_tail_locked(profile, payload, root):
    from intruoyi_rehearsal_agent import process_start_identity
    require(profile.get('environment') == 'test', 'Tail resume is restricted to test')
    manifest = payload['manifest']
    tag, original_job, retry_job = manifest['releaseTag'], payload['originalJobId'], payload['retryJobId']
    require(all(isinstance(v, str) and re.fullmatch('JOB-[a-f0-9]{10}', v) for v in (original_job, retry_job))
            and original_job != retry_job, 'Distinct valid original/retry job IDs required')
    require(manifest.get('maintenanceProtocol') == PROTOCOL, 'Verified maintenance protocol required')
    for field in ('packageSha256', 'manifestSha256'):
        require(isinstance(payload.get(field), str) and re.fullmatch('[a-f0-9]{64}', payload[field]), 'Original archive/manifest checksum required')
    progress = json.loads((root / 'deployment-progress.private.json').read_text())
    require(progress.get('jobId') == original_job and progress.get('releaseTag') == tag and progress.get('phase') == 'failed',
            'Original failed deployment journal required')
    require(isinstance(progress.get('pid'), int) and progress.get('processStart')
            and process_start_identity(progress['pid']) != progress['processStart'], 'Original deployment worker remains active')
    staged = json.loads((root / 'stage-verified.json').read_text())
    identity = package_identity(manifest)
    require(staged['manifestSha256'] == identity and staged['archive']['archiveSha256'] == payload['packageSha256']
            and staged['archive']['manifestSha256'] == payload['manifestSha256'], 'Original staged package identity differs')
    require(file_sha(root / 'manifest.json') == payload['manifestSha256']
            and package_identity(json.loads((root / 'manifest.json').read_text())) == identity
            and file_sha(root / 'release.tar') == payload['packageSha256'], 'Retained original package bytes differ')
    verify_files(root, staged['files'])
    recovery = json.loads((root / 'recovery-record.private.json').read_text())
    snapshot = database_snapshot_path(root, recovery)
    require(set(recovery.get('includes', [])) == {'data','schema','triggers','events','routines'}
            and snapshot.stat().st_size > 0
            and file_sha(snapshot) == recovery.get('sha256'), 'Complete original recovery snapshot differs')
    check_fence(profile)
    observation = (prepared_switch_observation(profile,payload['preparation'],original_job)
                   if payload.get('preparation') else observe(profile))
    plan = migration_plan(profile, manifest, observation)
    require(not any(item['action'] == 'APPLY' for item in plan), 'Tail resume cannot execute remaining migrations')
    original_plan = payload['originalPlan']
    require(isinstance(original_plan, list) and len(original_plan) == len(plan)
            and {e['migrationId'] for e in original_plan} == {e['migrationId'] for e in plan}, 'Original full migration plan required')
    sources = {migration_id(m):m for m in manifest['migrations']}
    applied = [item for item in original_plan if item['action'] == 'APPLY']
    require(all(item.get('sha256') == sources[item['migrationId']]['sha256'] for item in applied), 'Original APPLY checksum differs')
    rows = remote.sql(profile, "SELECT migration_id,sha256,status FROM infra_release_migration WHERE release_tag='" + tag + "' AND target_environment='test' AND operation_id='" + tag + "-test' AND deleted=b'0' ORDER BY migration_id;")
    actual = [tuple(row.split('\t')) for row in rows.splitlines()]
    expected = [(item['migrationId'], item['sha256'], 'APPLIED') for item in applied]
    require(sorted(actual) == sorted(expected), 'Original APPLY ledger is not exactly completed by this deployment')
    if observation.get('detachedBackend'):
        detached = check_prepared_switch(profile,payload,root,recovery,observation)
        return continue_program_switch(profile,payload,root,recovery,observation,detached)
    if (not applied and observation.get('images') == recovery.get('origin', {}).get('images')
            and not any((root / (role+'-before-initial.private.json')).exists() for role in ('backend','frontend'))):
        return resume_sealed_origin(profile, payload, root, recovery, observation)
    for role in ('backend','frontend'):
        require(remote.inspect(profile[role])['Image'] == manifest['images'][role]['id'], 'Current candidate image differs: ' + role)
        snapshot = json.loads((root / (role + '-before-initial.private.json')).read_text())
        retained = remote.inspect(profile[role] + '-before-' + tag)
        require(snapshot.get('Name') == '/' + profile[role] and retained['Id'] == snapshot['Id']
                and retained['Image'] == snapshot['Image'] and not retained['State']['Running'],
                'Original retained container/snapshot differs: ' + role)
    receipts = []
    for path in sorted(root.glob('resume-JOB-*/receipt.private.json')):
        record = json.loads(path.read_text())
        require(record.get('originalJobId') == original_job and record.get('releaseTag') == tag
                and record.get('packageIdentity') == identity and record.get('packageSha256') == payload['packageSha256'],
                'Tail resume receipt belongs to another deployment')
        require(record.get('phase') in ('program-switch','acceptance-repair','opening','complete')
                and record.get('status') in ('running','failed','completed'), 'Unknown tail resume receipt state')
        require(process_start_identity(record['pid']) != record['processStart'], 'Previous tail resume worker remains active')
        receipts.append((path, record))
    completed = [record for _, record in receipts if record.get('status') == 'completed']
    require(len(completed) <= 1, 'Multiple completed tail resume receipts require reconciliation')
    if completed:
        receipt = completed[0]
        require(receipt['phase'] == 'complete' and receipt['schemaSha256'] == observation['schemaSha256']
                and receipt['ledgerSha256'] == observation['ledgerSha256'], 'Completed deployment evidence changed')
        verified = health(profile, tag, False, expected_gxp_mode=gxp_release_mode(manifest), expected_protocol=PROTOCOL)
        result = observe(profile)
        require(result['schemaSha256'] == receipt['schemaSha256'] and result['ledgerSha256'] == receipt['ledgerSha256']
                and result['maintenance'] is False and result['frontendHttpStatus'] == 200, 'Completed deployment no longer matches fresh observation')
        result.update(verifiedHealth=verified, recoveryPoint=recovery, resumeReceipt=receipt)
        return result
    require(not any(record.get('phase') == 'program-switch' for _, record in receipts),
            'Interrupted program switch requires explicit technical restoration')
    opening = [(path, record) for path, record in receipts if record.get('phase') == 'opening']
    require(profile.get('writerInventoryConfirmed') is True and profile['backend'] in profile['writers'], 'Confirmed writer inventory required')
    runtime_pending = (root / 'runtime-opening-pending.private.json').is_file()
    if not runtime_pending:
        require(not remote.inspect(profile['frontend'])['State']['Running'], 'Public frontend must remain stopped')
    if opening or runtime_pending:
        controls = validate_opening_tail(profile, root, manifest, opening, observation, recovery, original_plan,
                                         runtime_pending=runtime_pending)
    else:
        require(not (root / 'deployment-pending.json').exists() and not (root / 'backend-before-reopen.private.json').exists(),
                'Original deployment entered reopening without a tail receipt; explicit technical restoration required')
        for writer in profile['writers']:
            if writer != profile['backend']:
                require(not remote.inspect(writer)['State']['Running'], 'Other registered writer is running: ' + writer)
        controls = resume_backend_health(profile, tag)
    attempt = root / ('resume-' + retry_job)
    require(not attempt.exists(), 'Retry job already has evidence; use a new explicit retry job')
    attempt.mkdir(mode=0o700)
    receipt_path = attempt / 'receipt.private.json'
    receipt = dict(originalJobId=original_job, retryJobId=retry_job, completedByJobId=retry_job,
                   releaseTag=tag, packageIdentity=identity, packageSha256=payload['packageSha256'],
                   manifestSha256=payload['manifestSha256'], originalPlanSha256=sha(original_plan),
                   recoverySha256=recovery['sha256'], schemaSha256=observation['schemaSha256'], ledgerSha256=observation['ledgerSha256'],
                   pid=os.getpid(), processStart=process_start_identity(os.getpid()), status='running',
                   phase='opening' if opening or runtime_pending else 'acceptance-repair',
                   resumeMode='runtime-opening-finalization' if runtime_pending else 'opening-finalization' if opening else 'acceptance-repair',
                   writerControls=controls, observedAt=datetime.now(timezone.utc).isoformat())
    require(receipt['processStart'], 'Resume worker identity unavailable')
    resume_receipt(receipt_path, receipt)
    try:
        if opening or runtime_pending:
            result = finish_reopen(profile, manifest)
        else:
            repair_acceptance_frontend(profile, root, attempt, manifest, receipts)
            health(profile, tag, True, expected_gxp_mode=gxp_release_mode(manifest), expected_protocol=PROTOCOL)
            receipt['phase'] = 'opening'
            resume_receipt(receipt_path, receipt)
            private_json(root / 'deployment-pending.json', {'releaseTag':tag, 'images':manifest['images'], 'maintenanceProtocol':PROTOCOL, 'releaseSettings':manifest['releaseSettings']})
            result = reopen(profile)
        require(result['schemaSha256'] == observation['schemaSha256'] and result['ledgerSha256'] == observation['ledgerSha256']
                and result['maintenance'] is False and result['frontendHttpStatus'] == 200, 'Reopened observation differs from completed migration state')
        receipt.update(status='completed', phase='complete', completedAt=datetime.now(timezone.utc).isoformat())
        resume_receipt(receipt_path, receipt)
        result.update(recoveryPoint=recovery, resumeReceipt=receipt)
        return result
    except Exception as error:
        receipt.update(status='failed', errorCategory=type(error).__name__, failedAt=datetime.now(timezone.utc).isoformat())
        resume_receipt(receipt_path, receipt)
        raise


def resume_sealed_origin(profile, payload, root, recovery, observation):
    """Reuse a complete untouched checkpoint; execute no SQL, backup or data restore."""
    from intruoyi_recovery_agent import read_bound, checksums
    from intruoyi_rehearsal_agent import process_start_identity
    manifest = payload['manifest']
    tag = manifest['releaseTag']
    require(not any(item.get('action') == 'APPLY' for item in payload['originalPlan']), 'Sealed origin requires zero original APPLY')
    bound_root, bound = read_bound(profile, dict(releaseTag=tag, originalJobId=payload['originalJobId'],
        packageSha256=payload['packageSha256'], originFingerprint=observation['fingerprint']), globals())
    require(bound_root == root and bound == recovery and recovery.get('packageIdentity') == package_identity(manifest)
            and recovery.get('manifestSha256') == payload['manifestSha256'], 'Sealed checkpoint binding differs')
    origin = manifest.get('baselines', {}).get('test', {})
    for key in ('fingerprint','images','schemaSha256','ledgerSha256'):
        require(origin.get(key) and origin[key] == recovery['origin'].get(key) == observation.get(key),
                'Sealed origin evidence differs: '+key)
    forbidden = ('deployment-pending.json','backend-before-reopen.private.json','business-opened.private.json')
    require(not any((root/name).exists() for name in forbidden)
            and not list(root.glob('*-before-*.private.json')) and not list(root.glob('resume-JOB-*')),
            'Sealed origin already entered a program switch or continuation')
    require(profile.get('writerInventoryConfirmed') is True and profile['backend'] in profile['writers'],
            'Confirmed writer inventory required')
    snapshots = json.loads((root/'recovery-containers.private.json').read_text())

    def verify_containers():
        for name, saved in snapshots.items():
            current = remote.inspect(name)
            require(current['Id'] == saved['Id'] and current['Image'] == saved['Image']
                    and runtime_config_snapshot(current) == runtime_config_snapshot(saved), 'Sealed original container differs')
        require(all(not remote.inspect(name)['State']['Running'] for name in profile['writers']+[profile['frontend']]),
                'Sealed original writers and frontend must remain stopped')
        check_fence(profile)
        require(remote.sql(profile, "SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID<>CONNECTION_ID() AND DB=DATABASE() AND COMMAND<>'Sleep';") == '0'
                and remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.INNODB_TRX;') == '0',
                'Active statements or transactions prevent sealed continuation')

    verify_containers()
    require(remote.sql(profile, "SELECT value,type,visible+0 FROM infra_config WHERE config_key='system.gxp.audit-mode' AND deleted=b'0';")
            == gxp_release_mode(manifest)+'\t1\t1', 'Sealed origin GxP mode differs; continuation cannot change configuration')
    require(recovery.get('tableChecksums') and checksums(profile, globals()) == recovery['tableChecksums'],
            'Database contents changed after the sealed checkpoint')
    verify_containers()
    fresh = observe(profile)
    require(all(fresh.get(k) == observation.get(k) for k in ('fingerprint','images','schemaSha256','ledgerSha256')),
            'Sealed origin changed during checkpoint verification')
    return continue_program_switch(profile,payload,root,recovery,fresh)


def continue_program_switch(profile,payload,root,recovery,observation,detached=None):
    from intruoyi_rehearsal_agent import process_start_identity
    manifest = payload['manifest']
    tag = manifest['releaseTag']
    for role in ('backend','frontend'):
        image = manifest['images'][role]['id']
        require(remote.run(['docker','image','inspect','--format','{{.Id}}',image]).decode().strip() == image,
                'Candidate image not loaded')
    terminal_snapshot_readiness(profile, root, manifest, recovery)
    verify_database_contract(profile, root, 'sealed-continuation', manifest)
    require(not manifest.get('expectedSchemaSha256') or observation['schemaSha256'] == manifest['expectedSchemaSha256'],
            'Sealed schema differs from the verified upgrade basis')
    attempt = root / ('resume-'+payload['retryJobId'])
    attempt.mkdir(mode=0o700)
    receipt_path = attempt/'receipt.private.json'
    receipt = dict(originalJobId=payload['originalJobId'],retryJobId=payload['retryJobId'],completedByJobId=payload['retryJobId'],
        releaseTag=tag,packageIdentity=package_identity(manifest),packageSha256=payload['packageSha256'],
        manifestSha256=payload['manifestSha256'],originalPlanSha256=sha(payload['originalPlan']),recoverySha256=recovery['sha256'],
        schemaSha256=observation['schemaSha256'],ledgerSha256=observation['ledgerSha256'],pid=os.getpid(),
        processStart=process_start_identity(os.getpid()),status='running',phase='program-switch',
        resumeMode='prepared-backend-create' if detached else 'sealed-origin-program-switch',observedAt=datetime.now(timezone.utc).isoformat())
    require(receipt['processStart'], 'Resume worker identity unavailable')
    resume_receipt(receipt_path,receipt)
    try:
        if detached is not None:
            replace(profile,root,'backend',manifest['images']['backend']['id'],tag,True,detached=detached)
        else:
            replace(profile,root,'backend',manifest['images']['backend']['id'],tag,True)
        replace(profile,root,'frontend',manifest['images']['frontend']['id'],tag)
        docker('POST','/containers/'+quote(profile['backend'])+'/start')
        acceptance_frontend(profile,root)
        receipt['phase']='acceptance-repair'
        resume_receipt(receipt_path,receipt)
        health(profile,tag,True,expected_gxp_mode=gxp_release_mode(manifest),expected_protocol=PROTOCOL)
        receipt['phase']='opening'
        resume_receipt(receipt_path,receipt)
        private_json(root/'deployment-pending.json',dict(releaseTag=tag,images=manifest['images'],
            maintenanceProtocol=PROTOCOL,releaseSettings=manifest['releaseSettings']))
        result=reopen(profile)
        require(result['schemaSha256'] == observation['schemaSha256'] and result['ledgerSha256'] == observation['ledgerSha256']
                and result.get('images') == {r:manifest['images'][r]['id'] for r in ('backend','frontend')}
                and result['maintenance'] is False and result['frontendHttpStatus'] == 200, 'Sealed continuation result differs')
        receipt.update(status='completed',phase='complete',completedAt=datetime.now(timezone.utc).isoformat())
        resume_receipt(receipt_path,receipt)
        result.update(recoveryPoint=recovery,resumeReceipt=receipt)
        return result
    except Exception as error:
        receipt.update(status='failed',errorCategory=type(error).__name__,failedAt=datetime.now(timezone.utc).isoformat())
        resume_receipt(receipt_path,receipt)
        raise


def repair_acceptance_frontend(profile, root, attempt, manifest, previous):
    name = profile['acceptanceFrontend']
    containers = docker('GET', '/containers/json?all=1')
    matches = [item for item in containers if '/' + name in item.get('Names', [])]
    require(len(matches) <= 1, 'Acceptance resource name is ambiguous')
    if matches:
        original = remote.inspect(matches[0]['Id'])
        require(original['Image'] == manifest['images']['frontend']['id']
                and original['Config'].get('Labels', {}).get('intruoyi.release.acceptance') == 'true',
                'Acceptance resource ownership/image differs')
        paths = {str(root / 'acceptance-nginx.conf')}
        paths.update(str(path.parent / 'acceptance-nginx.conf') for path, _ in previous)
        mounts = original['Mounts']
        require(len(mounts) == 1 and mounts[0].get('Source') in paths
                and mounts[0].get('Destination') == '/etc/nginx/conf.d/default.conf' and mounts[0].get('RW') is False,
                'Acceptance resource configuration is not owned by this original stage')
        config_path = Path(mounts[0]['Source'])
        expected = acceptance_spec(profile)['nginx']
        if config_path == root / 'acceptance-nginx.conf':
            # Original failed release used bridge:80; only this exact original
            # configuration is admitted, never arbitrary upstreams/listeners.
            expected = re.sub(r'(\blisten\s+)' + re.escape(profile['acceptanceBindAddress']) + ':' + str(urlsplit(profile['acceptanceUrl']).port), r'\g<1>80', expected)
            require(original['HostConfig']['NetworkMode'] == profile['acceptanceNetwork']
                    and original['HostConfig']['PortBindings'] == {'80/tcp':[{'HostIp':profile['acceptanceBindAddress'], 'HostPort':str(urlsplit(profile['acceptanceUrl']).port)}]},
                    'Original acceptance network/port configuration differs')
        else:
            require(original['HostConfig']['NetworkMode'] == 'host' and not original['HostConfig']['PortBindings'],
                    'Previous resume acceptance network differs')
        require(config_path.is_file() and config_path.read_text() == expected, 'Owned acceptance nginx bytes differ')
        private_json(attempt / 'acceptance-before.private.json', original)
        retained = name + '-failed-' + attempt.name[len('resume-'):]
        if original['State']['Running']:
            remote.run(['docker','stop','--time','30',original['Id']])
        require(not remote.inspect(original['Id'])['State']['Running'], 'Failed acceptance container did not stop')
        docker('POST', '/containers/' + original['Id'] + '/rename?name=' + quote(retained))
    else:
        snapshots = [path.parent / 'acceptance-before.private.json' for path, _ in previous
                     if (path.parent / 'acceptance-before.private.json').is_file()]
        require(snapshots, 'Original acceptance resource missing without retained retry evidence')
        before = json.loads(snapshots[-1].read_text())
        retained = remote.inspect(before['Id'])
        expected_name = '/' + name + '-failed-' + snapshots[-1].parent.name[len('resume-'):]
        require(retained['Id'] == before['Id'] and retained['Image'] == manifest['images']['frontend']['id']
                and retained['Name'] == expected_name and not retained['State']['Running'],
                'Retained failed acceptance resource cannot be verified')
    acceptance_frontend(profile, attempt)


def deployment_progress(profile, payload, phase):
    from intruoyi_rehearsal_agent import process_start_identity
    job_id = payload.get('jobId')
    require(isinstance(job_id, str) and re.fullmatch('JOB-[a-f0-9]{10}', job_id), 'Valid deployment job ID required')
    root = directory(profile, payload['manifest']['releaseTag'])
    path = root / 'deployment-progress.private.json'
    value = dict(jobId=job_id, releaseTag=payload['manifest']['releaseTag'], phase=phase,
                 operationId=payload.get('operationId'),
                 pid=os.getpid(), processStart=process_start_identity(os.getpid()),
                 observedAt=datetime.now(timezone.utc).isoformat())
    require(value['processStart'], 'Remote deployment process identity cannot be recorded')
    if phase == 'running':
        private_json(path, value)
    else:
        previous = json.loads(path.read_text())
        require(previous['jobId'] == job_id and previous['processStart'] == value['processStart'],
                'Deployment progress belongs to another execution')
        temporary = path.with_suffix('.new')
        private_json(temporary, value)
        os.replace(str(temporary), str(path))
    return value


def verify_deployment_stopped(profile, payload):
    require(profile.get('environment') == 'rehearsal', 'Disposable deployment verification is restricted to isolated rehearsal')
    require(re.fullmatch('JOB-[a-f0-9]{10}', payload.get('jobId', '')), 'Original deployment job required')
    root = directory(profile, payload['releaseTag'])
    require((root / 'stage-verified.json').is_file() and (root / 'recovery-record.private.json').is_file(),
            'Original staged package and recovery evidence must remain before discarding isolation')
    import intruoyi_rehearsal_agent
    stopped = intruoyi_rehearsal_agent.dispatch(dict(payload, action='rehearsal-verify-stopped', checkProcessesOnly=True), globals())
    require(stopped.get('stopped') is True, 'Remote deployment workers not confirmed stopped')
    require(remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID<>CONNECTION_ID() AND DB=DATABASE() AND COMMAND<>\'Sleep\';') == '0',
            'Active database statements prevent discarding the isolated deployment')
    require(remote.sql(profile, 'SELECT COUNT(*) FROM information_schema.INNODB_TRX;') == '0',
            'Active database transactions prevent discarding the isolated deployment')
    path = root / 'deployment-progress.private.json'
    evidence = dict(stopped=True, jobId=payload['jobId'], releaseTag=payload['releaseTag'],
                    recoveryRecord=str(root / 'recovery-record.private.json'), activeStatements=0, activeTransactions=0)
    if path.exists():
        progress = json.loads(path.read_text())
        require(progress.get('jobId') == payload['jobId'], 'Deployment progress belongs to another task')
        require(intruoyi_rehearsal_agent.process_start_identity(progress['pid']) != progress['processStart'],
                'Original remote deployment process remains active')
        evidence['progress'] = progress
    return evidence


def verify_production_stop(profile, payload, observed):
    """Prove original service recovery before the external acknowledgement or any migration."""
    from operation_journal import inspect as inspect_operation
    tag, job, proof = payload['releaseTag'], payload['jobId'], payload['productionStop']
    root = directory(profile, tag)
    require(profile['environment'] == 'prod' and re.fullmatch(r'JOB-[a-f0-9]{10}', job)
            and root.parent == Path(profile['operationLockRoot']) / 'attempts' / job
            and root.resolve() == root, 'Original production attempt directory required')
    op = proof['operationId']
    receipt = inspect_operation(profile, op, job)
    progress = json.loads((root/'deployment-progress.private.json').read_text('utf8'))
    require(receipt.get('action') == 'deploy' and receipt.get('status') == 'failed'
            and receipt.get('worker') == 'stopped' and receipt.get('errorType') == 'RuntimeBlocked'
            and progress.get('jobId') == job and progress.get('operationId') == op
            and progress.get('releaseTag') == tag and progress.get('phase') == 'failed',
            'Production stop receipt or progress differs')
    forbidden = ('external-recovery.private.json','deployment-pending.json','business-opened.private.json',
                 'manual-recovery-confirmed.private.json','runtime-opening-pending.private.json')
    before = root/'application-before-stop.private.json'
    require(not any((root/name).exists() for name in forbidden + tuple(DATABASE_SNAPSHOT_NAMES))
            and not any(root.glob('recovery-*')) and not any(root.glob('resume-*'))
            and list(root.glob('*-before-*.private.json')) == [before],
            'Effects exceed production writer stop')
    staged = json.loads((root/'stage-verified.json').read_text('utf8'))
    manifest = json.loads((root/'manifest.json').read_text('utf8'))
    require(manifest['releaseTag'] == tag and staged['manifestSha256'] == package_identity(manifest)
            and staged['archive']['archiveSha256'] == proof['packageSha256']
            and staged['archive']['manifestSha256'] == proof['manifestSha256'] == file_sha(root/'manifest.json'),
            'Original staged production package differs')
    require(remote.sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='" + tag + "';") == '0',
            'Production migration history prevents stop-only resolution')
    originals = json.loads(before.read_text('utf8'))
    ids = proof['containers']
    require(observed['fingerprint'] == payload['originFingerprint'] and observed['releaseTag'] == proof['sourceReleaseTag']
            and set(ids) == {'backend','frontend','database'} and set(originals) == {'backend','frontend'}
            and all(observed['components'][k]['containerId'] == ids[k] and observed['components'][k]['running']
                    for k in ids), 'Original production identity differs')
    def utc_time(value):
        require(value.endswith(('Z','+00:00')), 'UTC timestamp required')
        raw = re.sub(r'(\.\d{6})\d*$', r'\1', value.split('+')[0].rstrip('Z'))
        return datetime.strptime(raw, '%Y-%m-%dT%H:%M:%S.%f')
    started = {}
    for role, old in originals.items():
        current = remote.inspect(profile[role])
        require(old['Id'] == ids[role] and old['State']['Running'] and current['State']['Running']
                and all(current[k] == old[k] for k in ('Id','Image','Config','HostConfig'))
                and utc_time(current['State']['StartedAt']) > utc_time(progress['observedAt']),
                'Original production application restart unproven')
        started[role] = current['State']['StartedAt']
    return dict(recoveryKind='production-writer-stop', jobId=job, restored=True, databaseRestored=False,
                restoredFingerprint=observed['fingerprint'], originalContainerIds=ids, restartedAt=started,
                preStopCaptureSha256=file_sha(before), operationId=op, manifestSha256=proof['manifestSha256'],
                packageSha256=proof['packageSha256'])


def dispatch(payload):
    profile, action = payload['profile'], payload['action']
    if action.startswith('epoch-'):
        import online_acquisition
        try:
            return online_acquisition.dispatch(payload,globals())
        except ValueError as error:
            if re.fullmatch('[A-Z0-9_]{3,90}',str(error)):
                raise RuntimeBlocked(str(error)) from None
            raise RuntimeBlocked('EPOCH_DATA_INVALID') from None
    if action.startswith('archive-'):
        import online_replica
        try:
            return online_replica.dispatch(payload)
        except ValueError as exc:
            if re.fullmatch('[A-Z0-9_]{3,90}',str(exc)):
                raise RuntimeBlocked(str(exc)) from None
            raise
    if action in ('prepare-test-build','verify-test-preparation','abort-test-preparation'):
        import test_preparation_agent
        if action == 'prepare-test-build':
            return test_preparation_agent.prepare(profile,payload,globals())
        if action == 'abort-test-preparation':
            return test_preparation_agent.abort(profile,payload,globals())
        return test_preparation_agent.verify(profile,payload['preparation'],globals())
    if action == 'read-stopped-gxp':
        origin=inspect_stopped_origin(profile,payload['manifest'],payload['incident'],require_repair=False)
        require('infra_config' in remote.sql(profile,'SHOW TABLES;').splitlines(),'Saved GxP configuration table missing')
        columns={line.split('\t')[0] for line in remote.sql(profile,'DESCRIBE infra_config;').splitlines()}
        require({'config_key','value','type','visible','deleted'}<=columns,'Saved GxP configuration schema differs')
        rows=remote.sql(profile,"SELECT value,type,visible+0 FROM infra_config WHERE config_key='system.gxp.audit-mode' AND deleted=b'0';").splitlines()
        require(len(rows)==1 and rows[0] in ('FORMAL\t1\t1','DEVELOPMENT_DISABLED\t1\t1'),
                'Unique visible saved GxP mode required')
        return dict(source='verified-stopped-origin-database',authenticated=False,runtimeModeVerified=False,
                    gxpAuditMode=rows[0].split('\t')[0],originFingerprint=origin['fingerprint'],
                    originalJobId=payload['incident']['originalJobId'])
    if action == 'inspect-correction-origin':
        return inspect_stopped_origin(profile,payload['manifest'],payload['incident'],require_repair=False)
    if action == 'correct-imported-snapshots':
        return correct_imported_snapshots(profile,payload)
    if action == 'inspect-stopped-origin':
        return inspect_stopped_origin(profile,payload['manifest'],payload['incident'])
    if action == 'read-versions':
        return read_versions(profile)
    if action == 'read-database':
        from database_versions import read_database
        return read_database(remote, profile)
    if action in ('online-prepare','online-switch','online-check','online-cancel','online-drain','online-window'):
        from online import execute
        return execute(globals(),profile,payload)
    if action in ('blue-green-switch','blue-green-check'):
        from live_pair import execute
        return execute(globals(),profile,payload)
    if action == 'blue-green-drill':
        from blue_green import execute
        return execute(profile, payload, globals())
    if action.startswith('smart-test-'):
        from smart_agent import execute
        return execute(profile,payload,dict(globals(),smart_address=registered_backend_address))
    if action.startswith('frontend-patch-'):
        from frontend_patch_agent import execute
        return execute(profile,payload,globals())
    if action.startswith('backend-patch-'):
        from backend_patch_agent import execute
        return execute(profile,payload,globals())
    if action in ('artifact-inventory','artifact-remove','artifact-auto-clean'):
        from artifact_files import remote as artifacts
        try:
            return artifacts(profile,payload)
        except ValueError as error:
            raise RuntimeBlocked(str(error)) from error
    if action == 'inspect-operation':
        from operation_journal import inspect
        return inspect(profile, payload['originalOperationId'], payload['originalJobId'])
    if action == 'recovery-inventory':
        from intruoyi_recovery_agent import inventory
        return dict(resources=inventory(profile,globals()),mutations=False)
    if action in ('inspect-release-recovery','recover-release','accept-recovery'):
        import intruoyi_recovery_agent
        function = {'inspect-release-recovery':'migration_status','recover-release':'recover','accept-recovery':'accept'}[action]
        result = getattr(intruoyi_recovery_agent, function)(profile, payload, globals())
        return result
    if action.startswith('rehearsal-'):
        import intruoyi_rehearsal_agent
        try:
            return intruoyi_rehearsal_agent.dispatch(payload, globals())
        except Exception:
            if action in ('rehearsal-capture','rehearsal-restore'):
                intruoyi_rehearsal_agent.dispatch(dict(payload,action='rehearsal-job-progress',phase='failed'),globals())
            raise
    if action == 'observe':
        if payload.get('preparedSwitchJob'):
            return prepared_switch_observation(profile,payload['preparation'],payload['preparedSwitchJob'])
        return observe(profile)
    if action == 'resume-test-deployment-tail':
        result = resume_test_deployment_tail(profile, payload)
        if payload.get('preparation'):
            from test_preparation_agent import released
            released(profile, payload['preparation'])
        return result
    if action == 'verify-deployment-stopped':
        return verify_deployment_stopped(profile, payload)
    if action == 'verify-superseded-test-stop':
        return verify_superseded_test_stop(profile, payload)
    if action == 'verify-restoration':
        if 'productionStop' in payload:
            result = observe(profile)
            evidence = verify_production_stop(profile, payload, result)
            return dict(observation=result, recoveryEvidence=evidence)
        root = directory(profile, payload['releaseTag'])
        record = json.loads((root/'manual-recovery-confirmed.private.json').read_text())
        require(record.get('jobId') == payload['jobId'] and record.get('restored') is True,
                'Explicit recovery evidence for this original job is required')
        result = observe(profile)
        if record.get('recoveryKind') == 'capture-not-sealed':
            validate_quiescence_recovery(record, payload, result)
            from operation_journal import inspect as inspect_operation
            receipt = inspect_operation(profile, record.get('operationId'), payload['jobId'])
            require(receipt.get('action') == 'deploy' and receipt.get('status') == 'failed' and receipt.get('worker') == 'stopped',
                    'Capture-only restoration requires the stopped original failed deployment')
            require(not (root/'recovery-record.private.json').exists() and not (root/'deployment-pending.json').exists(),
                    'Capture-only recovery cannot close a sealed checkpoint or installed candidate')
            original = json.loads((root/'recovery-containers.private.json').read_text())
            require(file_sha(root/'recovery-containers.private.json') == record.get('containerCaptureSha256'), 'Original container capture changed')
            for role in ('frontend','backend','database','redis','minio'):
                require(remote.inspect(profile[role])['Id'] == original[profile[role]]['Id'], 'Original container identity changed: '+role)
            require(record.get('databaseRestored') is False and record.get('retainedCaptureFiles'), 'Explicit no-data-restore evidence required')
            for item in record['retainedCaptureFiles']:
                require(item['name'] in DATABASE_SNAPSHOT_NAMES + ('recovery-volume-0.tar','recovery-volume-1.tar'), 'Unregistered retained capture file')
                file = root/item['name']
                require(file.is_file() and not file.is_symlink() and file.stat().st_size == item['bytes'], 'Retained capture file differs')
            require(remote.sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='" + payload['releaseTag'] + "';") == '0',
                    'Migration records prevent capture-only recovery')
        elif record.get('recoveryKind') == 'external-pre-migration':
            validate_quiescence_recovery(record, payload, result)
            acknowledgement = json.loads((root/'external-recovery.private.json').read_text())
            require(profile['environment'] == 'prod' and record.get('databaseRestored') is False
                    and acknowledgement.get('mode') == 'external' and acknowledgement.get('operatorConfirmed') is True
                    and acknowledgement.get('releaseTag') == payload['releaseTag']
                    and acknowledgement.get('originFingerprint') == payload['originFingerprint']
                    and re.fullmatch('[0-9a-f]{64}', record.get('packageIdentity',''))
                    and acknowledgement.get('packageIdentity') == record['packageIdentity'],
                    'Bound external pre-migration recovery acknowledgement required')
            from operation_journal import inspect as inspect_operation
            receipt = inspect_operation(profile, record.get('operationId'), payload['jobId'])
            require(receipt.get('action') == 'deploy' and receipt.get('status') == 'failed' and receipt.get('worker') == 'stopped',
                    'Original failed deployment must be stopped')
            require(not (root/'recovery-record.private.json').exists() and not (root/'deployment-pending.json').exists()
                    and not any(root.glob('*-before-*.private.json'))
                    and not any((root/name).exists() for name in DATABASE_SNAPSHOT_NAMES),
                    'Effects exceed external pre-migration origin recovery')
            require(remote.sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='" + payload['releaseTag'] + "';") == '0',
                    'Migration records prevent external pre-migration recovery')
        elif record.get('recoveryKind') == 'no-migrations-started':
            validate_quiescence_recovery(record, payload, result)
            require(not (root/'recovery-record.private.json').exists() and not any((root/name).exists() for name in DATABASE_SNAPSHOT_NAMES)
                    and not (root/'deployment-pending.json').exists(), 'Effects exceed incomplete-snapshot recovery')
            partial = Path(record['incompleteSnapshotPath'])
            require(partial.parent == Path('/var/lib/docker/intruoyi-release-workflow/recovery-evidence') / payload['jobId']
                    and partial.name == 'recovery.incomplete.sql' and partial.is_file()
                    and partial.stat().st_size == record['incompleteSnapshotBytes']
                    and file_sha(partial) == record['incompleteSnapshotSha256'], 'Retained incomplete snapshot differs')
            require(remote.sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='" + payload['releaseTag'] + "';") == '0',
                    'Migration records prevent no-SQL recovery')
        else:
            require(not record.get('recoveryKind'), 'Unrecognized recovery kind')
            recovery = json.loads((root/'recovery-record.private.json').read_text())
            require(file_sha(database_snapshot_path(root, recovery)) == recovery.get('sha256') == record.get('snapshotSha256'),
                    'Recovery snapshot/evidence identity differs')
        require(result['fingerprint'] == payload['originFingerprint'] == record.get('restoredFingerprint'),
                'Actual restored origin differs from original job and recovery evidence')
        return dict(observation=result, recoveryEvidence=record)
    if action == 'repair-assistant-configuration':
        return repair_assistant_configuration(profile, payload)
    if action == 'dependencies':
        return dependencies(profile)
    if action == 'prerequisite-resources':
        return prerequisite_resources(profile, payload.get('candidate'), payload.get('preparation'))
    if action == 'acceptance-check':
        if payload.get('preparation'):
            from test_preparation_agent import verify, load, read_original
            verify(profile, payload['preparation'], globals())
            reservation, preparation_root = load(profile, payload['preparation'])
            originals = read_original(profile, reservation, preparation_root)
            value = acceptance_spec(profile,stopped_origin=True,prepared_backend=originals[profile['backend']])
        else:
            value = acceptance_spec(profile)
        return {'network': value['network'], 'backendIp': value['backendIp'], 'nginxSha256': hashlib.sha256(value['nginx'].encode()).hexdigest(), 'mutations': False}
    if action == 'preflight':
        return preflight(profile, payload['manifest'])
    if action == 'preflight-backup-source':
        from release_backup_source import preflight as source_preflight
        require(profile.get('environment') == 'prod', 'Registered backup source preflight is restricted to production')
        return source_preflight(profile, run=remote.run, inspect=remote.inspect)
    if action == 'stage-directory':
        if payload.get('preparation'):
            from test_preparation_agent import verify
            verify(profile,payload['preparation'],globals())
        else:
            check_fence(profile)
        root = Path(payload['directory'])
        require(root.parent == Path(profile['stagingRoot']) and re.fullmatch(r'\d{4}(-\d{2}){5}', root.name), 'Unregistered staging path')
        if root.exists() or root.is_symlink():
            reused = reuse_verified_stage(root, payload)
            storage = check_storage(profile, images_imported=True)
            check_candidate_capacity(profile,payload,'before-stop',storage)
            return reused
        storage = check_storage(profile)
        check_candidate_capacity(profile,payload,'before-upload',storage)
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        for item in payload['files']:
            path = (root / item['name']).resolve()
            require(root.resolve() in path.parents, 'Unsafe staged path')
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        return {'directory': str(root)}
    if action == 'verify-stage':
        if payload.get('preparation'):
            from test_preparation_agent import verify
            verify(profile,payload['preparation'],globals())
        else:
            check_fence(profile)
        storage = check_storage(profile)
        check_candidate_capacity(profile,payload,'before-expand',storage)
        root = directory(profile, payload['manifest']['releaseTag'])
        require(str(root) == payload['directory'], 'Staging target mismatch')
        require(payload['files'] == [{'name': item['name'], 'sha256': item['sha256']} for item in payload['manifest']['files']],
                'Staging file list differs from manifest')
        from release_capacity import package_capacity
        require(package_capacity(root,payload['manifest'],payload['archive']) == payload['capacity'],
                'Actual staged capacity facts differ; extraction and Docker import refused')
        archive_evidence = unpack_original_package(root, payload['manifest'], payload['archive'])
        verify_files(root, payload['files'])
        archives = [item for item in payload['files'] if item['name'].endswith(('.tar', '.tar.gz')) and 'image' in item['name']]
        require(len(archives) == 1, 'One explicit image archive required')
        remote.run(['docker', 'load', '-i', str(root / archives[0]['name'])], timeout=1800)
        for role in ('backend', 'frontend'):
            image = payload['manifest']['images'][role]['id']
            require(remote.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image]).decode().strip() == image, 'Imported image identity mismatch')
        private_json(root / 'stage-verified.json', {'manifestSha256': package_identity(payload['manifest']), 'files': payload['files'], 'archive': archive_evidence, 'validatedPreflights': payload['validatedPreflights']})
        return {'directory': str(root), 'verified': True, 'manifestSha256': package_identity(payload['manifest'])}
    if action == 'deploy':
        deployment_progress(profile, payload, 'running')
        try:
            if payload.get('blueGreen') is True:
                from live_pair import check_profile, compatible, seal, capture_original, ROLES
                check_profile(profile)
                compatible(payload['manifest']['executionPlans']['test'])
                mounts = capture_original({k:remote.inspect(profile[k]) for k in ROLES},
                                          payload['manifest']['baselines']['test'])
            result = deploy(profile, payload['manifest'])
            if payload.get('blueGreen') is True:
                result['pairProof'] = seal(globals(),profile,payload,result,mounts)
        except Exception:
            deployment_progress(profile, payload, 'failed')
            raise
        deployment_progress(profile, payload, 'succeeded')
        return result
    if action == 'health':
        backend = remote.inspect(profile['backend'])
        env = dict(value.split('=', 1) for value in backend['Config']['Env'])
        maintenance = effective_maintenance(backend)
        return health(profile, payload['releaseTag'], maintenance)
    if action == 'maintenance':
        if payload['enabled'] is False:
            return reopen(profile)
        raise RuntimeBlocked('Maintenance closing requires a fixed deployment manifest, writer inventory and recovery workflow; use deploy')
    raise RuntimeBlocked('Unsupported IntRuoyi runtime operation')


if __name__ == '__main__':
    try:
        payload = json.loads(PAYLOAD)
        if 'operationId' in payload:
            from operation_journal import execute
            result = execute(payload, dispatch)
        else:
            result = dispatch(payload)
        print(json.dumps({'ok': True, 'result': result}, ensure_ascii=True))
    except RuntimeBlocked as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=True))
    except Exception as error:
        # Never stringify exceptions that may contain SQL/credentials/configuration.
        print(json.dumps({'ok': False, 'error': 'Remote runtime operation failed: ' + type(error).__name__}))
