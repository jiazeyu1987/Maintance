"""Checks for the exact committed inputs and actual backend image, before sealing."""
import io
import json
from pathlib import Path
import subprocess
import tempfile
import time
import zipfile
from offline_probe_diagnostics import ProbeEvidence, sanitize

from executor import digest, require

MES_PREFIX = 'cn/iocoder/yudao/module/mes/service/pro/route/'
MES_CLASSES = ('MesRouteSnapshotMigrationCli', 'MesRouteLegacySummaryIdentity', 'MesRouteLegacySummaryMigration')
RUNTIME_CLASS = 'cn/iocoder/yudao/framework/tracer/config/ReleaseRuntimeEndpoint'
SOURCE_FILES = (
    'IntRuoyiBackend/pom.xml', 'IntRuoyiFronted/package.json', 'IntRuoyiFronted/pnpm-lock.yaml',
    'IntRuoyiBackend/sql/mysql/release-sources.json', 'scripts/preflight/check-menu-migrations.py',
    'IntRuoyiBackend/sql/mysql/database-contracts/catalog.json',
    'IntRuoyiBackend/yudao-framework/yudao-spring-boot-starter-monitor/src/main/java/'+RUNTIME_CLASS+'.java',
    'IntRuoyiBackend/yudao-framework/yudao-spring-boot-starter-monitor/src/main/java/cn/iocoder/yudao/framework/tracer/config/ReleaseActivationController.java',
    'IntRuoyiBackend/yudao-framework/yudao-common/src/main/java/cn/iocoder/yudao/framework/common/release/ReleaseActivationFiles.java',
    'IntRuoyiBackend/yudao-framework/yudao-spring-boot-starter-job/src/main/java/cn/iocoder/yudao/framework/quartz/config/ReleaseScheduledProcessor.java',
    'IntRuoyiBackend/yudao-module-bpm/src/main/java/cn/iocoder/yudao/module/bpm/framework/flowable/config/ReleaseFlowableWriter.java',
    *('IntRuoyiBackend/yudao-module-mes/src/main/java/'+MES_PREFIX+name+'.java' for name in MES_CLASSES),
)


def validate_source_contract(executor, commit):
    command = ['git', '-C', executor.c['repo']]
    require(executor.run(command+['rev-parse', commit+'^{commit}'], timeout=30).decode().strip() == commit,
            'Requested source commit does not exist')
    entries = executor.run(command+['ls-tree', '-r', '-z', commit, '--', *SOURCE_FILES], timeout=30)
    available = {}
    for row in entries.split(b'\0'):
        if row:
            identity, name = row.split(b'\t', 1)
            mode, kind, _ = identity.split()
            if kind == b'blob' and mode in (b'100644', b'100755'):
                available[name.decode('utf-8')] = True
    missing = sorted(set(SOURCE_FILES)-available.keys())
    require(not missing, 'Selected committed source lacks required release contracts: '+', '.join(missing)+
            '; select or integrate a commit containing the release fixes; uncommitted repairs are excluded')
    return dict(commit=commit, requiredFiles=len(SOURCE_FILES), uncommittedChangesIncluded=False)


def validate_required_gxp_mode(config, actual):
    require(actual in ('FORMAL', 'DEVELOPMENT_DISABLED'), 'Saved GxP mode is invalid')
    if 'requiredGxpAuditMode' in config:
        expected = config['requiredGxpAuditMode']
        require(expected in ('FORMAL', 'DEVELOPMENT_DISABLED'), 'Required GxP mode is invalid')
        require(actual == expected, 'Saved GxP mode differs from requiredGxpAuditMode; configuration was not changed')


def verify_backend_jar(path):
    require(Path(path).is_file(), 'Actual backend image JAR is missing')
    requirements = {'yudao-module-mes-': [MES_PREFIX+n for n in MES_CLASSES],
                    'yudao-spring-boot-starter-monitor-': [RUNTIME_CLASS, 'cn/iocoder/yudao/framework/tracer/config/ReleaseActivationController'],
                    'yudao-common-': ['cn/iocoder/yudao/framework/common/release/'+n for n in ('ReleaseActivationFiles', 'ReleaseGate', 'ReleaseWriter')],
                    'yudao-spring-boot-starter-job-': ['cn/iocoder/yudao/framework/quartz/config/ReleaseScheduledProcessor'],
                    'yudao-module-bpm-': ['cn/iocoder/yudao/module/bpm/framework/flowable/config/ReleaseFlowableWriter']}
    with zipfile.ZipFile(path) as outer:
        names = outer.namelist()
        require(names.count('org/springframework/boot/loader/launch/PropertiesLauncher.class') == 1,
                'Packaged Boot PropertiesLauncher is missing or ambiguous')
        for module, classes in requirements.items():
            matches = [n for n in names if n.startswith('BOOT-INF/lib/'+module) and n.endswith('.jar')]
            owners = {name:[] for name in classes}
            for candidate in matches:
                with zipfile.ZipFile(io.BytesIO(outer.read(candidate))) as nested:
                    for name in classes:
                        owners[name].extend([candidate]*nested.namelist().count(name+'.class'))
            for name, found in owners.items():
                require(len(found) == 1, 'Packaged backend class missing or ambiguous: '+name)
            owner = owners[classes[0]][0]
            require(all(found == [owner] for found in owners.values()), 'Packaged CLI support classes span ambiguous modules')
            require(outer.getinfo(owner).compress_type == zipfile.ZIP_STORED,
                    'Boot nested module must be stored without compression: '+module)
    return dict(status='passed', jarSha256=digest(path), requiredClassCount=sum(len(v) for v in requirements.values()))


def validate_offline_cli_report(report, binding, exit_code):
    require(exit_code == 3, 'Offline packaged CLI must return its bounded credential-free error (exit 3)')
    expected = dict(binding, schemaVersion='route-snapshot-migration/v1', mode='READINESS',
                    status='ERROR', errorCode='COMMAND_FAILED')
    require(isinstance(report, dict) and all(report.get(key) == value for key, value in expected.items()),
            'Offline packaged CLI report identity or error contract differs')
    require('updatedCount' not in report, 'Offline CLI must not report database updates')


def run_offline_probe(probe, trace=None, evidence=None):
    """Separate daemon startup from bounded CLI execution; expose no raw logs."""
    for phase, timeout in (('start', 120), ('wait', 45)):
        started = time.monotonic()
        if trace is not None:
            trace['phase'] = phase
        if evidence:
            evidence.event(phase, 'started', timeoutSeconds=timeout)
        try:
            completed = subprocess.run(['docker', phase, probe], capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as timeout_error:
            journal_error = ''
            if evidence:
                evidence.command_output(phase, timeout_error)
                try:
                    evidence.event(phase, 'timeout', timeoutSeconds=timeout)
                except OSError as error:
                    journal_error = '; evidence write failed: '+type(error).__name__
            raise ValueError('Offline packaged CLI '+phase+' timed out; package was not sealed'+journal_error) from None
        finally:
            if trace is not None:
                trace['elapsedSeconds'] = round(time.monotonic()-started, 3)
                trace[phase+'Seconds'] = trace['elapsedSeconds']
        if evidence:
            evidence.command_output(phase, completed)
            try:
                evidence.event(phase, 'finished', commandExitCode=completed.returncode,
                               commandSeconds=round(time.monotonic()-started, 3))
            except OSError as error:
                if completed.returncode:
                    raise ValueError('Offline packaged CLI Docker '+phase+
                        ' failed; package was not sealed; evidence write failed: '+type(error).__name__) from None
                raise
        require(completed.returncode == 0, 'Offline packaged CLI Docker '+phase+' failed; package was not sealed')
    # docker wait itself exits zero even when the contained Java command fails.
    value = completed.stdout.strip()
    require(value.isdigit() and len(value) <= 3, 'Offline packaged CLI exit status is invalid')
    exit_code = int(value)
    require(exit_code <= 255, 'Offline packaged CLI exit status is invalid')
    return exit_code


def verify_backend_image(executor, job, image, source_jar, evidence_root):
    """Inspect bytes from the real image and exercise its Java with no network.

    The probe has no application configuration, database credentials or business
    service startup. Only its random evidence directory is writable.
    """
    evidence_root = Path(evidence_root)
    evidence_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='backend-contract-', dir=evidence_root) as temporary:
        root = Path(temporary)
        container = executor.run(['docker', 'create', '--network', 'none', image['id']]).decode().strip()
        require(container, 'Backend artifact inspection container was not created')
        jar = root/'app.jar'
        try:
            executor.run(['docker', 'cp', container+':/yudao-server/app.jar', str(jar)], timeout=120)
        finally:
            executor.run(['docker', 'rm', container], timeout=30)
        result = verify_backend_jar(jar)
        require(result['jarSha256'] == digest(source_jar), 'Backend image JAR differs from compiled frozen source')
        # The future archive digest does not exist yet. Bind this build probe to
        # the exact image JAR instead; this is not a deployment attestation.
        binding = dict(releaseTag=job['releaseTag'], migrationId='20261023_mes_route_snapshot_legacy_summary_enforce',
                       imageId=image['id'], operationId=job['id'], packageIdentity=result['jarSha256'])
        report_file = root/'report.json'
        command = ['docker', 'create', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
                   '--security-opt', 'no-new-privileges', '--mount', 'type=bind,src='+str(root)+',dst=/release-preflight',
                   '--env', 'MES_SNAPSHOT_JDBC_URL=', '--env', 'MES_SNAPSHOT_JDBC_USER=',
                   '--env', 'MES_SNAPSHOT_JDBC_PASSWORD=', '--entrypoint', 'java', image['id'],
                   '-Dloader.main='+MES_PREFIX.replace('/', '.')+'MesRouteSnapshotMigrationCli',
                   '-cp', '/yudao-server/app.jar', 'org.springframework.boot.loader.launch.PropertiesLauncher',
                   '--mode=READINESS', '--report=/release-preflight/report.json',
                   '--release-tag='+binding['releaseTag'], '--migration-id='+binding['migrationId'],
                   '--image-id='+binding['imageId'], '--operation-id='+binding['operationId'],
                   '--package-identity='+binding['packageIdentity']]
        # Never copy raw Java/Docker output into public job errors.
        probe = executor.run(command, timeout=30).decode().strip()
        require(probe, 'Offline CLI probe container was not created')
        trace = {}
        evidence = ProbeEvidence(evidence_root/(root.name+'-diagnostics.json'), probe, binding)
        failure = None
        evidence_error = None
        cleanup_error = None
        # Publish a stable location before starting Java; no output or credentials go into job history.
        try:
            evidence.event('probe', 'created')
            if hasattr(executor, 'log'):
                executor.log(job, 'Offline CLI diagnostic evidence: '+str(evidence.path))
            exit_code = run_offline_probe(probe, trace, evidence)
            evidence.data['containerExitCode'] = exit_code
            trace['phase'] = 'report'
            evidence.event('report', 'started')
            require(report_file.is_file(), 'Offline packaged CLI did not produce its report')
            require(report_file.stat().st_size <= 65536, 'Offline packaged CLI report exceeds size limit')
            try:
                report = json.loads(report_file.read_text(encoding='utf-8'))
            except (ValueError, UnicodeError):
                raise ValueError('Offline packaged CLI report is invalid') from None
            validate_offline_cli_report(report, binding, exit_code)
            evidence.data['report'] = {key: report[key] for key in
                ('schemaVersion', 'mode', 'status', 'errorCode')}
            evidence.event('report', 'passed')
            evidence.state('stateAtCompletion', time.monotonic()+5)
        except Exception as error:
            failure = error
            try:
                evidence.failure(error, trace)
            except Exception as diagnostic_error:
                evidence_error = type(diagnostic_error).__name__
        finally:
            try:
                executor.run(['docker', 'rm', '--force', probe], timeout=30)
                evidence.data['cleanup'] = {'status':'passed'}
            except Exception as error:
                cleanup_error = type(error).__name__
                evidence.data['cleanup'] = dict(status='failed', errorType=cleanup_error)
            try:
                evidence.data['trace'] = dict(trace)
                evidence.event('cleanup', evidence.data['cleanup']['status'])
            except Exception as error:
                evidence_error = type(error).__name__
        if failure or cleanup_error or evidence_error:
            # Keep the primary cause even when diagnostics or cleanup also fails.
            reason = sanitize(str(failure)) if isinstance(failure, ValueError) else (
                'Offline CLI probe '+type(failure).__name__ if failure else 'Offline CLI cleanup/evidence failed')
            detail = '; diagnostic evidence: '+str(evidence.path)
            if evidence_error:
                detail += '; evidence collection/write failed: '+evidence_error
            if cleanup_error:
                detail += '; container cleanup failed: '+cleanup_error
            raise ValueError(reason+detail) from None
        return dict(result, imageId=image['id'], offlineCli='passed', network='none', databaseCredentials=False,
                    probeBinding=binding, expectedExitCode=3, probeTiming=trace,
                    diagnosticEvidence=str(evidence.path))
