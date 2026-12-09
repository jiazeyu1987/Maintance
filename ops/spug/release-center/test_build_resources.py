import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from build_resources import check_parallel_resources


class ParallelResourceTests(unittest.TestCase):
    def setUp(self):
        self.budget = dict(backendMaxHeapMiB=1024, frontendMaxHeapMiB=2048,
                          branchOverheadMiB=256, hostReserveMiB=512,
                          imageBuildMiB=512, dockerReserveMiB=256, minimumHostCpus=2)
        self.calls = []
        self.saved = []
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root/'IntRuoyiBackend').mkdir()
        self.job = {'buildWorktree':str(self.root)}
        self.executor = SimpleNamespace(c={'parallelBuildResources': self.budget},
            lock=threading.RLock(), save=self.save, run=self.command)
        self.env = patch.dict(os.environ, {'PATH': 'preserved'}, clear=True)
        self.memory = patch('build_resources.psutil.virtual_memory', return_value=SimpleNamespace(available=4608*1024**2))
        self.cpu = patch('build_resources.psutil.cpu_count', return_value=4)
        for context in (self.env,self.memory,self.cpu):
            context.start(); self.addCleanup(context.stop)

    def save(self):
        self.assertTrue(self.executor.lock._is_owned())
        self.saved.append(json.loads(json.dumps(self.job)))

    def command(self, args, **kwargs):
        self.calls.append(args)
        return json.dumps({'MemTotal': 768*1024**2, 'NCPU': 2}).encode()

    def test_exact_budget_admits_and_bounds_both_compilers_without_saving_environment(self):
        result = check_parallel_resources(self.executor, self.job)
        self.assertEqual(result['backendEnv']['MAVEN_OPTS'], '-Xmx1024m')
        self.assertEqual(result['frontendEnv']['NODE_OPTIONS'], '--max-old-space-size=2048')
        self.assertEqual(result['backendEnv']['PATH'], 'preserved')
        self.assertEqual(result['maxImageBuilds'], 1)
        self.assertEqual(result['evidence']['hostBudgetBytes'], 4608*1024**2)
        self.assertNotIn('backendEnv', self.job['parallelBuildResources'])
        self.assertEqual(self.job['parallelBuildResources']['status'], 'passed')
        self.assertEqual(self.calls, [['docker','info','--format','{{json .}}']])

    def test_missing_or_invalid_budget_fails_before_docker(self):
        for value in (None, {}, dict(self.budget,minimumHostCpus=1), dict(self.budget,imageBuildMiB=True), dict(self.budget,unknown=1)):
            self.executor.c['parallelBuildResources'] = value
            with self.assertRaises(ValueError): check_parallel_resources(self.executor,self.job)
        self.assertEqual(self.calls, [])

    def test_host_memory_below_budget_does_not_block_or_change_heap_limits(self):
        for available in (4608*1024**2-1, 1024**3, 0):
            with self.subTest(available=available), patch('build_resources.psutil.virtual_memory',
                    return_value=SimpleNamespace(available=available)):
                result = check_parallel_resources(self.executor, self.job)
                self.assertEqual(result['evidence']['hostAvailableBytes'], available)
                self.assertEqual(result['evidence']['hostMemoryAdmission'], 'observe-only')
                self.assertNotIn('hostRequiredBytes', result['evidence'])
                self.assertEqual(result['backendEnv']['MAVEN_OPTS'], '-Xmx1024m')
                self.assertEqual(result['frontendEnv']['NODE_OPTIONS'], '--max-old-space-size=2048')
                self.assertEqual(result['maxImageBuilds'], 1)
        self.assertEqual(len(self.saved), 3)

    def test_invalid_memory_measurement_is_not_reported_as_valid(self):
        for available in (None, -1, True):
            with patch('build_resources.psutil.virtual_memory', return_value=SimpleNamespace(available=available)):
                with self.assertRaisesRegex(ValueError, 'measurement is invalid'):
                    check_parallel_resources(self.executor, self.job)
        self.assertEqual(self.calls, [])

    def test_cpu_unknown_or_insufficient_blocks(self):
        for value in (None, 1):
            with patch('build_resources.psutil.cpu_count',return_value=value):
                with self.assertRaisesRegex(ValueError,'Host CPU'): check_parallel_resources(self.executor,self.job)

    def test_docker_unknown_or_insufficient_blocks(self):
        for value in ({}, {'MemTotal':768*1024**2-1,'NCPU':2}, {'MemTotal':768*1024**2,'NCPU':1}):
            self.executor.run=lambda *a, **k:json.dumps(value).encode()
            with self.assertRaises(ValueError): check_parallel_resources(self.executor,self.job)

    def test_conflicting_inherited_heap_flags_rejected_in_all_jvm_sources(self):
        for key, value in [('MAVEN_OPTS','-Xmx9g'),('JAVA_TOOL_OPTIONS','-XX:MaxRAMPercentage=70'),
                           ('JDK_JAVA_OPTIONS','-XX:MaxHeapSize=1g'),('_JAVA_OPTIONS','-Xmx1g'),
                           ('NODE_OPTIONS','--max_old_space_size 999')]:
            with patch.dict(os.environ,{key:value}):
                with self.assertRaisesRegex(ValueError,'heap option'): check_parallel_resources(self.executor,self.job)

    def test_non_heap_options_preserved(self):
        with patch.dict(os.environ,{'MAVEN_OPTS':'-Dfile.encoding=UTF-8','NODE_OPTIONS':'--enable-source-maps'}):
            result=check_parallel_resources(self.executor,self.job)
        self.assertEqual(result['backendEnv']['MAVEN_OPTS'],'-Dfile.encoding=UTF-8 -Xmx1024m')
        self.assertEqual(result['frontendEnv']['NODE_OPTIONS'],'--enable-source-maps --max-old-space-size=2048')

    def test_persistence_failure_is_not_admission(self):
        self.executor.save=lambda: (_ for _ in ()).throw(OSError('state unavailable'))
        with self.assertRaises(OSError): check_parallel_resources(self.executor,self.job)

    def test_project_heap_options_at_either_supported_root_block_before_docker(self):
        for base in (self.root, self.root/'IntRuoyiBackend'):
            config = base/'.mvn/jvm.config'
            config.parent.mkdir(exist_ok=True)
            for value in ('-Xmx9g', '-Xms9g', '-XX:InitialHeapSize=9g', '-XX:MaxRAMPercentage=80'):
                config.write_text(value, encoding='utf-8')
                with self.assertRaisesRegex(ValueError,'project JVM heap option'):
                    check_parallel_resources(self.executor,self.job)
            config.unlink()
        self.assertEqual(self.calls, [])

    def test_maven_base_pinned_to_nearest_project_config_and_personal_rc_disabled(self):
        for base in (self.root, self.root/'IntRuoyiBackend'):
            config=base/'.mvn/jvm.config'; config.parent.mkdir()
            config.write_text('-Dfile.encoding=UTF-8',encoding='utf-8')
            result=check_parallel_resources(self.executor,self.job)
            self.assertEqual(result['backendEnv']['MAVEN_BASEDIR'],str(base))
            self.assertEqual(result['backendEnv']['MAVEN_SKIP_RC'],'1')

    def test_additional_maven_inherited_options_and_external_project_base_rejected(self):
        for key,value in [('MAVEN_DEBUG_OPTS','-Xmx9g'),('JVM_CONFIG_MAVEN_PROPS','-Xms9g'),
                          ('MAVEN_BASEDIR',str(self.root.parent)),('MAVEN_PROJECTBASEDIR',str(self.root.parent))]:
            with patch.dict(os.environ,{key:value}):
                with self.assertRaises(ValueError): check_parallel_resources(self.executor,self.job)
        self.assertEqual(self.calls, [])


if __name__=='__main__': unittest.main()
