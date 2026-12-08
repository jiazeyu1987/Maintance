"""Prepared-origin transport checks, without claiming SSH or server acceptance."""
import unittest
from unittest.mock import Mock, patch
import subprocess
import sys
import threading

from intruoyi_runtime import Runtime, RuntimeBlocked, RuntimeUncertain, package_identity


class PreparationTransportTests(unittest.TestCase):
    def test_operation_intent_waits_for_state_snapshot_lock(self):
        lock = threading.RLock()
        runtime = Runtime({'targets': {}}, operation_lock=lock)
        job = {'id': 'JOB-0123456789'}
        entered = threading.Event()
        saved = threading.Event()
        failures = []

        def persist():
            self.assertTrue(lock._is_owned())
            saved.set()

        def invoke():
            runtime.operation_context.binding = (job, persist)
            entered.set()
            try:
                runtime.call('test', 'prepare-test-build')
            except Exception as error:
                failures.append(error)

        with patch.object(runtime, 'profile', side_effect=ValueError('transport boundary')):
            with lock:
                worker = threading.Thread(target=invoke)
                worker.start()
                self.assertTrue(entered.wait(2))
                self.assertFalse(saved.wait(0.1))
                self.assertNotIn('remoteOperations', job)
            worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertTrue(saved.is_set())
        self.assertEqual(len(job['remoteOperations']), 1)
        self.assertEqual(str(failures[0]), 'transport boundary')

    def setUp(self):
        self.runtime = Runtime({'targets': {}})
        self.binding = dict(version='TestBuildPreparation/v1', buildJobId='JOB-0123456789',
                            releaseTag='2026-12-07-23-00-00', gitCommit='a'*40)
        self.origin = dict(ledgerRecords=[], images={}, schemaSha256='schema', ledgerSha256='ledger', runtimeConfigSha256='runtime',
                           readOnly=dict(read_only=False,super_read_only=False))

    def test_runtime_preparation_does_not_change_package_identity(self):
        manifest={'applicationId':'intruoyi','releaseTag':self.binding['releaseTag'],'gitCommit':'a'*40}
        self.assertEqual(package_identity(manifest), package_identity(dict(manifest,testPreparation=self.binding)))

    def test_prepared_origin_requires_exact_response_binding(self):
        self.runtime.call=Mock(return_value=dict(origin=self.origin,preparation=dict(self.binding,gitCommit='b'*40)))
        with self.assertRaises(RuntimeBlocked):self.runtime.prepared_origin('test',self.binding)

    def test_prepared_origin_refuses_other_environment(self):
        self.runtime.call=Mock()
        with self.assertRaises(RuntimeBlocked):self.runtime.prepared_origin('prod',self.binding)
        self.runtime.call.assert_not_called()

    def test_prepared_origin_requires_confirmed_prepared_state(self):
        for status in (None,'recovery-required','not-started'):
            self.runtime.call=Mock(return_value=dict(status=status,origin=self.origin,preparation=self.binding))
            with self.assertRaises(RuntimeBlocked):self.runtime.prepared_origin('test',self.binding)

    def test_prepared_audit_uses_live_verified_origin_and_preserves_manifest(self):
        self.runtime.call=Mock(return_value=dict(status='prepared',origin=self.origin,preparation=self.binding))
        manifest=dict(migrations=[],baselines={'test':self.origin},testPreparation=self.binding)
        self.assertEqual(self.runtime.audit('test',manifest)['observation'],self.origin)
        self.runtime.call.assert_called_once_with('test','verify-test-preparation',preparation=self.binding)
        self.assertEqual(manifest['testPreparation'],self.binding)

    def transport_runtime(self):
        return Runtime({'targets': {'test': dict(host='example.invalid', python='/usr/bin/python3',
                       entryUrl='http://example.invalid', frontend='front', backend='back', database='db')}})

    def test_preparation_disconnect_and_incomplete_receipt_are_unknown(self):
        runtime=self.transport_runtime()
        for action in ('prepare-test-build','abort-test-preparation'):
            for effect in (subprocess.TimeoutExpired('ssh',1),
                           subprocess.CompletedProcess('ssh',255,b'',b''),
                           subprocess.CompletedProcess('ssh',0,b'{"ok":true}',b'')):
                options={'side_effect':effect} if isinstance(effect,Exception) else {'return_value':effect}
                with self.subTest(action=action),patch('intruoyi_runtime.subprocess.run',**options):
                    with self.assertRaises(RuntimeUncertain):runtime.call('test',action)

    def test_actual_embedded_runtime_loads_preparation_dependencies(self):
        runtime=self.transport_runtime()
        run=subprocess.run
        def local_import_probe(args,**kw):
            result=run([sys.executable,'-B','-'],input=kw['input'],capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr.decode('utf-8',errors='replace'))
            self.assertNotIn(b'ImportError',result.stdout)
            return result
        with patch('intruoyi_runtime.subprocess.run',side_effect=local_import_probe):
            with self.assertRaisesRegex(RuntimeBlocked,'Unsupported IntRuoyi runtime operation'):
                runtime.call('test','unsupported-import-probe')

    def test_context_binding_applies_only_to_test(self):
        self.runtime.operation_context.binding=({'testPreparationBinding':self.binding},lambda:None)
        self.runtime.call=Mock(return_value=dict(status='prepared',origin=self.origin,preparation=self.binding))
        self.assertEqual(self.runtime.fingerprint('test'),package_identity({key:self.origin[key] for key in
            ('images','schemaSha256','ledgerSha256','runtimeConfigSha256')}))
        self.runtime.call.assert_called_once_with('test','verify-test-preparation',preparation=self.binding)
