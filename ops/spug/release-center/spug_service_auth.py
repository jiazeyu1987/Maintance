"""Narrow server authentication and response projection for the runtime-control adapter."""
import hmac
import json
import re


_ROUTE = re.compile(r'^/applications/intruoyi/(identity|requests/([a-zA-Z0-9-]{8,80})|jobs/(JOB-[a-zA-Z0-9-]+)|actions/(build-release|publish-test))$')
_COMMIT = re.compile(r'^[a-f0-9]{40}$')
_SHA = re.compile(r'^[a-f0-9]{64}$')
_TAG = re.compile(r'^\d{4}(?:-\d{2}){5}$')
_SERVICE_CONTRACT_VERSION = 'SpugRuntimeControl/v1'
_CAPABILITY_KEYS = ('sourceSyncConfigured', 'requestLookup', 'reservedTagAllocation',
                    'externalPublishBinding', 'prepareTest', 'parallelTestPreparation')


def project_identity_capabilities(value):
    """Project an executor identity and default absent capabilities to false."""
    application = value.get('application') if isinstance(value, dict) else None
    if (not isinstance(value, dict) or value.get('schemaVersion') != 'ReleaseExecutorIdentity/v1'
            or not isinstance(application, dict) or application.get('id') != 'intruoyi'):
        raise ValueError('Release executor identity is invalid')
    caps = value.get('capabilities', {})
    if not isinstance(caps, dict):
        raise ValueError('Release executor identity capabilities are invalid')
    return dict(schemaVersion='ReleaseExecutorIdentity/v1',
                contractVersion=value.get('contractVersion') if value.get('contractVersion') == _SERVICE_CONTRACT_VERSION else None,
                application=dict(id='intruoyi'),
                capabilities={key: caps.get(key) is True for key in _CAPABILITY_KEYS})


def service_capabilities_available(identity):
    caps = identity.get('capabilities') if isinstance(identity, dict) else None
    return (isinstance(identity, dict) and identity.get('contractVersion') == _SERVICE_CONTRACT_VERSION
            and isinstance(caps, dict) and all(caps.get(key) is True for key in _CAPABILITY_KEYS))


def service_key_configured(value):
    return (isinstance(value, str) and not value.startswith('REPLACE_WITH_')
            and re.fullmatch(r'[A-Za-z0-9._~+/=-]{32,512}', value) is not None)


def authorize_service_request(*, configured_key, supplied_key, method, path, payload, headers):
    if not service_key_configured(configured_key):
        raise ValueError('Release service authentication is not configured')
    if not isinstance(supplied_key, str) or not hmac.compare_digest(configured_key, supplied_key):
        raise ValueError('Invalid release service credential')
    if any(name.lower() == 'origin' for name in headers):
        raise ValueError('Service requests must not use browser Origin authentication')
    match = _ROUTE.fullmatch(path)
    if not match:
        raise ValueError('Release service route is not allowed')
    if method == 'GET' and match.group(1) in ('identity',) or method == 'GET' and match.group(2):
        return 'service:runtime-control'
    if method == 'GET' and match.group(3):
        return 'service:runtime-control'
    action = match.group(4)
    if method != 'POST' or action not in ('build-release', 'publish-test'):
        raise ValueError('Release service action is not allowed')
    if not isinstance(payload, dict) or payload.get('applicationId') != 'intruoyi':
        raise ValueError('Release service application identity mismatch')
    if not isinstance(payload.get('requestId'), str) or not re.fullmatch(r'[a-zA-Z0-9-]{8,80}', payload['requestId']):
        raise ValueError('Release service request identity required')
    if action == 'build-release':
        if set(payload) != {'applicationId', 'requestId', 'commit', 'prepareTest', 'synchronizeApprovedSource'} \
                or not _COMMIT.fullmatch(str(payload.get('commit', ''))) or payload.get('prepareTest') is not True \
                or payload.get('synchronizeApprovedSource') is not True or 'releaseTag' in payload:
            raise ValueError('Release service build payload is invalid')
    else:
        if set(payload) != {'applicationId', 'requestId', 'releaseTag', 'expectedBuildJobId',
                            'expectedExternalPackageSha256', 'expectedExternalManifestSha256'} \
                or not _TAG.fullmatch(str(payload.get('releaseTag', ''))) \
                or not re.fullmatch(r'JOB-[a-f0-9]{10}', str(payload.get('expectedBuildJobId', ''))) \
                or not _SHA.fullmatch(str(payload.get('expectedExternalPackageSha256', ''))) \
                or not _SHA.fullmatch(str(payload.get('expectedExternalManifestSha256', ''))):
            raise ValueError('Release service publish binding is invalid')
    return 'service:runtime-control'


def forward_service_request(registry, method, path, payload):
    app, route = registry.resolve(path, method, payload)
    status, raw = registry.request(app, route, method, payload, 'runtime-control-service',
                                   identity_validator=service_capabilities_available if method == 'POST' else None)
    code, body = service_response(path, status, raw)
    if code == 200 and method == 'GET' and route.startswith('/jobs/'):
        original = json.loads(raw)
        if original.get('action') == 'publish-test' and original.get('status') == 'failed':
            proof = _test_login_recheck(registry, app, original)
            if proof:
                response = json.loads(body)
                response['job']['testLoginRecheck'] = proof
                body = json.dumps(response, separators=(',', ':')).encode('utf-8')
    return code, body


def _test_login_recheck(registry, app, original):
    """Join the failed publication with its executor-owned reverse reference. Never trust payload fields."""
    job_id = original.get('reconciledBy')
    prior = original.get('id')
    tag = original.get('releaseTag')
    sealed = original.get('externalPackageBinding')
    if (original.get('target') != 'test' or original.get('currentStep') != 'technical-login'
            or original.get('effectsStarted') is not True or original.get('superseded') is not True
            or original.get('resolution') or original.get('testEnvironmentRecovery')
            or not isinstance(job_id, str) or not re.fullmatch(r'JOB-[0-9a-f]{10}', job_id)
            or not isinstance(sealed, dict) or sealed.get('releaseTag') != tag
            or job_id in (prior, sealed.get('buildJobId'))
            or not _TAG.fullmatch(str(tag)) or not _TAG.fullmatch(str(original.get('finishedAt')))
            or not all(_SHA.fullmatch(str(sealed.get(k))) for k in ('packageSha256', 'manifestSha256'))):
        return None

    def matches(job, expected):
        evidence = job.get('technicalVerification')
        if not isinstance(evidence, dict) or evidence.get('status') != expected:
            return False
        if any(evidence.get(k) != v for k, v in binding(job['id']).items()):
            return False
        checks = evidence.get('checks')
        return isinstance(checks, dict) and all(
            isinstance(checks.get(key), dict) and checks[key].get('status') == status
            for key, status in [('version', 'passed'), ('upgrade', 'passed'), ('login', expected)])

    def binding(owner):
        return dict(jobId=owner, env='test', releaseTag=tag, packageSha256=sealed['packageSha256'])

    if not matches(original, 'failed'):
        return None
    status, raw = registry.request(app, '/jobs/' + job_id, 'GET', {}, 'runtime-control-service')
    if status != 200:
        raise ValueError('SPUG_TEST_RECHECK_LOOKUP_FAILED')
    verified = json.loads(raw)
    if (not isinstance(verified, dict) or verified.get('id') != job_id
            or verified.get('action') != 'verify-test' or verified.get('target') != 'test'
            or verified.get('releaseTag') != tag or verified.get('status') != 'succeeded'
            or not _TAG.fullmatch(str(verified.get('createdAt')))
            or verified['createdAt'] <= original['finishedAt'] or not matches(verified, 'passed')):
        return None
    evidence = verified['technicalVerification']
    links = evidence.get('reconcilesJobIds')
    receipt = evidence['checks']['login'].get('evidence')
    if (not isinstance(links, list) or links.count(prior) != 1 or not isinstance(receipt, dict)
            or receipt.get('binding') != binding(job_id) or receipt.get('status') != 'passed'
            or not all(receipt.get(key) is True for key in
                       ('authenticated', 'authenticationResponseObserved', 'authenticatedShellVisible'))):
        return None
    return dict(version='TestLoginRecheck/v1', jobId=job_id, originalJobId=prior,
                requestId=original['requestId'], releaseTag=tag, target='test',
                packageSha256=sealed['packageSha256'], manifestSha256=sealed['manifestSha256'],
                checks={key: evidence['checks'][key]['status'] for key in ('version', 'upgrade', 'login')})


def _summary(job):
    payload = job.get('payload', {}) if isinstance(job.get('payload'), dict) else {}
    result = {key: job[key] for key in ('id', 'requestId', 'action', 'status', 'target', 'releaseTag',
                                         'currentStep', 'createdAt', 'finishedAt') if key in job}
    if payload.get('commit') and _COMMIT.fullmatch(payload['commit']):
        result['sourceCommit'] = payload['commit']
    sealed = job.get('sealedPackage')
    if isinstance(sealed, dict):
        result['sealedPackage'] = {key: sealed[key] for key in ('releaseTag', 'gitCommit', 'packageSha256',
                                                               'manifestSha256', 'stage') if key in sealed}
    preparation = job.get('testPreparation')
    if isinstance(preparation, dict):
        status = preparation.get('status')
        selected = {}
        if isinstance(status, str) and re.fullmatch(r'[a-z][a-z0-9-]{0,47}', status):
            selected['status'] = status
        build_status = preparation.get('buildStatus')
        if isinstance(build_status, str) and re.fullmatch(r'[a-z][a-z0-9-]{0,47}', build_status):
            selected['buildStatus'] = build_status
        binding = preparation.get('binding')
        if isinstance(binding, dict):
            selected['binding'] = {key: binding[key] for key in ('version', 'buildJobId', 'releaseTag', 'gitCommit')
                                   if key in binding}
        result['testPreparation'] = selected
    external = job.get('externalPackageBinding')
    if isinstance(external, dict):
        result['externalPackageBinding'] = {key: external[key] for key in ('buildJobId', 'packageSha256', 'manifestSha256', 'releaseTag')
                                            if key in external}
    recovery = job.get('testEnvironmentRecovery')
    if isinstance(recovery, dict) and recovery.get('version') == 'TestEnvironmentRecovery/v1' \
            and recovery.get('status') == 'recovered' and recovery.get('target') == 'test' \
            and recovery.get('releaseTag') == job.get('releaseTag') \
            and recovery.get('requestId') == job.get('requestId') \
            and recovery.get('baselineRestored') is True \
            and isinstance(recovery.get('recoveryJobId'), str) \
            and re.fullmatch(r'JOB-[a-f0-9]{10}', recovery['recoveryJobId']):
        receipt = recovery.get('receipt')
        if isinstance(receipt, dict) and receipt.get('originalJobId') == job.get('id') \
                and receipt.get('phase') == 'opened' \
                and receipt.get('confirmedByJobId') == recovery['recoveryJobId'] \
                and isinstance(receipt.get('jobId'), str) \
                and re.fullmatch(r'JOB-[a-f0-9]{10}', receipt['jobId']):
            result['testEnvironmentRecovery'] = dict(
                version='TestEnvironmentRecovery/v1', status='recovered', target='test',
                releaseTag=recovery['releaseTag'], requestId=recovery['requestId'],
                baselineRestored=True, recoveryJobId=recovery['recoveryJobId'],
                receipt={key: receipt[key] for key in
                         ('jobId', 'originalJobId', 'phase', 'confirmedByJobId')})
    technical = job.get('technicalVerification')
    if (isinstance(technical, dict) and isinstance(technical.get('checks'), dict)
            and job.get('action') == 'publish-test' and job.get('target') == 'test'
            and technical.get('status') == 'passed' and technical.get('env') == 'test'
            and technical.get('jobId') == job.get('id')
            and technical.get('releaseTag') == job.get('releaseTag')
            and isinstance(external, dict) and external.get('packageSha256')
            and technical.get('packageSha256') == external['packageSha256']):
        checks = technical['checks']
        result['technicalChecks'] = {key: value.get('status') for key, value in checks.items()
                                     if key in ('version', 'upgrade', 'login') and isinstance(value, dict)
                                     and isinstance(value.get('status'), str)}
    source_sync = job.get('sourceSync')
    if isinstance(source_sync, dict):
        if (source_sync.get('status') in ('running', 'passed', 'failed')
                and isinstance(source_sync.get('commit'), str)
                and _COMMIT.fullmatch(source_sync['commit'])
                and isinstance(source_sync.get('headPreserved'), bool)):
            result['sourceSync'] = {key: source_sync[key]
                                    for key in ('status', 'commit', 'headPreserved')}
    if job.get('errorCode') and re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}', job['errorCode']):
        result['errorCode'] = job['errorCode']
    return result


def service_response(path, status, raw):
    if status not in (200, 202):
        body = json.dumps({'errorCode': 'RELEASE_EXECUTOR_REJECTED'}, separators=(',', ':')).encode('utf-8')
        return status, body
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
    if path.endswith('/identity'):
        try:
            value = project_identity_capabilities(value)
        except ValueError:
            return 502, b'{"error":"RELEASE_EXECUTOR_IDENTITY_INVALID"}'
    elif '/requests/' in path:
        if not isinstance(value, dict) or not isinstance(value.get('found'), bool) or not isinstance(value.get('requestId'), str):
            return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
        request_id = path.rsplit('/', 1)[-1]
        if value['requestId'] != request_id or value['found'] != ('job' in value):
            return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
        value = dict(found=value['found'], requestId=request_id,
                     **({'job': _summary(value['job'])} if value['found'] and isinstance(value.get('job'), dict) else {}))
        if value['found'] and 'job' not in value:
            return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
    elif '/jobs/' in path:
        if not isinstance(value, dict) or value.get('id') != path.rsplit('/', 1)[-1]:
            return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
        value = dict(found=True, job=_summary(value))
    else:
        if not isinstance(value, dict) or not value.get('id') or not value.get('requestId'):
            return 502, b'{"error":"RELEASE_EXECUTOR_RESPONSE_INVALID"}'
        value = _summary(value)
    return status, json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
