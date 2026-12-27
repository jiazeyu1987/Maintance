import json
from pathlib import Path
import tempfile
import unittest

from backend_patch import BackendPatchMixin
from executor import digest
from smart_test import SmartTestMixin
from smart_nas import copy_verified


class Compatibility(unittest.TestCase):
    def test_nas_stage_inherits_share_permissions_and_renames_in_place(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, share = root/'source', root/'share'
            source.mkdir()
            share.mkdir()
            manifest = dict(releaseTag='2026-12-22-10-00-00')
            (source/'release.tar').write_bytes(b'package')
            (source/'manifest.json').write_text(json.dumps(manifest), 'utf-8')
            # Observe the real filesystem calls, including the mode requested on Windows.
            with patch('os.mkdir', wraps=os.mkdir) as mkdir:
                dest = Path(copy_verified(source, manifest, share))
            staged = [call.args for call in mkdir.call_args_list if Path(call.args[0]).parent == share]
            self.assertEqual(len(staged), 1)
            self.assertEqual(staged[0][1], 0o777)
            self.assertTrue(Path(staged[0][0]).name.startswith('upload-'+manifest['releaseTag']+'-'))
            self.assertEqual(list(share.iterdir()), [dest])
            self.assertEqual(digest(source/'release.tar'), digest(dest/'release.tar'))

    def test_registered_probe_is_scoped_to_smart_requests(self):
        import backend_patch_agent as backend
        import frontend_patch_agent as frontend
        import intruoyi_runtime_agent as runtime
        from intruoyi_runtime import RuntimeBlocked
        profile = dict(environment='test',acceptanceNetwork='registered')
        nets = {'registered':dict(IPAddress='172.20.0.4'),'erp':dict(IPAddress='172.23.0.2')}
        info = dict(NetworkSettings=dict(Networks=nets))
        for module in (backend,frontend):
            with self.assertRaises((ValueError,RuntimeBlocked)):
                module.probe_address(profile,info,{'require':runtime.require})
            scope = dict(require=runtime.require,smart_address=runtime.registered_backend_address)
            self.assertEqual(module.probe_address(profile,info,scope),'172.20.0.4')
            with self.assertRaises(RuntimeBlocked):
                module.probe_address(dict(profile,acceptanceNetwork='absent'),info,scope)
        self.assertEqual(set(nets),{'registered','erp'})

    def test_registered_origin_requires_true_program_and_no_write_fence(self):
        from smart_test import validate_registered
        live=dict(releaseTag='tag',backendPatchTag=None,frontendPatchTag=None,
                  schemaSha256='a',backendJarSha256='jar',databaseIdentity='db',
                  components={k:{'imageId':k} for k in ('frontend','backend')})
        entry=dict(live, images=dict(frontend='frontend',backend='backend'), baselineStatus='registered',
                   maintenance=False,readOnly=dict(read_only=False,super_read_only=False))
        validate_registered(entry,live)
        for change in (dict(backendJarSha256='changed'),dict(databaseIdentity='other'),
                       dict(maintenance=True),dict(backendPatchTag='other'),
                       dict(readOnly=dict(read_only=True,super_read_only=True))):
            with self.assertRaises(ValueError):
                validate_registered(dict(entry,**change),live)

    def test_partial_upload_and_retry_keep_immutable_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root/'package'
            package.mkdir()
            manifest = dict(releaseTag='2026-12-22-10-00-00')
            (package/'release.tar').write_bytes(b'candidate')
            (package/'manifest.json').write_text(json.dumps(manifest),'utf-8')
            dst = root/'nas'/manifest['releaseTag']
            dst.mkdir(parents=True)
            (dst/'release.tar.partial').write_bytes(b'other')
            with self.assertRaises(ValueError):
                copy_verified(package,manifest,dst.parent)
            self.assertEqual((dst/'release.tar.partial').read_bytes(),b'other')
            dst.rename(dst.with_name('unrelated'))
            self.assertEqual(copy_verified(package,manifest,dst.parent),str(dst))
            self.assertEqual(copy_verified(package,manifest,dst.parent),str(dst))
            self.assertEqual(digest(dst/'release.tar'),digest(package/'release.tar'))
            (dst/'manifest.json').write_bytes(b'conflict')
            with self.assertRaises(ValueError):
                copy_verified(package,manifest,dst.parent)

    def test_smart_packages_never_enter_legacy_backend_actions(self):
        # Legacy deploy, accept and restore use the original package resolver.
        class Combined(SmartTestMixin, BackendPatchMixin):
            state = dict(smartPatches=[dict(releaseTag='tag')])
        with self.assertRaises(ValueError):
            Combined().backend_package('tag')

    def test_smart_tags_guard_only_the_actual_program(self):
        class Combined(SmartTestMixin, BackendPatchMixin):
            state = dict(smartPatches=[dict(releaseTag='a',mode='joint'),
                                      dict(releaseTag='b',mode='frontend')],
                         environments={'test':dict(backendPatchTag='a',frontendPatchTag='b')})
        runner = Combined()
        self.assertEqual({'a','b'},runner.smart_active_tags())
        runner.state['environments']['test'] = dict(backendPatchTag='legacy')
        self.assertFalse(runner.smart_active_tags())

    def test_remote_transport_only_embeds_agent_for_smart_tasks(self):
        import subprocess
        import sys
        from unittest.mock import patch
        from intruoyi_runtime import Runtime
        profile = dict(host='test.invalid',environment='test',entryUrl='http://test.invalid',
                       stagingRoot='/staging',backend='backend',frontend='frontend',database='db',python='python3')
        runtime = Runtime(dict(targets={'test': profile}))
        job = dict(id='JOB-1234567890')
        runtime.operation_context.binding = job, lambda: None
        for action in ('smart-test-observe', 'backend-patch-observe', 'observe'):
            # Stop at the transport boundary. Compile and import the actual
            # assembled program in a separate interpreter without dispatching it.
            with patch('intruoyi_runtime.subprocess.run', side_effect=OSError('offline')) as transport:
                with self.assertRaisesRegex(OSError, 'offline'):
                    runtime.call('test', action)
            program = transport.call_args.kwargs['input']
            check = ("import sys; scope={'__name__':'transport_check'};"
                     "exec(sys.stdin.buffer.read(),scope);"
                     "assert callable(scope['dispatch']);"
                     "assert ('smart_agent' in sys.modules) == " + str(action.startswith('smart-test-')))
            subprocess.run([sys.executable,'-B','-I','-X','utf8','-c',check],input=program,check=True)
        self.assertEqual(len(job['remoteOperations']),3)

    def test_legacy_without_smart_context(self):
        class Original:
            def submit(self, action, payload, actor):
                return (action,payload,actor)
        class Combined(SmartTestMixin, Original):
            state = dict(jobs=[],environments={})
        for action in ['build-release','publish-test','backend-patch-build','frontend-patch-build','mark-tested']:
            self.assertEqual((action,{},'operator'),Combined().submit(action,{},'operator'))
