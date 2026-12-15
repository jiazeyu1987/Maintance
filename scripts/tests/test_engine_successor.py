"""Exercise the actual frozen standard package and source binding transition."""
import copy
import importlib
import io
import json
from pathlib import Path
import sys
import subprocess
import tarfile
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'ops/backup_engine'))


class EngineSuccessorTests(unittest.TestCase):
    def setUp(self):
        self.api=importlib.import_module('source_successor')
        self.raw=(ROOT/'ops/backup_engine/baselines/backup-restore-standard-convergence-2e2bbc1.tgz').read_bytes()

    def test_real_package_changes_only_the_four_approved_modules(self):
        before=self.api.read_package(self.raw)
        raw=self.api.build(self.raw,'a'*40)
        after=self.api.read_package(raw)
        self.assertEqual(set(before['files']),set(after['files']))
        self.assertEqual([n for n in before['files'] if before['files'][n]!=after['files'][n]],
                         ['common/repository_minimal.py','formal/formal_data_evidence.py',
                          'formal/formal_source_migration_ledger.py','formal/minimal_capture_support.py'])
        self.assertEqual(len(after['files']),147)
        self.assertEqual(after['manifest']['successorCommit'],'a'*40)
        self.assertEqual(after['manifest']['changedFiles'],
                         ['common/repository_minimal.py','formal/formal_data_evidence.py',
                          'formal/formal_source_migration_ledger.py','formal/minimal_capture_support.py'])

    def test_successor_expands_only_data_row_cap_within_existing_other_budgets(self):
        package=self.api.read_package(self.api.build(self.raw,'a'*40))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name,data in package['files'].items():
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            env=dict(__import__('os').environ,PYTHONPATH=str(root/'formal'),PYTHONDONTWRITEBYTECODE='1')
            result=subprocess.run([sys.executable,'-B','-c',
                'from formal_data_evidence import validate_limits; print(validate_limits(dict(max_rows=20000000,max_nodes=100000000,max_bytes=17179869184,seconds=7200)))'],
                env=env,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr.decode())
            self.assertIn(b"'max_rows': 20000000",result.stdout)

    def test_frozen_capture_entry_accepts_50m_row_budget(self):
        driver=r'''
import pathlib,tempfile
from minimal_capture_support import validate_job
with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d);archive=root/'archive';archive.mkdir()
    reference=dict(path=str(root/'input'),bytes=1,sha256='a'*64)
    source=dict(sourceIdentity='source',sourceFingerprint='source',databaseUuid='11111111-1111-1111-1111-111111111111',
        database='app',mysqlContainerId='b'*64,minioContainerId='c'*64,minioDataPath=str(root/'minio'),
        minioMountDestination='/data',writerContainerIds=['d'*64],applicationImageIds=['sha256:'+'e'*64],
        passwordPin=reference,objectSourcePin=reference,configurationPins=[dict(role='application',reference=reference)],
        materialPins=[dict(purpose='catalogue',reference=reference)])
    config=dict(schemaVersion='minimal-source-capture-config/v1',sourceConfigRef='source',archiveRoot=str(archive),
        sourceLockPath=str(root/'source.lock'),tools=dict(docker='/usr/bin/docker',ip='/usr/sbin/ip'),source=source,parent=None,
        limits=dict(workSeconds=60,cleanupSeconds=10,clientWaitSeconds=0,maxWrittenBytes=1000000,minimumFreeBytes=1,
            stopSeconds=10,querySeconds=10,readySeconds=10,dataMaxRows=50000000,dataMaxNodes=100000000,
            dataMaxBytes=17179869184,dataSeconds=7200))
    request=dict(schemaVersion='SmallAppBackupUiRequest/v1',operationId='full-row-budget',action='FULL',
        sourceConfigRef='source',parentChainRef=None,recoveryPointRef=None,targetConfigRef=None)
    assert validate_job(config,request)==archive/'full-row-budget'
'''
        import os
        for candidate in (False,True):
            package=self.api.read_package(self.api.build(self.raw,'a'*40) if candidate else self.raw)
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for name,data in package['files'].items():
                    path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
                env=dict(os.environ,PYTHONPATH=str(root/'formal'),PYTHONDONTWRITEBYTECODE='1')
                result=subprocess.run([sys.executable,'-B','-c',driver],env=env,capture_output=True,timeout=10)
                if candidate:
                    self.assertEqual(result.returncode,0,result.stderr.decode())
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn(b'MINIMAL_LIMITS_INVALID',result.stderr)

    def test_corrupted_or_wrong_predecessor_is_rejected(self):
        with self.assertRaises(ValueError): self.api.build(self.raw+b'x','a'*40)
        with self.assertRaises(ValueError): self.api.build(self.raw,'not-a-commit')

    def test_successor_can_pin_the_verified_live_predecessor_manifest(self):
        predecessor='e643d1a32afa96759e3c1d5a6a1612cecf892729da672c0b703165f022b7e1ed'
        package=self.api.read_package(self.api.build(self.raw,'a'*40,
            predecessor_package_sha256=predecessor))
        self.assertEqual(package['manifest']['predecessorPackageSha256'],predecessor)
        self.assertEqual(package['manifest']['successorCommit'],'a'*40)

    def test_duplicate_and_traversal_members_rejected(self):
        for names in [('package.json','package.json'),('../escape.py',)]:
            out=io.BytesIO()
            with tarfile.open(fileobj=out,mode='w:gz') as t:
                for name in names:
                    member=tarfile.TarInfo(name);member.size=2;t.addfile(member,io.BytesIO(b'{}'))
            with self.assertRaises(ValueError):self.api.read_package(out.getvalue())

    def test_source_rebinding_pins_the_raised_capture_configuration(self):
        old='/engine/old';new='/engine/new'
        files=self.api.read_package(self.raw)['files']
        pin=self.api.pin
        owner={'sources':{'source':{'captureCommand':[old+'/formal/minimal_capture_worker.py'],
            'configurationPath':'/physical/config','toolPaths':['/usr/bin/docker']}},
            'captureBinderPath':old+'/control/recovery_control_capture_config.py','repositoryRoot':'/archive',
            'timeoutSeconds':43200}
        capture={'schemaVersion':'minimal-source-capture-config/v1','sourceConfigRef':'source',
            'limits':{'dataMaxRows':10000000,'dataMaxNodes':100000000,
                'dataMaxBytes':16*1024**3,'dataSeconds':7200}}
        control={'sourceConfigurations':{'source':pin('/config/owner.json',self.api.canonical(owner))},
            'sourceProgramPolicies':{'source':{'captureConfigurationPins':{'source':pin('/physical/config',self.api.canonical(capture))},'retained':True}},
            'environment':{'PYTHONPATH':old+'/control:'+old+'/common:'+old+'/formal:/external'},
            'programPins':{'repository':pin(old+'/repository_entry.py',files['repository_entry.py'])},
            'restoreConfigurations':{'another':{'path':'/retained/config','bytes':1,'sha256':'b'*64}},
            'sourceEpochPolicies':{'source':{'retained':True}}}
        original=copy.deepcopy((control,owner))
        c,o,capture_out=self.api.rebind(control,owner,source='source',old=old,new=new,
            owner_path='/config/new-owner.json',capture_path='/config/new-capture.json',
            capture=capture,files=files)
        self.assertEqual((control,owner),original)
        self.assertEqual(o['sources']['source']['configurationPath'],'/config/new-capture.json')
        self.assertEqual(capture_out['limits']['dataMaxRows'],50000000)
        self.assertEqual(c['sourceProgramPolicies']['source']['captureConfigurationPins']['source'],
            pin('/config/new-capture.json',self.api.canonical(capture_out)))
        self.assertEqual(capture_out['limits']['dataMaxNodes'],100000000)
        self.assertEqual(capture_out['limits']['dataMaxBytes'],16*1024**3)
        self.assertEqual(capture_out['limits']['dataSeconds'],7200)
        self.assertEqual(c['restoreConfigurations'],control['restoreConfigurations'])
        self.assertEqual(c['sourceEpochPolicies'],control['sourceEpochPolicies'])
        self.assertTrue(c['sourceProgramPolicies']['source']['retained'])
        self.assertEqual(c['environment']['PYTHONPATH'],new+'/control:'+new+'/common:'+new+'/formal:/external')
        self.assertEqual(c['sourceConfigurations']['source'],pin('/config/new-owner.json',self.api.canonical(o)))

    def test_rows_successor_installer_changes_only_the_explicit_row_budget(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py').read_text(encoding='utf-8')
        self.assertIn("EXPECTED_OLD_PACKAGE='e643d1a32afa96759e3c1d5a6a1612cecf892729da672c0b703165f022b7e1ed'",source)
        self.assertIn("capture.get('schemaVersion')=='minimal-source-capture-config/v1'",source)
        self.assertIn("new_owner['sources'][SOURCE]['configurationPath']=str(capture_path)",source)
        self.assertIn("new_capture['limits']['dataMaxRows']=50000000",source)
        self.assertIn("program_policy['captureConfigurationPins'][SOURCE]=pin(capture_path,canonical(new_capture))",source)
        self.assertNotIn("new_owner['dataLimits']",source)
        namespace={}
        exec(compile(source.split('encoded=sys.stdin.buffer.readline(',1)[0],'<installer>','exec'),namespace)
        namespace['configure_successor']('a'*40)
        self.assertEqual(namespace['EXPECTED_NEW_COMMIT'],'a'*40)
        self.assertEqual(namespace['NEW_ENGINE'].name,'engine-convergence-successor-aaaaaaa')
        with self.assertRaises(ValueError):namespace['configure_successor']('bad-commit')
        self.assertIn("manifest.get('changedFiles')==list(MODULES)",source)

    def test_live_program_capture_pin_repair_changes_only_the_two_capture_bindings(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/repair_program_capture_pin_remote.py').read_text(encoding='utf-8')
        namespace={}
        exec(compile(source.split("if __name__=='__main__':main()",1)[0],'<policy-repair>','exec'),namespace)
        namespace['SOURCE']='source'
        capture={'schemaVersion':'minimal-source-capture-config/v1','sourceConfigRef':'source',
            'limits':{'dataMaxRows':50000000,'dataMaxNodes':100000000}}
        old_capture=self.api.pin('/old/capture.json',self.api.canonical(capture))
        owner={'sources':{'source':{'configurationPath':'/old/capture.json'}},'kept':'same'}
        control={'sourceConfigurations':{'source':self.api.pin('/old/owner.json',self.api.canonical(owner))},
            'sourceProgramPolicies':{'source':{'captureConfigurationPins':{'source':old_capture},'kept':'same'}},
            'otherPolicy':{'kept':'same'}}
        original=copy.deepcopy((control,owner,capture))
        new_control,new_owner,new_capture=namespace['derive'](control,owner,capture,'/new/capture.json','/new/owner.json')
        expected=self.api.pin('/new/capture.json',self.api.canonical(new_capture))
        self.assertEqual(new_owner['sources']['source']['configurationPath'],'/new/capture.json')
        self.assertEqual(new_control['sourceProgramPolicies']['source']['captureConfigurationPins']['source'],expected)
        self.assertEqual(new_control['sourceConfigurations']['source'],self.api.pin('/new/owner.json',self.api.canonical(new_owner)))
        self.assertEqual(new_control['otherPolicy'],control['otherPolicy'])
        self.assertEqual((control,owner,capture),original)

    def test_capture_pin_repair_worker_guard_matches_installer_contract(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/repair_program_capture_pin_remote.py').read_text(encoding='utf-8')
        prefix=source.split('def no_workers(',1)[0]
        namespace={}
        exec(compile(prefix,'repair_program_capture_pin_remote.py','exec'),namespace)
        guard=namespace['worker_guard']
        root=namespace['ROOT'].resolve()
        with self.assertRaisesRegex(ValueError,'ACTIVE_SOURCE_WORKER'):
            guard(b'python /var/lib/docker/intruoyi-data/spug-intruoyi-57-safe-20261024-v1/worker.py',root)
        guard(b'python /var/lib/docker/intruoyi-data/spug-intruoyi-57-safe-20261024-v1/control_entry.py serve',root)
        guard(b'python /opt/unrelated/task.py',Path('/opt/unrelated').resolve())

    def test_remote_successor_content_must_be_exact_row_limit_patch_on_live_package(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py').read_text(encoding='utf-8')
        prefix=source.split('encoded=sys.stdin.buffer.readline(',1)[0]
        namespace={}
        exec(compile(prefix,'install_engine_rows_successor_remote.py','exec'),namespace)
        before=self.api.read_package(self.raw)['files']
        active=copy.deepcopy(before)
        query=b'        seconds=self.query_seconds()\n'
        deadline=(b"        data_deadline=getattr(self,'deadline',None)\n"
            b"        if data_deadline is None:\n"
            b"            seconds=self.query_seconds()\n"
            b"        else:\n"
            b"            # Table streams share the enclosing data observation budget.\n"
            b"            seconds=min(7200,data_deadline-time.monotonic())\n"
            b"            require(seconds>0,'FORMAL_DATA_DEADLINE')\n")
        self.assertEqual(active['formal/formal_data_evidence.py'].count(query),1)
        active['formal/formal_data_evidence.py']=active['formal/formal_data_evidence.py'].replace(query,deadline)
        self.assertEqual(self.api.digest(active['formal/formal_data_evidence.py']),
            '04baaef12596c43344d20d4cbdf34c420fab9cf1c496f0ea2f2184ab5b54069e')
        candidate=self.api.read_package(self.api.build(self.raw,'7ee333c9c1ef27196dfd2a7f07af246f00ca97a6',
            predecessor_package_sha256='e643d1a32afa96759e3c1d5a6a1612cecf892729da672c0b703165f022b7e1ed'))['files']
        namespace['verify_successor_contents'](active,candidate)
        tampered=copy.deepcopy(candidate)
        tampered['formal/formal_data_evidence.py']+=b'\n# unreviewed change\n'
        with self.assertRaises(ValueError):namespace['verify_successor_contents'](active,tampered)

    def test_remote_validate_only_checks_live_predecessor_and_exact_modules(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py').read_text(encoding='utf-8')
        block=source.split('if args.validate_package_only:',1)[1].split('raise SystemExit(0)',1)[0]
        self.assertIn('active_config()',block)
        self.assertIn('verify_successor_contents(old_files,new_files)',block)
        self.assertIn('activePid',block)
        self.assertIn('capturePin',block)

    def test_unknown_engine_reference_and_wrong_owner_pin_rejected(self):
        owner={'sources':{'source':{'configurationPath':'/config/capture.json'}},'unknown':'/engine/old/missing.py'}
        capture={'schemaVersion':'minimal-source-capture-config/v1','sourceConfigRef':'source',
                 'limits':{'dataMaxRows':10000000}}
        control={'sourceConfigurations':{'source':self.api.pin('/old-owner',self.api.canonical(owner))},
                 'environment':{'PYTHONPATH':'/engine/old/control'}}
        with self.assertRaises(ValueError):self.api.rebind(control,owner,source='source',old='/engine/old',new='/engine/new',owner_path='/new-owner',capture_path='/new-capture',capture=capture,files={})
        control['sourceConfigurations']['source']['sha256']='0'*64
        with self.assertRaises(ValueError):self.api.rebind(control,owner,source='source',old='/engine/old',new='/engine/new',owner_path='/new-owner',capture_path='/new-capture',capture=capture,files={})

    def test_actual_package_stream_deadline_and_entry_imports(self):
        driver=r'''
import pathlib,sys,time,tempfile
from formal_data_evidence import DataMySql
from minimal_capture_support import Budget
with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d);db=DataMySql('fixture','fixture',timeout=1)
    db._command=lambda *args:[sys.executable,'-c','import sys,time;sys.stdin.buffer.read();time.sleep(1.4);print("row")']
    db.deadline=time.monotonic()+float(sys.argv[1])
    with Budget(root,dict(workSeconds=8,maxWrittenBytes=65536,minimumFreeBytes=1)).activate():
        db.data_query_to_file('SELECT 1',database='app',expected_uuid='11111111-1111-1111-1111-111111111111',path=root/'out',max_bytes=65536)
    assert (root/'out').read_bytes()==b'row\n'
'''
        import os
        for candidate in (False,True):
            package=self.api.read_package(self.api.build(self.raw,'a'*40) if candidate else self.raw)
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for name,data in package['files'].items():
                    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
                (root/'package.json').write_bytes(self.api.canonical(package['manifest']))
                env=dict(os.environ,PYTHONPATH=':'.join(str(root/p) for p in ('control','common','formal'))+os.pathsep+os.environ.get('PYTHONPATH',''),PYTHONDONTWRITEBYTECODE='1')
                result=subprocess.run([sys.executable,'-B','-c',driver,'4'],env=env,capture_output=True,timeout=12)
                if candidate:
                    self.assertEqual(result.returncode,0,result.stderr.decode())
                    expired=subprocess.run([sys.executable,'-B','-c',driver,'.25'],env=env,capture_output=True,timeout=12)
                    self.assertNotEqual(expired.returncode,0)
                    self.assertIn(b'FORMAL_CAPTURE_PIPE_DEADLINE',expired.stderr)
                    for role in ('control','repository'):
                        checked=subprocess.run([sys.executable,'-B',str(root/(role+'_entry.py')),'--check-imports'],env=env,capture_output=True,timeout=20)
                        self.assertEqual(checked.returncode,0,checked.stderr.decode())
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn(b'FORMAL_CAPTURE_PIPE_DEADLINE',result.stderr)

if __name__=='__main__':unittest.main()
