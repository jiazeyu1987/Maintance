"""Exercise the actual frozen standard package and source binding transition."""
import copy
import importlib
import io
import json
import os
from pathlib import Path
import sys
import subprocess
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'ops/backup_engine'))


class EngineSuccessorTests(unittest.TestCase):
    def setUp(self):
        self.api=importlib.import_module('source_successor')
        self.raw=(ROOT/'ops/backup_engine/baselines/backup-restore-standard-convergence-2e2bbc1.tgz').read_bytes()

    def test_real_package_includes_the_minimal_nas_readback_modules(self):
        before=self.api.read_package(self.raw)
        raw=self.api.build(self.raw,'a'*40)
        after=self.api.read_package(raw)
        self.assertEqual(set(before['files']),set(after['files']))
        self.assertEqual([n for n in before['files'] if before['files'][n]!=after['files'][n]],
                         ['common/repository_minimal.py','common/repository_native_readback.py',
                          'formal/formal_data_evidence.py','formal/formal_source_migration_ledger.py',
                          'formal/minimal_capture_support.py'])
        self.assertEqual(len(after['files']),147)
        self.assertEqual(after['manifest']['successorCommit'],'a'*40)
        self.assertEqual(after['manifest']['changedFiles'],
                         ['common/repository_minimal.py','common/repository_native_readback.py',
                          'formal/formal_data_evidence.py','formal/formal_source_migration_ledger.py',
                          'formal/minimal_capture_support.py'])

    def test_successor_full_uses_minimal_readback_but_default_remains_full(self):
        package=self.api.read_package(self.api.build(self.raw,'a'*40))['files']
        callsite=package['common/repository_minimal.py'].decode()
        reader=package['common/repository_native_readback.py'].decode()
        self.assertIn('reader.verify(str(target), tree, material, payload_content=False)',callsite)
        self.assertIn('def verify(self, archive, expected, material=None, *, payload_content=True):',reader)
        self.assertIn('before = self.tree(str(archive)) if payload_content else None',reader)
        self.assertIn('if payload_content or keep:',reader)
        self.assertIn('if payload_content:\n            require(self.tree(str(archive)) == before',reader)

    def test_packaged_minimal_readback_reads_binding_records_but_skips_payload_bytes(self):
        import hashlib
        import importlib.util
        import os
        import types
        package=self.api.read_package(self.api.build(self.raw,'a'*40))['files']
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);common=root/'common';common.mkdir()
            for name,data in package.items():
                target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
            old_path=list(sys.path);old_modules={name:sys.modules.get(name) for name in ('repository_records','repository_host_view')}
            try:
                sys.path.insert(0,str(common))
                for name in old_modules:sys.modules.pop(name,None)
                spec=importlib.util.spec_from_file_location('candidate_readback',common/'repository_native_readback.py')
                module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
                archive=Path('/archive')
                input_raw=json.dumps({'schemaVersion':'inputs/v1','archiveFilePins':{},
                    'objectContentIndexPin':None,'semanticSupplement':{},
                    'database':{'expectedDataPin':{'path':'/snapshot/database.json'}},
                    'capturePointPin':{'path':'/snapshot/capture/point.json'}},sort_keys=True,separators=(',',':')).encode()
                source_input_raw=b'{"provisionedInputCopies":[]}'
                expected={}
                pins={}
                for name,raw in {
                    'capture-recovery-inputs.json':input_raw,
                    'semantic-capture/source-inputs.json':source_input_raw,
                    'semantic-capture/object-content-index.json':b'index',
                    'semantic-capture/provided-config.json':b'provided',
                    'payload/database.sql.gz':b'database payload',
                }.items():
                    pin={'path':(archive/name).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
                    pins[name]=pin
                    expected[name]='file|%d|%s'%(len(raw),pin['sha256'])
                expected['semantic-capture']='directory'
                inputs_path=root/'captured-inputs.json';inputs_path.write_bytes(input_raw)
                source_inputs_path=root/'captured-source-inputs.json';source_inputs_path.write_bytes(source_input_raw)
                archive_pins={name:pin for name,pin in pins.items()}
                captured=json.loads(input_raw)
                captured['archiveFilePins']=archive_pins
                captured['objectContentIndexPin']=archive_pins['semantic-capture/object-content-index.json']
                captured['semanticSupplement']={key:archive_pins['semantic-capture/object-content-index.json'] for key in
                    ('referenceInventoryPin','derivedInventoryPin','objectInventoryPin','objectExportReceiptPin')}
                input_raw=json.dumps(captured,sort_keys=True,separators=(',',':')).encode()
                inputs_path.write_bytes(input_raw)
                input_pin={'path':str(inputs_path),'bytes':len(input_raw),'sha256':hashlib.sha256(input_raw).hexdigest()}
                source_copy={'path':str(source_inputs_path),'bytes':len(source_input_raw),'sha256':hashlib.sha256(source_input_raw).hexdigest()}
                manifest_pin={'path':'/archive/.repository/manifest.json','bytes':8,'sha256':'a'*64}
                tree_pin={'path':'/archive/.repository/payload-tree.json','bytes':8,'sha256':'b'*64}
                material={'manifestPin':manifest_pin,'payloadTreePin':tree_pin,
                    'payloadRefs':[pin for name,pin in pins.items()]}
                reads=[];trees=[]
                instance=module.SmbReadback.__new__(module.SmbReadback)
                instance.deadline=types.SimpleNamespace(check=lambda:None);instance.verify_environment=False
                instance.records=root;instance.configuration={'libraryPins':[]}
                module.read_pin=lambda reference,*args: input_raw if reference==input_pin else source_input_raw
                def fake_read(self,path,expected_pin=None,retain=False):
                    path=Path(path).as_posix();reads.append(path)
                    pin=expected_pin
                    if path=='/archive/capture-recovery-inputs.json':return pin,input_pin
                    if path=='/archive/semantic-capture/source-inputs.json':return pin,source_copy
                    return pin,None
                def fake_tree(self,path):
                    trees.append(path);return {name:('directory' if marker=='directory' else pins[name]['bytes']) for name,marker in expected.items()}
                instance.read=types.MethodType(fake_read,instance)
                instance.tree=types.MethodType(fake_tree,instance)
                instance.client=types.SimpleNamespace()
                instance.session=types.SimpleNamespace(encrypt_data=True,connection=types.SimpleNamespace(
                    transport=types.SimpleNamespace(connected=True),encrypt_data=True))
                instance.connection_id='independent-session'
                connection,originals=instance.verify(str(archive),expected,material,payload_content=False)
                self.assertEqual(connection,'independent-session')
                self.assertTrue(originals['path'].endswith('readback-originals.json'))
                self.assertEqual(trees,[])
                self.assertNotIn('/archive/payload/database.sql.gz',reads)
                self.assertIn('/archive/semantic-capture/provided-config.json',reads)
                self.assertIn('/archive/semantic-capture/object-content-index.json',reads)
                self.assertIn(manifest_pin['path'],reads)
                self.assertIn(tree_pin['path'],reads)
                original_record=json.loads(Path(originals['path']).read_text(encoding='utf-8'))
                self.assertIn('payload/database.sql.gz',original_record['archivedFilePins'])
                reads.clear();trees.clear()
                instance.records=root/'default-records';instance.records.mkdir()
                instance.verify(str(archive),expected,material)
                self.assertEqual(trees,['/archive','/archive'])
                self.assertIn('/archive/payload/database.sql.gz',reads)
            finally:
                sys.path[:]=old_path
                for name,value in old_modules.items():
                    if value is None:sys.modules.pop(name,None)
                    else:sys.modules[name]=value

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

    def test_successor_builder_uses_installer_expected_predecessor(self):
        wrapper_path=ROOT/"doc/tasks/20261213-prod-backup-restore/execute_engine_rows_successor_remote.cjs"
        installer_path=ROOT/"doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py"
        wrapper=wrapper_path.read_text(encoding="utf-8")
        installer=installer_path.read_text(encoding="utf-8")
        self.assertIn("function predecessorFromInstaller(installerSource)",wrapper)
        self.assertIn("predecessor:predecessorFromInstaller(source)",wrapper)
        driver="""const api=require(process.argv[1]);const fs=require('node:fs');const raw=fs.readFileSync(process.argv[2]);const src=raw.toString('utf8');const expected=src.match(/^EXPECTED_OLD_PACKAGE='([0-9a-f]{64})'$/m);if(!expected)process.exit(2);const actual=api.predecessorFromInstaller(raw);if(actual!==expected[1])process.exit(3);const invalid=src+String.fromCharCode(10)+'EXPECTED_OLD_PACKAGE='+String.fromCharCode(39)+String.fromCharCode(97).repeat(64)+String.fromCharCode(39);try{api.predecessorFromInstaller(invalid);process.exit(4)}catch(e){if(e.message!=='PREDECESSOR_EXPECTATION_INVALID')process.exit(5)}console.log(actual)"""
        result=subprocess.run(["node","-e",driver,str(wrapper_path),str(installer_path)],capture_output=True,timeout=10)
        expected=next(line.split("=",1)[1].strip("'") for line in installer.splitlines() if line.startswith("EXPECTED_OLD_PACKAGE="))
        self.assertEqual(result.returncode,0,result.stderr.decode("utf-8",errors="replace"))
        self.assertEqual(result.stdout.decode().strip(),expected)

    def test_readback_successor_installer_pins_the_current_verified_predecessor(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py').read_text(encoding='utf-8')
        self.assertIn("OLD_ENGINE=ROOT/'engine-convergence-successor-944d245'",source)
        self.assertIn("EXPECTED_OLD_PACKAGE='e2dda8cf315b58cd93b3b9a505c2ea8c993d1c2c2780de46e163b36cad4369e3'",source)
        self.assertIn("'common/repository_native_readback.py'",source)
        self.assertIn("capture.get('schemaVersion')=='minimal-source-capture-config/v1'",source)
        self.assertIn("'dataMaxRows')==50000000",source)
        self.assertIn("policy==capture_pin",source)
        self.assertIn("DELTA_MODULES=tuple(sorted(('common/repository_minimal.py','common/repository_native_readback.py')))",source)
        namespace={}
        fcntl_stub=types.ModuleType('fcntl');fcntl_stub.LOCK_EX=1;fcntl_stub.LOCK_NB=2;fcntl_stub.flock=lambda *args:None
        with patch.dict(sys.modules,{'fcntl':fcntl_stub}):
            exec(compile(source.split('encoded=sys.stdin.buffer.readline(',1)[0],'<installer>','exec'),namespace)
        namespace['configure_successor']('a'*40)
        self.assertEqual(namespace['EXPECTED_NEW_COMMIT'],'a'*40)
        self.assertEqual(namespace['NEW_ENGINE'].name,'engine-convergence-successor-aaaaaaa')
        with self.assertRaises(ValueError):namespace['configure_successor']('bad-commit')
        self.assertIn("manifest.get('changedFiles')==list(MODULES)",source)

    def test_live_program_capture_pin_repair_changes_only_the_two_capture_bindings(self):
        source=(ROOT/'doc/tasks/20261213-prod-backup-restore/repair_program_capture_pin_remote.py').read_text(encoding='utf-8')
        namespace={}
        fcntl_stub=types.ModuleType('fcntl');fcntl_stub.LOCK_EX=1;fcntl_stub.LOCK_NB=2;fcntl_stub.flock=lambda *args:None
        with patch.dict(sys.modules,{'fcntl':fcntl_stub}):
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
        fcntl_stub=types.ModuleType('fcntl');fcntl_stub.LOCK_EX=1;fcntl_stub.LOCK_NB=2;fcntl_stub.flock=lambda *args:None
        with patch.dict(sys.modules,{'fcntl':fcntl_stub}):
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
        fcntl_stub=types.ModuleType('fcntl');fcntl_stub.LOCK_EX=1;fcntl_stub.LOCK_NB=2;fcntl_stub.flock=lambda *args:None
        with patch.dict(sys.modules,{'fcntl':fcntl_stub}):
            exec(compile(prefix,'install_engine_rows_successor_remote.py','exec'),namespace)
        candidate=self.api.read_package(self.api.build(self.raw,'7ee333c9c1ef27196dfd2a7f07af246f00ca97a6',
            predecessor_package_sha256='e2dda8cf315b58cd93b3b9a505c2ea8c993d1c2c2780de46e163b36cad4369e3'))['files']
        active=copy.deepcopy(candidate)
        for name in namespace['DELTA_MODULES']:
            for transform in namespace['MODULE_TRANSFORMS'][name]:
                self.assertEqual(len(transform),2,(name,transform))
                before,after=transform
                self.assertEqual(active[name].count(after),1,name)
                active[name]=active[name].replace(after,before,1)
        namespace['verify_successor_contents'](active,candidate)
        tampered=copy.deepcopy(candidate)
        tampered['common/repository_native_readback.py']+=b'\n# unreviewed change\n'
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
        if os.name != 'posix':
            self.skipTest('The package stream deadline guard requires Linux POSIX process groups.')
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
        for candidate in (False,True):
            package=self.api.read_package(self.api.build(self.raw,'a'*40) if candidate else self.raw)
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for name,data in package['files'].items():
                    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
                (root/'package.json').write_bytes(self.api.canonical(package['manifest']))
                env=dict(os.environ,PYTHONPATH=os.pathsep.join(str(root/p) for p in ('control','common','formal'))+os.pathsep+os.environ.get('PYTHONPATH',''),PYTHONDONTWRITEBYTECODE='1')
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
