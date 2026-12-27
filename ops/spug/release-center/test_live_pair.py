import unittest
from live_pair import validate, compatible, check_observation, check_slot, switch_binding
from intruoyi_runtime import RuntimeBlocked

OLD='2026-12-23-22-03-26'
NEW='2026-12-24-12-00-00'
JOB='JOB-123456abcd'


class PairTests(unittest.TestCase):
    def test_exclusively_bound_to_test_and_different_versions(self):
        data=dict(applicationId='intruoyi',target='test',requestId='a'*32,releaseTag=NEW,
                  previousTag=OLD,confirmation='TEST '+NEW,blueGreen=True)
        validate(data,False)
        for bad in [dict(previousTag=NEW),dict(target='prod'),dict(retryOf=JOB),dict(blueGreen=1),
                    dict(confirmation='TEST'),dict(releaseTag='bad')]:
            with self.assertRaises(RuntimeBlocked):
                validate(dict(data,**bad),False)
        switch=dict(data,sourceTag=NEW,confirmation='TEST '+OLD,deploymentId=JOB,revision=JOB)
        self.assertEqual(validate(switch,True),OLD)
        for bad in [dict(sourceTag=OLD),dict(sourceTag='unknown'),dict(target='backup'),dict(revision='../')]:
            with self.assertRaises(RuntimeBlocked):
                validate(dict(switch,**bad),True)

    def test_no_pending_database_changes(self):
        compatible(dict(status='passed',items=[dict(action='SKIP_SCOPE_EXCLUDED')]))
        for plan in [dict(status='failed',items=[]),dict(status='passed',items=[dict(action='APPLY')]),{}]:
            with self.assertRaises(RuntimeBlocked):
                compatible(plan)

    def test_stale_and_replayed_switch(self):
        deploy=dict(action='publish-test',id=JOB,releaseTag=NEW,status='succeeded',
                    effectsStarted=True,payload=dict(previousTag=OLD),pairProof='a'*64)
        state=dict(jobs=[deploy],environments={'test':dict(releaseTag=NEW)})
        data=dict(applicationId='intruoyi',target='test',requestId='a'*32,releaseTag=NEW,
                  previousTag=OLD,confirmation='TEST '+OLD,blueGreen=True,sourceTag=NEW,
                  deploymentId=JOB,revision=JOB)
        self.assertEqual(switch_binding(state,data)[0],OLD)
        state['jobs'].insert(0,dict(action='blue-green-switch',id='JOB-123456abc1',payload=data,activatedTag=OLD))
        state['environments']['test']['releaseTag']=OLD
        with self.assertRaises(RuntimeBlocked):
            switch_binding(state,data)
        update=dict(data,sourceTag=OLD,confirmation='TEST '+NEW,revision='JOB-123456abc1')
        self.assertEqual(switch_binding(state,update)[0],NEW)
        deploy['status']='failed'
        with self.assertRaises(RuntimeBlocked):
            switch_binding(state,update)

    def test_original_files_bound_before_deployment(self):
        from live_pair import capture_original
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as directory:
            path=Path(directory)/'nginx.conf'
            path.write_bytes(b'original')
            info={k:dict(Id=k,Image='img'+k,Mounts=[]) for k in ('backend','frontend')}
            baseline=dict(images={k:v['Image'] for k,v in info.items()},
                          components={k:dict(containerId=k) for k in info})
            with self.assertRaises(RuntimeBlocked):
                capture_original(info,baseline)
            info['frontend']['Mounts'].append(dict(Type='bind',Source=str(path),
                                                    Destination='/etc/nginx/conf.d/default.conf'))
            before=capture_original(info,baseline)
            path.write_bytes(b'changed')
            self.assertNotEqual(capture_original(info,baseline),before)
            info['backend']['Id']='other'
            with self.assertRaises(RuntimeBlocked):
                capture_original(info,baseline)

    def test_assembled_transport_imports(self):
        import subprocess
        import sys
        from unittest.mock import patch
        from intruoyi_runtime import Runtime
        profile=dict(host='172.30.30.58',environment='test',entryUrl='http://172.30.30.58:8081',
                     url='http://172.30.30.58:8081',backend='backend',frontend='frontend',database='db',
                     writers=['backend'],writerInventoryConfirmed=True,stagingRoot='/staging',python='python3')
        runtime=Runtime(dict(targets={'test':profile}))
        for action in ('blue-green-check','blue-green-switch','deploy'):
            job=dict(action='publish-test' if action=='deploy' else 'blue-green-switch',
                     id=JOB,payload=dict(blueGreen=True))
            runtime.operation_context.binding=job,lambda: None
            with patch('intruoyi_runtime.subprocess.run',side_effect=OSError('offline')) as transport:
                with self.assertRaisesRegex(OSError,'offline'):
                    runtime.call('test',action)
            code=transport.call_args.kwargs['input']
            check=("import sys,json; scope={'__name__':'transport_check'};exec(sys.stdin.buffer.read(),scope);"
                   "import live_pair; p=json.loads(scope['PAYLOAD']);assert p['workflowJobId']=='"+JOB+"';"
                   "assert p['action']!='deploy' or p['blueGreen'] is True")
            subprocess.run([sys.executable,'-B','-I','-X','utf8','-c',check],input=code,check=True)

    def test_runtime_drift(self):
        slot=dict(releaseTag=NEW,images={'backend':'img','frontend':'front'},
                  ids={'backend':'b','frontend':'f'},schemaSha256='s',ledgerSha256='l',databaseIdentity='d')
        current=dict(slot,maintenance=False,readOnly=dict(read_only=False,super_read_only=False),
                     components={k:dict(containerId=v) for k,v in slot['ids'].items()})
        check_observation(current,slot)
        for delta in [dict(schemaSha256='x'),dict(ledgerSha256='x'),dict(databaseIdentity='x'),
                      dict(images={}), dict(maintenance=True),dict(releaseTag=OLD),dict(backendPatchTag='other')]:
            with self.assertRaises(RuntimeBlocked):
                check_observation(dict(current,**delta),slot)

    def test_wrong_standby_identity_or_active_writer(self):
        info=dict(Name='/backend-before-'+NEW,Id='b',Image='img',State={'Running':False})
        check_slot(info,'backend-before-'+NEW,'b','img',False)
        for bad in [dict(Name='/other'),dict(Id='c'),dict(Image='img2'),dict(State={'Running':True})]:
            with self.assertRaises(RuntimeBlocked):
                check_slot(dict(info,**bad),'backend-before-'+NEW,'b','img',False)
