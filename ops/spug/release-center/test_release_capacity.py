"""Real archive facts and observable capacity rejection, without server mutation."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
import subprocess
import sys
from unittest.mock import patch, Mock

from intruoyi_runtime import RuntimeBlocked, package_identity
import release_capacity as capacity


def add(archive, name, content):
    member = tarfile.TarInfo(name); member.size = len(content)
    archive.addfile(member, io.BytesIO(content))


class CapacityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        layer = io.BytesIO()
        with tarfile.open(fileobj=layer, mode='w') as archive:
            add(archive, 'app/file', b'x' * 8193)
        config = json.dumps({'rootfs': {'type': 'layers'}}).encode()
        with tarfile.open(self.root/'images.tar', 'w') as archive:
            add(archive, 'manifest.json', json.dumps([{'Config':'config.json','Layers':['layer.tar']}]).encode())
            add(archive, 'config.json', config)
            add(archive, 'layer.tar', layer.getvalue())
        self.manifest = {'releaseTag':'2026-12-07-01-02-03', 'files':[
            {'name':'images.tar','sha256':hashlib.sha256((self.root/'images.tar').read_bytes()).hexdigest()}]}
        self.manifest.update(databaseContract={},releaseSettings={'gxpAuditMode':'DEVELOPMENT_DISABLED'},
                             images={role:{'id':'image'} for role in ('backend','frontend')})
        (self.root/'manifest.json').write_text(json.dumps(self.manifest), encoding='utf-8')
        with tarfile.open(self.root/'release.tar','w') as archive:
            archive.add(self.root/'manifest.json',arcname='manifest.json')
            archive.add(self.root/'images.tar',arcname='images.tar')
        self.identity = dict(sha256=hashlib.sha256((self.root/'release.tar').read_bytes()).hexdigest(),
                             manifestSha256=hashlib.sha256((self.root/'manifest.json').read_bytes()).hexdigest())
        self.profile = dict(minimumStagingFreeBytes=100, minimumDockerFreeBytes=200,
                            minimumDockerRuntimeFreeBytes=50, recoveryCheckpointBudgetBytes=300)

    def facts(self):
        return capacity.package_capacity(self.root,self.manifest,self.identity)

    def test_real_candidate_facts_account_for_nested_layer_expansion(self):
        facts=self.facts()
        self.assertEqual(facts['packageIdentity'],package_identity(self.manifest))
        self.assertEqual(facts['archiveBytes'],(self.root/'release.tar').stat().st_size)
        self.assertGreaterEqual(facts['imageImportBytes'],(self.root/'images.tar').stat().st_size+8193)
        self.assertGreaterEqual(facts['expandedBytes'],(self.root/'images.tar').stat().st_size)

    def test_shared_device_merges_candidate_allocations(self):
        facts=self.facts()
        evidence=capacity.storage_plan(self.profile,facts,'before-upload','checkpoint',
            {'device':1,'freeBytes':10**9},{'device':1,'freeBytes':10**9})
        self.assertEqual(len(evidence['filesystems']),1)
        required=facts['archiveBytes']+facts['expandedBytes']+facts['imageImportBytes']+300+200
        self.assertEqual(evidence['filesystems'][0]['requiredBytes'],required)
        with self.assertRaisesRegex(RuntimeBlocked,'Insufficient candidate'):
            capacity.storage_plan(self.profile,facts,'before-upload','checkpoint',
                {'device':1,'freeBytes':required-1},{'device':1,'freeBytes':required-1})

    def test_separate_devices_and_verified_stage_reserve_only_remaining_work(self):
        evidence=capacity.storage_plan(self.profile,self.facts(),'before-stop','checkpoint',
            {'device':1,'freeBytes':400},{'device':2,'freeBytes':50})
        self.assertEqual([r['requiredBytes'] for r in evidence['filesystems']],[400,50])

    def test_missing_recovery_budget_is_not_inferred(self):
        self.profile.pop('recoveryCheckpointBudgetBytes')
        with self.assertRaisesRegex(RuntimeBlocked,'recoveryCheckpointBudgetBytes'):
            capacity.storage_plan(self.profile,self.facts(),'before-upload','checkpoint',
                {'device':1,'freeBytes':10**9},{'device':2,'freeBytes':10**9})

    def test_invalid_candidate_identity_and_bool_bytes_fail(self):
        facts=self.facts(); facts['packageIdentity']='0'*64
        with self.assertRaisesRegex(RuntimeBlocked,'identity'):
            capacity.validate_capacity(facts,self.manifest,self.identity)
        facts=self.facts(); facts['archiveBytes']=True
        with self.assertRaisesRegex(RuntimeBlocked,'archiveBytes'):
            capacity.validate_capacity(facts,self.manifest,self.identity)

    def test_uploaded_archive_is_not_reserved_twice(self):
        facts=self.facts()
        evidence=capacity.storage_plan(self.profile,facts,'before-expand','checkpoint',
            {'device':1,'freeBytes':10**9},{'device':2,'freeBytes':10**9})
        self.assertEqual(evidence['filesystems'][0]['requiredBytes'],facts['expandedBytes']+300+100)

    def test_checkpoint_actual_usage_cannot_exceed_reservation(self):
        (self.root/'recovery.sql.gz').write_bytes(b'x'*301)
        with self.assertRaisesRegex(RuntimeBlocked,'exceeded'):
            capacity.verify_checkpoint_budget(self.profile,self.root)

    def test_missing_candidate_on_mutating_stage_is_rejected_before_mkdir(self):
        import intruoyi_runtime_agent as agent
        stage = self.root/'2026-12-07-01-02-03'
        with patch.object(agent,'check_fence'),patch.object(agent,'check_storage'):
            with self.assertRaisesRegex(RuntimeBlocked,'capacity evidence required'):
                agent.dispatch(dict(action='stage-directory',profile={'stagingRoot':str(self.root)},directory=str(stage)))
        self.assertFalse(stage.exists())

    def test_runtime_capacity_policy_preserves_external_authorization(self):
        from intruoyi_runtime import Runtime
        runtime=Runtime(dict(targets={},releaseWorkflow=dict(version='direct-three-server-v1',
            productionRecovery='external',externalRecoveryConfirmed=True,note='operator owned recovery')))
        self.assertEqual(runtime.capacity_policy('test')['recoveryMode'],'checkpoint')
        self.assertEqual(runtime.capacity_policy('prod')['recoveryMode'],'external')

    def test_staged_candidate_rechecks_remaining_space_before_stop(self):
        import intruoyi_runtime_agent as agent
        profile=dict(self.profile,environment='test')
        receipt={'archive':dict(archiveSha256=self.identity['sha256'],manifestSha256=self.identity['manifestSha256'])}
        storage={'staging':{'device':1,'freeBytes':399},'docker':{'device':2,'freeBytes':50}}
        with patch.object(agent,'check_storage',return_value=storage):
            with self.assertRaisesRegex(RuntimeBlocked,'before-stop'):
                agent.staged_capacity(profile,self.root,self.manifest,receipt)

    def test_deploy_capacity_failure_precedes_writer_stop_and_recovery(self):
        import intruoyi_runtime_agent as agent
        manifest=self.manifest
        receipt=dict(manifestSha256=package_identity(manifest),files=[],archive=dict(
            archiveSha256=self.identity['sha256'],manifestSha256=self.identity['manifestSha256']))
        (self.root/'stage-verified.json').write_text(json.dumps(receipt),encoding='utf-8')
        storage={'staging':{'device':1,'freeBytes':399},'docker':{'device':2,'freeBytes':50}}
        gates={name:Mock() for name in ('preflight','verify_files','validate_expected_schema','validate_direct_target_origin','check_fence','stop_writers')}
        with patch.multiple(agent,**gates),patch.object(agent,'directory',return_value=self.root), \
             patch('ops.release.release_database_contract.validate_package'), \
             patch.object(agent,'upgrade_origin',return_value={}),patch.object(agent,'migration_plan',return_value=[]), \
             patch.object(agent.remote,'run',return_value=b'image'), \
             patch.object(agent,'check_storage',return_value=storage), \
             patch('intruoyi_recovery_agent.capture') as capture:
            with self.assertRaisesRegex(RuntimeBlocked,'before-stop'):
                agent.deploy(dict(self.profile,environment='test'),manifest)
            gates['stop_writers'].assert_not_called()
            capture.assert_not_called()
        self.assertFalse((self.root/'application-before-stop.private.json').exists())

    def test_compressed_image_layer_is_budgeted_by_expanded_content(self):
        import gzip
        layer=io.BytesIO()
        with tarfile.open(fileobj=layer,mode='w') as archive:
            add(archive,'large-file',b'x'*1024*1024)
        images=io.BytesIO()
        with tarfile.open(fileobj=images,mode='w') as archive:
            add(archive,'manifest.json',json.dumps([{'Layers':['layer.tar.gz']}]).encode())
            add(archive,'layer.tar.gz',gzip.compress(layer.getvalue()))
        images.seek(0)
        self.assertGreater(capacity.image_layer_allocation(images),1024*1024)

    def test_external_recovery_cannot_be_selected_for_test(self):
        import intruoyi_runtime_agent as agent
        payload=dict(manifest=self.manifest,archive=self.identity,capacity=self.facts(),capacityPolicy=dict(
            version='direct-three-server-v1',targetEnvironment='test',recoveryMode='external',
            externalRecoveryConfirmed=True,note='must not bypass test checkpoint'))
        with self.assertRaisesRegex(RuntimeBlocked,'production external recovery'):
            agent.check_candidate_capacity(dict(self.profile,environment='test'),payload,'before-upload')

    def test_preextraction_facts_use_original_archive_without_loose_image_file(self):
        original=self.facts()
        (self.root/'images.tar').unlink()
        self.assertEqual(self.facts(),original)

    def test_configured_budget_reaches_isolated_remote_payload_and_module(self):
        from intruoyi_runtime import Runtime
        profile=dict(self.profile,host='example.invalid',python='/usr/bin/python3',entryUrl='http://example.invalid',
                     frontend='front',backend='back',database='db',environment='test',stagingRoot='/release')
        profile['recoveryCheckpointBudgetBytes']=32*1024**3
        runtime=Runtime({'targets':{'test':profile}})
        with patch('intruoyi_runtime.subprocess.run',return_value=subprocess.CompletedProcess('ssh',0,b'{"ok":true,"result":{}}',b'')) as transport:
            runtime.call('test','prerequisite-resources',candidate=dict(manifest=self.manifest,
                archive=self.identity,capacity=self.facts(),capacityPolicy=None))
        source=transport.call_args.kwargs['input']
        script=("import sys,json; __name__='capacity_contract_probe'; exec(sys.stdin.buffer.read()); "
                "p=json.loads(PAYLOAD); from release_capacity import validate_capacity; "
                "validate_capacity(p['candidate']['capacity'],p['candidate']['manifest'],p['candidate']['archive']); "
                "print(p['profile']['recoveryCheckpointBudgetBytes'])")
        result=subprocess.run([sys.executable,'-I','-B','-c',script],input=source,capture_output=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr.decode('utf-8',errors='replace'))
        self.assertEqual(result.stdout.decode().strip(),str(32*1024**3))


if __name__=='__main__':unittest.main()
