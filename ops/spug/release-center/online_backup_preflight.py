"""Read-only TEST to backup-server diagnostics. No acquisition, restore or promotion."""
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET

ACTION = 'backup-preflight'


def validate_request(payload):
    require(set(payload) == {'applicationId', 'target', 'confirmation', 'requestId', 'releaseTag'}
            and all(isinstance(v, str) for v in payload.values())
            and payload['applicationId'] == 'intruoyi' and payload['target'] == 'test'
            and payload['confirmation'] == 'CHECK' and re.fullmatch('[a-f0-9]{32}', payload['requestId'])
            and re.fullmatch(r'20\d\d(-\d\d){5}', payload['releaseTag']), '仅允许检查测试服当前版本')


def run_job(executor, job):
    from blue_green import baseline
    images = baseline(executor.state['environments']['test'], job['releaseTag'])
    result = diagnose(executor.c, executor.root.parent / 'private' / 'archive-review')
    require(result['source']['releaseTag'] == job['releaseTag'] and
            result['source']['images'] == [images[k] for k in ('frontend', 'backend')],
            '检查版本或镜像与登记不一致')
    from online_replica import bind_readback
    bind_readback(executor, result)
    job['result'] = result


def require(ok, code):
    if not ok:
        raise ValueError(code)


def validate_target(role, profile):
    hosts = {'test': '172.30.30.58', 'backup': '172.30.30.59'}
    require(role in hosts and profile.get('environment') == role and
            profile.get('host') == hosts[role], 'TARGET')
    if role == 'test':
        require(profile['entryUrl'] == 'http://172.30.30.58:8081' and
                profile['runtimeEnvironmentFile'] == '/opt/intruoyi/runtime/.env' and
                not profile.get('backupSourceBinding'), 'TARGET')


def references(rows, objects):
    sizes = collections.defaultdict(set)
    for key, size in rows:
        sizes[key].add(size)
    common = sizes.keys() & objects.keys()
    unmatched = {key for key in common if objects[key] not in sizes[key]}
    return dict(rows=len(rows), paths=len(sizes), missing=len(sizes.keys() - common),
                conflictingSizes=sum(len(v) > 1 for v in sizes.values()),
                unmatchedSizes=len(unmatched), unmatchedRows=sum(k in unmatched for k,_ in rows),
                differentRows=sum(k in common and objects[k] != size for k,size in rows),
                otherObjects=len(objects.keys() - common))


def same_release(tags):
    require(len(tags) >= 4 and len(set(tags)) == 1 and
            re.fullmatch(r'20\d\d(-\d\d){5}', tags[0] or ''), 'RELEASE')
    return tags[0]


def report(source, destination, review_base=None, node=None):
    # No sampled condition, including zero active transactions, proves a shared epoch.
    blockers = ['COMMON_SNAPSHOT_UNPROVEN']
    for condition, reason in (
        (source['unregisteredClients'], 'CLIENT_SCOPE'),
        (source['unregisteredBuckets'], 'BUCKET_SCOPE'),
        (source['unversioned'], 'UNVERSIONED_BUCKET'),
        (source['nonInnoDB'], 'NON_INNODB'),
        (source['transactions'], 'ACTIVE_TRANSACTIONS'),
        (source['references']['missing'], 'MISSING_OBJECTS'),
        (source['references']['unmatchedSizes'], 'SOURCE_SIZE_MISMATCH'),
        (destination['targetExists'], 'TARGET_OCCUPIED'),
    ):
        if condition:
            blockers.append(reason)
    if 'documents' in source:
        for key, code in (('batch','BATCH_ARCHIVE'),('copies','CONTROLLED_COPY')):
            counts = source['documents'][key]
            if not counts['total'] or counts['total'] != counts['verified']:
                blockers.append(code)
        if source['protected']['unprotected']:
            blockers.append('ARCHIVE_PROTECTION')
        blockers.extend(['ARCHIVE_REPLICA_UNPROVEN', 'SIGNATURE_RECOVERY_UNPROVEN'])
    review = {}
    if 'archiveFacts' in source:
        from archive_exceptions import classify
        source = source.copy()
        observed = source.pop('archiveFacts')
        require(len(observed) == source['documents']['batch']['missingRegistration'], 'ARCHIVE_COUNT')
        review['archiveReview'] = classify('TEST58', observed, review_base, node)
    return dict(status='BLOCKED', recoveryPointIssued=False, blockers=blockers, **review,
                observedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                source=source, destination=destination)


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=20).decode('utf-8').strip()


def identity(profile):
    live = json.loads(run('docker', 'inspect', *(profile[k] for k in
                       ('frontend', 'backend', 'database', 'redis', 'minio'))))
    require(len(live) == 5 and all(c['State']['Running'] for c in live), 'SERVICES')
    network = profile['acceptanceNetwork']
    backend = live[1]['NetworkSettings']['Networks'][network]['IPAddress']
    require(re.fullmatch(r'172\.29\.235\.(2[6-9]|3[0-2])', backend), 'BACKEND')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), RejectRedirect())
    with opener.open(profile['entryUrl'] + '/release-info.json', timeout=5) as response:
        gateway = response.headers.get('X-Online-Release')
        metadata = json.load(response)
    with opener.open('http://' + backend + ':48081/actuator/release', timeout=5) as response:
        state = json.load(response)
    require(state['maintenance'] is False and state['startupReady'] is True, 'MAINTENANCE')
    with opener.open(profile['entryUrl'] + '/actuator/health', timeout=5) as response:
        require(json.load(response)['status'] == 'UP', 'HEALTH')
    env = Path(profile['runtimeEnvironmentFile'])
    require(env.is_file() and not env.is_symlink(), 'ENV')
    tags = re.findall(r'^IMAGE_TAG=(.*)$', env.read_text('utf-8'), re.M)
    require(len(tags) == 1, 'ENV')
    tag = same_release([tags[0], metadata['releaseTag'], gateway, state['releaseTag']])
    for role, row in zip(('frontend', 'backend'), live):
        image = run('docker', 'image', 'inspect', '--format', '{{.Id}}', 'intruoyi-' + role + ':' + tag)
        require(image == row['Image'], 'IMAGE')
    require(re.fullmatch('[a-f0-9]{40}', metadata['sourceCommit']), 'GIT')
    return dict(releaseTag=tag, sourceCommit=metadata['sourceCommit'],
                containers=[c['Id'][:12] for c in live],
                images=[c['Image'] for c in live[:2]],
                started=[c['State']['StartedAt'] for c in live]), live


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('REDIRECT')


def compare_links(rows, observed):
    counts = dict(total=len(rows), verified=0, missingRegistration=0, invalidMetadata=0,
                  missingObject=0, sizeMismatch=0, hashMismatch=0)
    require(len({row[0] for row in rows}) == len(rows), 'DUPLICATE_BUSINESS_ROW')
    for _, present, valid, key, size, digest in rows:
        if present != '1':
            reason = 'missingRegistration'
        elif valid != '1' or not size.isdigit() or not re.fullmatch('[a-fA-F0-9]{64}', digest):
            reason = 'invalidMetadata'
        elif key not in observed:
            reason = 'missingObject'
        elif int(size) != observed[key][0]:
            reason = 'sizeMismatch'
        elif digest.lower() != observed[key][1]:
            reason = 'hashMismatch'
        else:
            reason = 'verified'
        counts[reason] += 1
    return counts


def business_links(sql):
    # Start from the business tables so a missing infra_file cannot disappear from the count.
    statements = {
        'batch': """SELECT a.id, f.id IS NOT NULL AND f.deleted=0,
            f.config_id=28 AND f.type='application/pdf' AND a.file_size=f.size,
            HEX(f.path), a.file_size, a.sha256
            FROM `ruoyi-vue-pro`.mes_pro_batch_record_execution_archive a
            LEFT JOIN `ruoyi-vue-pro`.infra_file f ON f.id=a.file_id
            WHERE a.deleted=0 AND a.archive_status='SEALED' ORDER BY a.id""",
        'copies': """SELECT s.id, f.id IS NOT NULL AND f.deleted=0,
            f.config_id=28 AND f.type='application/pdf' AND b.tenant_id=s.tenant_id
            AND b.controlled_file_id=s.controlled_file_id AND BINARY b.controlled_copy_object_key=BINARY f.path
            AND b.controlled_copy_hash_algorithm='SHA256',
            HEX(f.path), f.size, b.controlled_copy_sha256
            FROM `ruoyi-vue-pro`.dcc_controlled_file_signature s
            LEFT JOIN `ruoyi-vue-pro`.dcc_controlled_file_signature_binding b ON b.signature_id=s.id AND b.deleted=0
            LEFT JOIN `ruoyi-vue-pro`.infra_file f ON f.id=b.controlled_copy_file_id
            WHERE s.deleted=0 AND s.evidence_status='VALID' ORDER BY s.id"""
    }
    result = {}
    for name, statement in statements.items():
        result[name] = []
        for row in sql(statement):
            idx, present, valid, path, size, digest = row.split('\t')
            key = bytes.fromhex(path).decode('utf-8') if path != 'NULL' else ''
            result[name].append((idx, present, valid, key, size, digest))
    return result


def lock_state(headers, now):
    mode = headers.get('x-amz-object-lock-mode')
    until = headers.get('x-amz-object-lock-retain-until-date')
    hold = headers.get('x-amz-object-lock-legal-hold', 'OFF')
    require(hold in ('ON', 'OFF') and ((mode is None and until is None) or
            (mode in ('COMPLIANCE','GOVERNANCE') and until and until.endswith('Z'))), 'LOCK_METADATA')
    active = bool(until and datetime.datetime.fromisoformat(until[:-1]+'+00:00') > now)
    return hold == 'ON', active


def read_document(client, name, entry):
    # Never persist or return file bodies. Require the exact version when one exists.
    version = entry['versionId']
    if name == 'yudao' and version == 'null':
        response = client._get(name, entry['key'])
        headers = {k.lower():v for k,v in response.headers.items()}
    else:
        require(version and version != 'null', 'UNBOUND_VERSION')
        response, headers = client.content(name, entry['key'], version)
    with response:
        require(response.status == 200 and headers.get('x-amz-version-id','null') == version
                and headers.get('etag') == entry['etag']
                and headers.get('content-length') == str(entry['size']), 'OBJECT_CHANGED')
        size, digest = 0, hashlib.sha256()
        while True:
            chunk = response.read(128*1024)
            if not chunk:
                break
            size += len(chunk)
            require(size <= entry['size'], 'OBJECT_SIZE')
            digest.update(chunk)
        require(size == entry['size'], 'OBJECT_SIZE')
    return (size, digest.hexdigest()), headers


def protected_versions(client, name, entries):
    require(client.replica_configuration(name,'object-lock').get('enabled') is True, 'ARCHIVE_LOCK')
    counts = dict(versions=0, held=0, retained=0, unprotected=0, deleteMarkers=0)
    now = datetime.datetime.now(datetime.timezone.utc)
    digest = hashlib.sha256()
    for entry in entries:
        if entry['kind'] == 'delete-marker':
            counts['deleteMarkers'] += 1
            continue
        content, headers = read_document(client, name, entry)
        held, retained = lock_state(headers, now)
        counts['versions'] += 1
        counts['held'] += held
        counts['retained'] += retained
        counts['unprotected'] += not (held or retained)
        locks = {k:v for k,v in headers.items() if k.startswith('x-amz-object-lock-')}
        digest.update(json.dumps([entry,content,locks], sort_keys=True).encode()+b'\n')
    require(counts['versions'] > 0, 'ARCHIVE_EMPTY')
    return dict(counts, inventorySha256=digest.hexdigest(), observedAt=now.isoformat())


def inventory(profile, container, links):
    from formal_s3_export import ReadOnlyS3
    address = container['NetworkSettings']['Networks'][profile['acceptanceNetwork']]['IPAddress']
    require(address == '172.29.235.23', 'MINIO_ENDPOINT')
    mounts = {m['Destination']: Path(m['Source']) for m in container['Mounts']}

    def secret(key):
        path = mounts['/run/recovery/minio-root-' + key]
        require(path.is_file() and not path.is_symlink(), 'MINIO_MOUNT')
        return path.read_text('utf-8').strip()

    client = ReadOnlyS3('http://' + address + ':9000', secret('user'), secret('password'))
    with client._get('') as response:
        names = [n.text for n in ET.fromstring(response.read()).iter() if n.tag.endswith('}Name')]
    require('yudao' in names and len(names) == len(set(names)), 'BUCKET_LIST')
    buckets, files, observed = [], {}, {}
    archive = 'edhr-protected-storage-20260601'
    require(archive in names and archive in profile['minioBuckets'], 'ARCHIVE_BUCKET')
    wanted = {row[3] for rows in links.values() for row in rows if row[1:3] == ('1','1')}
    for name in sorted(names):
        client.multipart_empty(name)
        with client._get(name, params=[('versioning', '')]) as response:
            enabled = any(n.tag.endswith('}Status') and n.text == 'Enabled'
                          for n in ET.fromstring(response.read()).iter())
        cursor, seen, entries = None, set(), []
        while True:
            require(cursor not in seen and len(seen) < 1024, 'VERSION_CURSOR')
            seen.add(cursor)
            page, cursor = client.versions(name, cursor)
            entries.extend(page)
            if not cursor:
                break
        latest = [x for x in entries if x['isLatest']]
        require(len(latest) == len({x['key'] for x in entries}) == len({x['key'] for x in latest})
                and len(entries) == len({(x['key'], x['versionId']) for x in entries}), 'VERSION_LIST')
        objects = {x['key']: x['size'] for x in latest if x['kind'] == 'version'}
        if name == archive:
            protected = protected_versions(client, name, entries)
        if name == 'yudao':
            files = objects
            for entry in latest:
                if entry['key'] in wanted and entry['kind'] == 'version':
                    observed[entry['key']] = read_document(client, name, entry)[0]
        buckets.append(dict(primary=name == 'yudao', registered=name in profile['minioBuckets'],
                            versioned=enabled, current=len(objects), currentBytes=sum(objects.values()),
                            versions=len(entries), deleteMarkers=sum(x['kind'] == 'delete-marker' for x in entries),
                            listSha256=hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()))
    documents = {k:compare_links(rows, observed) for k,rows in links.items()}
    return dict(buckets=buckets, documents=documents, protected=protected,
                unregisteredBuckets=len(set(names) ^ set(profile['minioBuckets'])),
                unversioned=sum(not b['versioned'] for b in buckets)), files


def source(profile):
    result, live = identity(profile)

    def sql(statement):
        return run('docker', 'exec', live[2]['Id'], 'mysql',
                   '--defaults-extra-file=/run/recovery/mysql-client.cnf', '-N', '-B', '-e', statement).splitlines()

    engines = sql("SELECT ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA='ruoyi-vue-pro' "
                  "AND TABLE_TYPE='BASE TABLE'")
    require(engines and sql("SELECT JSON_UNQUOTE(JSON_EXTRACT(config,'$.bucket')) "
                            "FROM `ruoyi-vue-pro`.infra_file_config WHERE id=28") == ['yudao'], 'DATABASE')
    import archive_exceptions
    links = business_links(sql)
    missing = sql(archive_exceptions.SQL)
    require([line.split('\t',1)[0] for line in missing] ==
            [idx for idx, present, *_ in links['batch'] if present != '1'], 'ARCHIVE_SCOPE')
    buckets, objects = inventory(profile, live[-1], links)
    require(links == business_links(sql) and missing == sql(archive_exceptions.SQL), 'BUSINESS_LINKS_CHANGED')
    rows = sql('SELECT HEX(path),size FROM `ruoyi-vue-pro`.infra_file WHERE config_id=28 AND deleted=0')
    require(rows, 'NO_REFERENCES')
    refs = [(bytes.fromhex(k).decode('utf-8'), int(size)) for k, size in (row.split('\t') for row in rows)]
    clients = set(sql("SELECT DISTINCT SUBSTRING_INDEX(HOST,':',1) FROM information_schema.PROCESSLIST "
                      "WHERE ID <> CONNECTION_ID()"))
    require(profile['writers'] == [profile['backend']], 'WRITERS')
    registered = live[1]['NetworkSettings']['Networks'][profile['acceptanceNetwork']]['IPAddress']
    transactions = int(sql('SELECT COUNT(*) FROM information_schema.INNODB_TRX')[0])
    require(identity(profile)[0] == result, 'SOURCE_CHANGED')
    return dict(result, **buckets, tables=len(engines), nonInnoDB=sum(x != 'InnoDB' for x in engines),
                transactions=transactions, unregisteredClients=len(clients - {registered}),
                references=references(refs, objects), archiveFacts=archive_exceptions.facts(missing))


def destination(tag):
    root = Path('/mnt/intruoyi-data')
    require(root.is_mount() and root.resolve() == root and
            run('findmnt', '-n', '-T', str(root), '-o', 'FSTYPE') in ('ext4', 'xfs'), 'DATA_DISK')
    engine = Path(run('docker', 'info', '--format', '{{.DockerRootDir}}'))
    require(root in engine.resolve().parents and engine.stat().st_dev == root.stat().st_dev, 'DOCKER_DISK')
    target = root / ('test58-online-' + tag)
    return dict(targetExists=os.path.lexists(target), freeBytes=shutil.disk_usage(root).free,
                existingContainers=len(run('docker', 'ps', '-aq').splitlines()))


def observe(profile, tag):
    import fcntl
    role = profile['environment']
    validate_target(role, profile)
    addresses = re.findall(r'\sinet\s+([0-9.]+)/\d+\s', run('ip', '-o', '-4', 'addr'))
    require(profile['host'] in addresses, 'HOST_IDENTITY')
    lock = Path(profile['stagingRoot']) / 'runtime-operation.lock'
    require(lock.is_file() and lock.resolve() == lock, 'LOCK')
    with lock.open('rb') as stream:
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return source(profile) if role == 'test' else destination(tag)

def probe(runtime, role, tag=None):
    profile = runtime.profile(role)
    validate_target(role, profile)
    keys = ['host', 'environment', 'stagingRoot']
    script = 'import types,sys\n'
    python = profile['python']
    if role == 'test':
        python = '/opt/intruoyi-release-python/3.12.15-20261003/python/bin/python3'
        keys += ['frontend', 'backend', 'redis', 'database', 'minio', 'entryUrl',
                 'runtimeEnvironmentFile', 'acceptanceNetwork', 'writers', 'minioBuckets']
        formal = Path(__file__).resolve().parents[2] / 'backup_engine' / 'formal'
        for module, folder in (('formal_snapshot_linux', formal), ('formal_s3_export', formal),
                               ('archive_exceptions', Path(__file__).parent)):
            code = (folder / (module + '.py')).read_text('utf-8')
            script += ('m = types.ModuleType(%r)\nsys.modules[m.__name__] = m\n'
                       'exec(compile(%r,m.__name__,"exec"),m.__dict__)\n') % (module, code)
    else:
        require(re.fullmatch(r'20\d\d(-\d\d){5}', tag or ''), 'RELEASE')
    args = {key: profile[key] for key in keys}
    script += 'scope = {"__name__":"diagnostic"}\nexec(%r,scope)\n' % Path(__file__).read_text('utf-8')
    script += 'print(json.dumps(scope["observe"](%r, %r)))\n' % (args, tag)
    script = 'import json\n' + script
    result = subprocess.run(['ssh', *runtime.ssh_options(), 'root@' + profile['host'], python, '-IB', '-'],
                            input=script.encode('utf-8'), capture_output=True, timeout=120)
    if result.returncode:
        lines = result.stderr.decode('utf-8', errors='replace').splitlines()
        codes = [m.group(1) for line in lines if (m := re.fullmatch(
            r'(?:ValueError|formal_snapshot_linux.FormalSnapshotError): ([A-Z0-9_]+)', line))]
        raise ValueError(role + ':' + (codes[-1] if codes else 'REMOTE_PROBE_FAILED'))
    return json.loads(result.stdout)


def diagnose(config, review_base):
    from intruoyi_runtime import Runtime
    require(config['executionMode'] in ('windows-service', 'portable-console'), 'SSH_PROFILE')
    runtime = Runtime(config)
    for role in ('test', 'backup'):
        validate_target(role, runtime.profile(role))
    data = probe(runtime, 'test')
    require('archiveFacts' in data, 'ARCHIVE_SCOPE')
    return report(data, probe(runtime, 'backup', data['releaseTag']), review_base,
                  config['loginVerification']['nodePath'])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    options = parser.parse_args()
    config = json.loads(options.config.read_text('utf-8-sig'))
    print(json.dumps(diagnose(config, options.config.resolve().parent / 'private' / 'archive-review'), indent=2))
    sys.exit(2)  # Observations are not release or restore approval.
