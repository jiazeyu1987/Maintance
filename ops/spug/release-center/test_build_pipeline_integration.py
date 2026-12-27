"""Local unit contracts for build orchestration; no deployment acceptance claim."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import intruoyi_build as builder
from test_direct_release import POLICY


class BuildPipelineIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.job = {'id': 'pipeline-contract', 'payload': {'commit': 'a'*40}}
        self.steps = []; self.commands = []; self.environments = {}
        self.preparation = Mock()
        self.executor = SimpleNamespace(
            c=dict(repo='unit-repo', gxpConfigurationSourceUrl='http://source.invalid',
                   targets={'prod': {'entryUrl': 'http://prod.invalid'}},
                   buildWorktreeRoot=str(self.root/'build'), nasPath=str(self.root/'nas'),
                   localRuntimeImages={'backend': 'base-app', 'frontend': 'base-web'}, releaseWorkflow=dict(POLICY)),
            root=self.root, run=self.run_command, save=lambda: None, lock=threading.RLock(),
            step=lambda job, name: self.steps.append(name),
            state={'jobs': [self.job], 'packages': [], 'environments': {e: {'baselineStatus': 'registered', 'ledgerRecords': []}
                                                    for e in ('test', 'prod', 'backup')}})
        overrides = dict(validate_source_contract={'commit': 'a'*40},
                         verify_login={'gxpAuditMode': 'DEVELOPMENT_DISABLED'}, check_local_space=[],
                         connect_nas=None, migration_inputs=([], [], {}), target_input_plan={},
                         check_parallel_resources={'backendEnv': {'MAVEN_OPTS': '-Xmx2048m'},
                                                   'frontendEnv': {'NODE_OPTIONS': '--max-old-space-size=4096'},
                                                   'maxImageBuilds': 1})
        self.patches = {name: self.stack.enter_context(patch.object(builder, name, return_value=value))
                        for name, value in overrides.items()}
        self.stack.enter_context(patch.object(builder.shutil, 'which', return_value='unit-tool'))
        self.install = self.stack.enter_context(patch.object(builder, 'install_frontend'))
        self.build_command = self.stack.enter_context(patch.object(builder, 'run_build_command',
            side_effect=lambda executor, args, **kw: self.run_command(args, **kw)))
        self.artifact = self.stack.enter_context(patch.object(builder, 'verify_backend_image',
            side_effect=ValueError('stop after images')))
        self.upload = self.stack.enter_context(patch.object(builder, 'publish_nas'))
        self.cleanup = self.stack.enter_context(patch.object(builder, 'cleanup_sealed_build'))

    def run_command(self, args, **kw):
        self.commands.append(args)
        if 'rev-parse' in args:
            return b'a'*40
        if args[0] == 'git' and 'log' in args:
            self.preparation.start.assert_not_called()
            return b'aaaaaaa Fixed release changes\n'
        if 'worktree' in args and 'add' in args:
            worktree = Path(self.job['buildWorktree'])
            for relative, data in {
                'scripts/preflight/check-menu-migrations.py': b'fixture',
                'IntRuoyiBackend/yudao-server/target/yudao-server-exec.jar': b'unit-jar',
                'IntRuoyiBackend/script/deploy/int-ruoyi-test/nginx.conf': b'unit-nginx',
                'IntRuoyiFronted/dist-intruoyi-test/index.html': b'unit-html'}.items():
                path = worktree/relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        if args[0] == 'unit-tool' and '-DskipTests' in args:
            self.environments['backend'] = kw['env']
            self.assertEqual(kw['cwd'], Path(self.job['buildWorktree'])/'IntRuoyiBackend')
        if args[0] == 'node':
            self.environments['frontend'] = kw['env']
        if args[:3] == ['docker', 'image', 'inspect']:
            return ('sha256:'+'b'*64).encode()
        if args[:2] == ['docker', 'create']:
            return b'unit-container'
        if args[:2] == ['docker', 'cp']:
            Path(args[-1]).write_bytes((self.root/'packages'/self.job['releaseTag']/'build-context/backend/release-info.json').read_bytes())
        return b''

    def test_frozen_identity_resources_and_successful_join_precede_validation(self):
        with self.assertRaisesRegex(ValueError, 'stop after images'):
            builder.build(self.executor, self.job, self.preparation)
        self.preparation.start.assert_called_once()
        self.assertEqual(self.job['releaseTagReservation'],
                         dict(jobId=self.job['id'], releaseTag=self.job['releaseTag']))
        self.patches['check_parallel_resources'].assert_called_once_with(self.executor, self.job)
        self.assertEqual(self.environments['backend']['MAVEN_OPTS'], '-Xmx2048m')
        self.assertEqual(self.environments['frontend']['NODE_OPTIONS'], '--max-old-space-size=4096')
        self.assertEqual(self.install.call_args.kwargs['env']['NODE_OPTIONS'], '--max-old-space-size=4096')
        context = self.root/'packages'/self.job['releaseTag']/'build-context'
        backend = json.loads((context/'backend/release-info.json').read_text('utf-8'))
        frontend = json.loads((context/'frontend/frontend/release-info.json').read_text('utf-8'))
        self.assertEqual(backend, frontend)
        self.assertEqual(backend['sourceCommit'], 'a'*40)
        self.assertEqual(len([c for c in self.commands if c[0] == 'git' and 'log' in c]), 1)
        self.assertTrue(all(p['status'] == 'passed' for p in self.job['buildPipelines'].values()))
        self.assertIn('verify-image-release-identity', self.steps)
        self.artifact.assert_called_once()
        self.assert_no_package()

    def test_resource_rejection_never_starts_preparation_or_build_commands(self):
        self.patches['check_parallel_resources'].side_effect = ValueError('resource budget rejected')
        with self.assertRaisesRegex(ValueError, 'resource budget rejected'):
            builder.build(self.executor, self.job, self.preparation)
        self.preparation.start.assert_not_called()
        self.build_command.assert_not_called()
        self.assertNotIn('buildPipelines', self.job)
        self.assert_no_package()

    def test_failed_compilation_never_enters_unified_verification_or_sealing(self):
        self.build_command.side_effect = ValueError('compiler rejected source')
        with self.assertRaises((ValueError, ExceptionGroup)):
            builder.build(self.executor, self.job, self.preparation)
        self.assertNotIn('verify-image-release-identity', self.steps)
        self.artifact.assert_not_called()
        self.assert_no_package()

    def assert_no_package(self):
        self.assertNotIn('sealedPackage', self.job)
        self.assertFalse(any(c[:2] == ['docker', 'save'] for c in self.commands))
        self.upload.assert_not_called()
        self.cleanup.assert_not_called()


if __name__ == '__main__':
    unittest.main()
