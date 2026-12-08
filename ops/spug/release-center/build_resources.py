"""Admission budget for concurrent compilers and one shared image-build slot.

Heap limits are enforced by each runtime. Overhead/image/reserve values are
capacity estimates, not RSS limits. Docker reports engine total capacity, not
free memory; this check cannot reserve capacity against unrelated processes.
"""
import json
import os
from pathlib import Path
import re

import psutil

from executor import require, stamp


_FIELDS = {'backendMaxHeapMiB', 'frontendMaxHeapMiB', 'branchOverheadMiB',
           'hostReserveMiB', 'imageBuildMiB', 'dockerReserveMiB', 'minimumHostCpus'}
_JVM_HEAP = re.compile(r'-Xm[xs]|-XX:(?:(?:Max|Initial|Min)HeapSize|(?:Max|Initial|Min)RAM(?:Percentage|Fraction)?)\b', re.I)
_NODE_HEAP = re.compile(r'--max[-_]old[-_]space[-_]size(?:[-_]percentage)?\b', re.I)


def _maven_base(job, inherited):
    require(isinstance(job.get('buildWorktree'), str) and bool(job['buildWorktree']),
            'Frozen buildWorktree required for Maven resource checks')
    root = Path(job['buildWorktree']).resolve()
    backend = root/'IntRuoyiBackend'
    require(backend.is_dir(), 'Frozen backend directory missing for Maven resource checks')
    base = backend
    for candidate in (root, backend):
        config_dir = candidate/'.mvn'
        require(not config_dir.is_symlink(), 'Project Maven config directory must not be a symbolic link')
        if config_dir.exists():
            require(config_dir.is_dir(), 'Project Maven config directory is invalid')
            base = candidate
        config = config_dir/'jvm.config'
        require(not config.is_symlink(), 'Project JVM config must not be a symbolic link')
        if config.exists():
            require(not _JVM_HEAP.search(config.read_text(encoding='utf-8')),
                    'Conflicting project JVM heap option in '+str(config))
    for key in ('MAVEN_BASEDIR', 'MAVEN_PROJECTBASEDIR'):
        require(not inherited.get(key) or Path(inherited[key]).resolve() == base,
                'Inherited '+key+' differs from the frozen Maven project base')
    return base


def check_parallel_resources(executor, job):
    """Fail before server preparation if explicit budgets cannot be admitted."""
    budgets = executor.c.get('parallelBuildResources')
    require(isinstance(budgets, dict) and set(budgets) == _FIELDS
            and all(type(value) is int and value > 0 for value in budgets.values()),
            'Explicit positive parallelBuildResources budgets required: '+', '.join(sorted(_FIELDS)))
    budgets = dict(budgets)
    require(budgets['minimumHostCpus'] >= 2, 'parallelBuildResources minimumHostCpus must be at least 2')
    inherited = os.environ.copy()
    for key in ('MAVEN_OPTS', 'JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS',
                'MAVEN_DEBUG_OPTS', 'JVM_CONFIG_MAVEN_PROPS'):
        require(not _JVM_HEAP.search(inherited.get(key, '')), 'Conflicting inherited JVM heap option in '+key)
    require(not _NODE_HEAP.search(inherited.get('NODE_OPTIONS', '')),
            'Conflicting inherited Node heap option in NODE_OPTIONS')
    maven_base = _maven_base(job, inherited)
    host_required = (budgets['backendMaxHeapMiB'] + budgets['frontendMaxHeapMiB']
                     + 2*budgets['branchOverheadMiB'] + budgets['imageBuildMiB']
                     + budgets['hostReserveMiB']) * 1024**2
    host_available = psutil.virtual_memory().available
    host_cpus = psutil.cpu_count()
    require(type(host_available) is int and host_available >= host_required,
            'Host memory insufficient or unknown for parallel build: required='+str(host_required)+', available='+str(host_available))
    require(type(host_cpus) is int and host_cpus >= budgets['minimumHostCpus'],
            'Host CPU capacity insufficient or unknown for parallel build')
    engine = json.loads(executor.run(['docker', 'info', '--format', '{{json .}}'], timeout=30))
    require(isinstance(engine, dict), 'Docker engine resource information is invalid')
    engine_total, engine_cpus = engine.get('MemTotal'), engine.get('NCPU')
    engine_required = (budgets['imageBuildMiB'] + budgets['dockerReserveMiB']) * 1024**2
    require(type(engine_total) is int and engine_total >= engine_required,
            'Docker engine total memory capacity insufficient or unknown for single image build')
    require(type(engine_cpus) is int and engine_cpus >= 2,
            'Docker engine CPU capacity insufficient or unknown for single image build')
    evidence = dict(hostRequiredBytes=host_required, hostAvailableBytes=host_available,
                    hostCpus=host_cpus, dockerRequiredBytes=engine_required,
                    dockerTotalBytes=engine_total, dockerCpus=engine_cpus,
                    dockerMemoryMeaning='total-capacity-not-free-memory', checkedAt=stamp())
    backend_env, frontend_env = inherited.copy(), inherited.copy()
    backend_env['MAVEN_OPTS'] = (inherited.get('MAVEN_OPTS', '').strip()+' -Xmx'+str(budgets['backendMaxHeapMiB'])+'m').strip()
    # Freeze Maven's upward config discovery and exclude uncommitted personal
    # startup scripts which could mutate the admitted JVM environment.
    backend_env['MAVEN_BASEDIR'] = str(maven_base)
    backend_env['MAVEN_PROJECTBASEDIR'] = str(maven_base)
    backend_env['MAVEN_SKIP_RC'] = '1'
    frontend_env['NODE_OPTIONS'] = (inherited.get('NODE_OPTIONS', '').strip()+' --max-old-space-size='+str(budgets['frontendMaxHeapMiB'])).strip()
    with executor.lock:
        job['parallelBuildResources'] = dict(status='passed', budgets=budgets, evidence=evidence, maxImageBuilds=1)
        executor.save()
    return dict(backendEnv=backend_env, frontendEnv=frontend_env, maxImageBuilds=1,
                budgets=budgets, evidence=evidence)
