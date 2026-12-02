"""Failure evidence must outlive the probe and explain each unavailable artifact."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_artifact_guard as guard
from test_build_recurrence_guards import jar_fixture


class ProbeDiagnosticsTests(unittest.TestCase):
    def test_docker_failure_survives_a_failed_phase_journal_write(self):
        import offline_probe_diagnostics as diagnostics
        with tempfile.TemporaryDirectory() as directory:
            proof=diagnostics.ProbeEvidence(Path(directory)/'proof.json','probe',{})
            original=proof.event
            def event(phase,status,**kw):
                if status=='finished': raise OSError('disk full')
                original(phase,status,**kw)
            with patch.object(proof,'event',side_effect=event), \
                 patch.object(guard.subprocess,'run',return_value=subprocess.CompletedProcess([],1,b'',b'failed')):
                with self.assertRaisesRegex(ValueError,'Docker start failed.*evidence write failed'):
                    guard.run_offline_probe('probe',{},proof)

    def test_timeout_is_preserved_when_journal_write_fails_at_timeout(self):
        import offline_probe_diagnostics as diagnostics
        with tempfile.TemporaryDirectory() as directory:
            proof=diagnostics.ProbeEvidence(Path(directory)/'proof.json','probe',{})
            original=proof.event
            def event(phase,status,**kw):
                if status=='timeout': raise OSError('disk full')
                original(phase,status,**kw)
            with patch.object(proof,'event',side_effect=event), \
                 patch.object(guard.subprocess,'run',side_effect=subprocess.TimeoutExpired('private',120)):
                with self.assertRaisesRegex(ValueError,'start timed out'):
                    guard.run_offline_probe('probe',{},proof)

    def test_capture_is_bounded_and_redacts_credentials_and_keys(self):
        import offline_probe_diagnostics as diagnostics
        output = diagnostics.capture([sys.executable, '-c',
            "print('password=hidden');print('Authorization: Bearer hidden');"
            "print('jdbc:mysql://user:pass@server/db');print('safe-stack')"], 3)
        self.assertEqual(output['status'], 'passed')
        self.assertIn('safe-stack', output['stdout'])
        self.assertNotIn('hidden', json.dumps(output))
        self.assertNotIn('user:pass', json.dumps(output))
        self.assertNotIn('private-key-data', diagnostics.sanitize(
            '-----BEGIN PRIVATE KEY-----\nprivate-key-data\n-----END PRIVATE KEY-----'))
        huge = diagnostics.capture([sys.executable, '-c', "print('x'*300000)"], 3)
        self.assertEqual(huge['status'], 'output_limit')
        self.assertLessEqual(len(huge['stdout']), diagnostics.OUTPUT_LIMIT)
        began = time.monotonic()
        timed = diagnostics.capture([sys.executable, '-c', 'import time;time.sleep(5)'], .1)
        self.assertEqual(timed['status'], 'timeout')
        self.assertLess(time.monotonic()-began, 3)

    def test_only_bound_running_java_gets_thread_signal_and_no_env_is_saved(self):
        import offline_probe_diagnostics as diagnostics
        for running, image, path in [(True,'image','java'),(False,'image','java'),
                                     (True,'other','java'),(True,'image','sh')]:
            calls=[]
            def capture(args, timeout):
                calls.append(args)
                body = json.dumps({'State':{'Running':running,'ExitCode':0,'Error':'password=hidden'},
                                   'Image':image,'Path':path}) if args[1]=='inspect' else 'safe-stack'
                return {'status':'passed','stdout':body,'stderr':'','returnCode':0}
            with self.subTest(running=running,image=image,path=path), tempfile.TemporaryDirectory() as directory:
                proof=diagnostics.ProbeEvidence(Path(directory)/'proof.json','probe',{'imageId':'image'})
                with patch.object(diagnostics,'capture',side_effect=capture), patch.object(diagnostics.time,'sleep'):
                    proof.failure(ValueError('wait timed out'),{'phase':'wait'})
                saved=json.loads(proof.path.read_text(encoding='utf-8'))
                self.assertEqual(any(c[1]=='kill' for c in calls), running and image=='image' and path=='java')
                self.assertNotIn('hidden', json.dumps(saved))
                self.assertNotIn('.Config', str(calls))
                self.assertEqual(saved['failure']['type'],'ValueError')

    def run_verifier(self, directory, *, wait_error=None, report=None, cleanup_error=False):
        root=Path(directory); jar_fixture(root/'compiled.jar'); commands=[]
        def run(command, **kwargs):
            commands.append(command)
            if command[1]=='create':
                if '--read-only' in command:
                    mount=command[command.index('--mount')+1]
                    folder=Path(mount.split('src=',1)[1].split(',dst=',1)[0])
                    if report is not None: (folder/'report.json').write_text(json.dumps(report),encoding='utf-8')
                return b'a'*64
            if command[1]=='cp': Path(command[-1]).write_bytes((root/'compiled.jar').read_bytes())
            if command[1:3]==['rm','--force'] and cleanup_error: raise RuntimeError('password=cleanup-secret')
            return b''
        executor=SimpleNamespace(run=run)
        side=[subprocess.CompletedProcess([],0,b'probe',b''), wait_error or subprocess.CompletedProcess([],0,b'3',b'')]
        import offline_probe_diagnostics as diagnostics
        with patch.object(guard.subprocess,'run',side_effect=side), \
             patch.object(diagnostics,'capture',return_value={'status':'failed','returnCode':1,'stdout':'','stderr':'unavailable'}):
            with self.assertRaises(ValueError) as error:
                guard.verify_backend_image(executor,{'id':'job','releaseTag':'tag'}, {'id':'image'},root/'compiled.jar',root/'proof')
        files=list((root/'proof').glob('*-diagnostics.json'))
        self.assertEqual(len(files),1)
        proof=json.loads(files[0].read_text(encoding='utf-8'))
        self.assertFalse(any(p.is_dir() for p in (root/'proof').iterdir()))
        self.assertIn(['docker','rm','--force','a'*64],commands)
        self.assertIn(files[0].name,str(error.exception))
        return proof,str(error.exception)

    def test_timeout_and_diagnostic_failure_survive_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            proof,message=self.run_verifier(directory,wait_error=subprocess.TimeoutExpired('secret',45))
            self.assertIn('wait timed out',message)
            self.assertEqual(proof['trace']['phase'],'wait')
            self.assertEqual(proof['cleanup']['status'],'passed')
            self.assertEqual(proof['collection']['stateBefore']['status'],'failed')
            self.assertTrue(any(e['phase']=='wait' and e['status']=='timeout' for e in proof['events']))

    def test_docker_client_error_output_is_retained_but_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            proof,message=self.run_verifier(directory,wait_error=subprocess.CompletedProcess(
                [],1,b'',b'Cannot connect to the Docker daemon\npassword=hidden'))
            self.assertIn('Cannot connect',proof['commands']['wait']['stderr'])
            self.assertNotIn('hidden',json.dumps(proof))
            self.assertNotIn('Cannot connect',message)

    def test_missing_or_invalid_report_is_collected_before_cleanup(self):
        for report in [None, {'status':'ERROR','password':'hidden'}]:
            with self.subTest(report=report), tempfile.TemporaryDirectory() as directory:
                proof,message=self.run_verifier(directory,report=report)
                self.assertEqual(proof['trace']['phase'],'report')
                self.assertNotIn('hidden',json.dumps(proof))
                self.assertIn('report',message)

    def test_cleanup_failure_cannot_replace_original_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            proof,message=self.run_verifier(directory,wait_error=subprocess.TimeoutExpired('secret',45),cleanup_error=True)
            self.assertIn('wait timed out',message)
            self.assertEqual(proof['cleanup']['status'],'failed')
            self.assertNotIn('cleanup-secret',message)

    def test_evidence_write_failure_is_explicit_and_still_cleans_probe(self):
        import offline_probe_diagnostics as diagnostics
        with tempfile.TemporaryDirectory() as directory, patch.object(diagnostics.ProbeEvidence,'persist',side_effect=OSError('secret')):
            # Failure happens before running Java, but the already-created probe must be removed.
            root=Path(directory); jar_fixture(root/'compiled.jar'); commands=[]
            def run(c,**kw):
                commands.append(c)
                if c[1]=='create': return b'a'*64
                if c[1]=='cp': Path(c[-1]).write_bytes((root/'compiled.jar').read_bytes())
                return b''
            with self.assertRaisesRegex(ValueError,'evidence') as error:
                guard.verify_backend_image(SimpleNamespace(run=run),{'id':'job','releaseTag':'tag'},
                                           {'id':'image'},root/'compiled.jar',root/'proof')
            self.assertNotIn('secret',str(error.exception))
            self.assertIn(['docker','rm','--force','a'*64],commands)


if __name__=='__main__': unittest.main()
