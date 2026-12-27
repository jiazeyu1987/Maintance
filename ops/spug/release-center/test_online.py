import unittest
from intruoyi_runtime import RuntimeBlocked
import online


OLD='2026-12-23-22-03-26'
NEW='2026-12-24-14-37-17'
JOB='JOB-65b71d0853'

class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.state=dict(jobs=[dict(action='publish-test',effectsStarted=True,status='succeeded',id=JOB,
                       releaseTag=NEW,pairProof='a'*64,payload=dict(previousTag=OLD))],
                       environments=dict(test=dict(releaseTag=NEW)))
        self.data=dict(applicationId='intruoyi',target='test',sourceTag=NEW,releaseTag=OLD,
                       revision=JOB,confirmation='TEST '+OLD,requestId='a'*32,online=True)

    def test_prior_deployment_only(self):
        online.admit(self.state,online.PREPARE,self.data)
        for bad in [dict(target='prod'),dict(sourceTag=OLD),dict(revision='JOB-0000000000'),
                    dict(releaseTag=NEW),dict(confirmation='TEST'),dict(extra=True)]:
            with self.assertRaises(RuntimeBlocked):
                online.admit(self.state,online.PREPARE,dict(self.data,**bad))
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.SWITCH,self.data)

    def test_bound_receipt(self):
        prep=dict(action=online.PREPARE,id='JOB-0000000000',status='succeeded',payload=self.data,
                  onlineState=dict(source=NEW,target=OLD,ready=True,revision='JOB-0000000000'))
        self.state['jobs'].insert(0,prep)
        data=dict(self.data,revision=prep['id'])
        online.admit(self.state,online.SWITCH,data)
        for key in ('maintenanceUnknown','frontendPatchTag','recoveryPending'):
            self.state['environments']['test'][key]=True
            with self.assertRaises(RuntimeBlocked):
                online.admit(self.state,online.SWITCH,data)
            del self.state['environments']['test'][key]
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.SWITCH,self.data)

    def test_no_write_or_replay(self):
        for action in ['APPLY','UNKNOWN']:
            with self.assertRaises(RuntimeBlocked):
                online.validate_plan(dict(status='passed',items=[dict(action=action)]))
        with self.assertRaises(RuntimeBlocked):
            online.validate_plan(dict(status='passed',items=[]))

    def test_only_discard_owned_standby(self):
        data=self.data
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.CANCEL,data)
        self.state['environments']['test']['onlineState']=dict(source=NEW,target=OLD,ready=True,revision=JOB)
        online.admit(self.state,online.CANCEL,data)
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.CANCEL,dict(data,revision='JOB-0000000000'))

    def test_no_cleanup_of_prewarmed_version_or_existing_backups(self):
        import post_release_cleanup as cleanup
        env=self.state['environments']['test']
        env['onlineState']=dict(source=NEW,target=OLD,active=True,ready=True)
        self.assertIn(OLD,cleanup.protected_tags(self.state,test_files=True))
        self.assertFalse(cleanup.eligible(None,dict(action='publish-test',status='succeeded',payload=self.data)))

    def test_gateway(self):
        site=online.gateway(39101,'172.29.235.26',NEW)
        for port in [8081,28081,48081]:
            self.assertIn('listen 172.30.30.58:'+str(port)+';',site)
        self.assertIn('127.0.0.1:39101',site)
        self.assertIn('172.29.235.26:48081',site)
        self.assertIn('proxy_next_upstream off',site)
        for ip in ('127.0.0.1','172.29.235.26;','172.29.235.25'):
            with self.assertRaises(RuntimeBlocked):
                online.gateway(39101,ip,NEW)

    def test_drain_before_retiring_writer(self):
        calls=[]
        def halt():
            calls.append('drain')
            raise RuntimeBlocked('drain')
        with self.assertRaises(RuntimeBlocked):
            online.handoff(lambda:calls.append('route'),halt,lambda:calls.append('stop'),
                           lambda:calls.append('activate'),lambda:calls.append('undo'))
        self.assertEqual(calls,['route','drain','undo'])
        calls=[]
        online.handoff(*(lambda x=x:calls.append(x) for x in ['route','drain','stop','activate','undo']))
        self.assertEqual(calls,['route','drain','stop','activate'])

    def test_publish_requires_original_precheck_and_prewarm(self):
        tag='2026-12-24-16-42-43'
        data=dict(self.data,releaseTag=tag,confirmation='TEST '+tag)
        pkg=dict(stage='built',releaseTag=tag,packageSha256='1'*64,manifestSha256='2'*64)
        self.state['packages']=[pkg]
        self.state['jobs'].insert(0,dict(id='JOB-1111111111',action='build-release',releaseTag=tag,status='succeeded'))
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.PREPARE,data)
        result=dict(operation='publish-test',status='passed',releaseTag=tag,
                    packageSha256='1'*64,manifestSha256='2'*64)
        self.state['jobs'].insert(0,dict(id='JOB-2222222222',action='check-prerequisites',releaseTag=tag,status='succeeded',result=result))
        p=online.admit(self.state,online.PREPARE,data)
        self.assertTrue(p['publish'])
        self.state['environments']['test']['onlineState']=dict(p,ready=True)
        online.admit(self.state,'publish-test',data)
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,online.SWITCH,data)
        result['packageSha256']='3'*64
        with self.assertRaises(RuntimeBlocked):
            online.admit(self.state,'publish-test',data)

    def test_transport(self):
        import subprocess,sys
        from unittest.mock import patch
        from intruoyi_runtime import Runtime
        profile=dict(host=online.HOST,environment='test',entryUrl='http://172.30.30.58:8081',
                     url='http://172.30.30.58:8081',backend='backend',frontend='frontend',database='db',
                     writers=['backend'],writerInventoryConfirmed=True,stagingRoot='/staging',python='python3')
        runtime=Runtime(dict(targets={'test':profile}))
        for action in ('online-check','online-switch','online-prepare'):
            job=dict(action='publish-test' if action!='online-prepare' else action,id=JOB,payload=self.data)
            runtime.operation_context.binding=job,lambda:None
            with patch('intruoyi_runtime.subprocess.run',side_effect=OSError('offline')) as transport:
                with self.assertRaisesRegex(OSError,'offline'):
                    runtime.call('test',action)
            code=transport.call_args.kwargs['input']
            check=("import sys,json; scope={'__name__':'transport_check'};exec(sys.stdin.buffer.read(),scope);"
                   "import online; p=json.loads(scope['PAYLOAD']);assert p['workflowJobId']=='"+JOB+"'")
            subprocess.run([sys.executable,'-B','-I','-X','utf8','-c',check],input=code,check=True)
