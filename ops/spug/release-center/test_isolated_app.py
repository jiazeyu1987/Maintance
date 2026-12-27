import copy
import time
import unittest
from test_online_data import sample
import isolated_app as app


class AppDrill(unittest.TestCase):
    def setUp(self):
        proof=sample('data-JOB-a1a0b51cd8.json')
        cap=sample('acquisition-JOB-8b475e47a4.json')
        self.tag=cap['releaseTag']
        self.source=proof['result']
        self.manifest=proof['manifest']
        self.jobs=[dict(proof['restore'],target='test',releaseTag=self.tag,result=self.source),
                   dict(proof['preview'],target='test',releaseTag=self.tag,result=dict(manifest=self.manifest)),
                   dict(cap,target='test')]
        self.payload=dict(applicationId='intruoyi',target='test',backupKind='FULL',releaseTag=self.tag,
            captureJobId=cap['id'],restoreJobId=self.source['job'],requestId='1'*32)
        self.id='JOB-aabbccddee'

    def test_source_scope(self):
        app.validate(app.PREVIEW,self.payload,self.tag,self.jobs)
        for key,value in [('job',self.id),('isolated',False),('recoveryPointIssued',True),
                          ('scope','PROD'),('state','FAILED'),('candidateId','1'*64)]:
            jobs=copy.deepcopy(self.jobs)
            jobs[0]['result'][key]=value
            with self.assertRaises(ValueError):
                app.validate(app.PREVIEW,self.payload,self.tag,jobs)
        for change in [dict(target='backup'),dict(restoreJobId=self.id),dict(path='/opt')]:
            with self.assertRaises(ValueError):
                app.validate(app.PREVIEW,dict(self.payload,**change),self.tag,self.jobs)

    def test_confirm(self):
        m=dict(self.manifest,scope=app.SCOPE,previewJobId=self.id,restoreJobId=self.source['job'],
               expiresAt=int(time.time())+900)
        jobs=[dict(action=app.PREVIEW,status='succeeded',result=dict(manifest=m),id=self.id,
                   target='test',releaseTag=self.tag)]+self.jobs
        req=dict(self.payload,confirmation='COPY '+self.id,previewJobId=self.id,candidateId=m['candidateId'])
        app.validate(app.COPY,req,self.tag,jobs)
        for change in [dict(confirmation=''),dict(candidateId='a'*64),dict(previewJobId=self.source['previewJobId'])]:
            with self.assertRaises(ValueError):
                app.validate(app.COPY,dict(req,**change),self.tag,jobs)
        with self.assertRaises(ValueError):
            app.validate(app.PREVIEW,self.payload,self.tag,[dict(jobs[0],action=app.COPY)]+jobs)
        m['expiresAt']=0
        with self.assertRaises(ValueError):
            app.validate(app.COPY,req,self.tag,jobs)


    def test_start_admission(self):
        manifest=dict(self.manifest,scope=app.SCOPE,previewJobId=self.id,restoreJobId=self.source['job'],
                      reportDigest=app.sha(app.encode(self.source)))
        copy_id='JOB-aaaabbbbcc'
        result=dict(self.source,job=copy_id,scope=app.SCOPE,previewJobId=self.id)
        jobs=[dict(action=app.COPY,status='succeeded',result=result,id=copy_id,target='test',releaseTag=self.tag),
              dict(action=app.PREVIEW,status='succeeded',result=dict(manifest=manifest),id=self.id,
                   target='test',releaseTag=self.tag)]+self.jobs
        req=dict(self.payload,previewJobId=self.id,copyJobId=copy_id,confirmation='START '+copy_id)
        app.validate(app.START,req,self.tag,jobs)
        for change in [dict(copyJobId=self.id),dict(confirmation=''),dict(backend='/opt'),dict(target='prod')]:
            with self.assertRaises(ValueError):
                app.validate(app.START,dict(req,**change),self.tag,jobs)
        for key,value in [('rowCountsSha256','a'*64),('rows',1),('isolated',False),('scope','PROD')]:
            with self.assertRaises(ValueError):
                app.validate(app.START,req,self.tag,[dict(jobs[0],result=dict(result,**{key:value}))]+jobs[1:])
        with self.assertRaises(ValueError):
            app.validate(app.START,req,self.tag,[dict(jobs[0],action=app.START)]+jobs)

    def test_private_network(self):
        import isolated_app_agent as remote
        cid='a'*64
        for role in remote.ROLES:
            mode='none' if role=='minio' else 'container:'+cid
            host=dict(NetworkMode=mode,Privileged=False,PortBindings={},PublishAllPorts=False)
            remote.isolation(host,role,cid)
            for change in [dict(NetworkMode='bridge'),dict(Privileged=True),dict(PublishAllPorts=True),
                           dict(PortBindings={'80/tcp':[]})]:
                with self.assertRaises(ValueError):
                    remote.isolation(dict(host,**change),role,cid)
        self.assertIn('listen unix:',remote.NGINX)
        self.assertNotIn('172.30.',remote.NGINX)

    def test_images(self):
        import isolated_app_agent as remote
        images={k:'sha256:'+h*64 for k,h in [('backend','a'),('frontend','b')]}
        items=[dict(RepoTags=['intruoyi-'+k+':'+self.tag],Config='blobs/sha256/'+v[7:]) for k,v in images.items()]
        remote.check_images(items,images,self.tag)
        for bad in [items[:1],items+items[:1],[dict(items[0],RepoTags=['other:latest']),items[1]]]:
            with self.assertRaises(ValueError):
                remote.check_images(bad,images,self.tag)


    def test_controlled_activation(self):
        import isolated_app_agent as remote
        data=dict(protocol='intruoyi-quiescent-start-v2',releaseTag=self.tag,instanceId='0'*8+'-1111-2222-3333-'+'4'*12,
                  activationState='closed',startupReady=True,maintenance=True,gxpAuditMode='DEVELOPMENT_DISABLED')
        self.assertEqual(remote.activation_request(data,self.tag),
                         dict(instanceId=data['instanceId'],releaseTag=self.tag))
        for change in (dict(releaseTag='other'),dict(protocol='old'),dict(instanceId='../x'),
                       dict(activationState='enabled'),dict(maintenance=False),dict(startupReady=False)):
            with self.assertRaises(ValueError):
                remote.activation_request(dict(data,**change),self.tag)
        props=remote.properties('db','redis')
        self.assertIn(b'spring.quartz.scheduler-name=isolatedApp',props)
        self.assertIn(b'spring.quartz.auto-startup=false',props)
        self.assertNotIn(b'172.30.30.',props)


    def test_mysql_table_identity(self):
        import online_data_agent as agent
        self.assertEqual(app.source_case('ruoyi-vue-pro\tserver-id\t8.0.39\t1'),1)
        for value in ('','other\tserver-id\t8.0.39\t1','ruoyi-vue-pro\tserver-id\t8.0.39\t2'):
            with self.assertRaises(ValueError):
                app.source_case(value)
        self.assertEqual(agent.case_option(1),'--lower-case-table-names=1')
        for value in (True,'1',None,-1,2):
            with self.assertRaises(ValueError):
                agent.case_option(value)

    def test_failed_owner(self):
        payload=dict(self.payload,copyJobId='JOB-0011223344',previewJobId=self.id)
        row=dict(action=app.START,releaseTag=self.tag,target='test',status='failed',effectsStarted=True,
                 error='APP_BACKEND_EXIT',id='JOB-1122334455',payload=dict(payload,confirmation='START JOB-0011223344'),
                 remoteOperations=[dict(env='backup',action='epoch-app-'+x) for x in ('stage','start')])
        payload.update(originalJobId=row['id'],confirmation='REBUILD '+row['id'])
        self.assertTrue(app.can_rebuild(row,payload))
        for change in [dict(target='prod'),dict(status='running'),dict(error='APP_OTHER'),dict(resolution={'decision':'x'}),
                       dict(remoteOperations=[]),dict(id=self.id)]:
            self.assertFalse(app.can_rebuild(dict(row,**change),payload))
        self.assertFalse(app.can_rebuild(row,dict(payload,copyJobId=self.id)))


    def test_resume_finished_database(self):
        import isolated_app_agent as remote
        request=dict(self.payload,copyJobId=self.id,previewJobId='JOB-aaabbbccdd',
                     originalJobId='JOB-0000000001',rebuildJobId='JOB-0000000002',confirmation='RESUME JOB-0000000002')
        row=dict(id=request['rebuildJobId'],action=app.REBUILD,target='test',effectsStarted=True,
                 status='failed',error='REPLICA_DISK',payload=dict(request),
                 remoteOperations=[dict(env='backup',action='epoch-app-rebuild')])
        self.assertTrue(app.can_resume(row,request))
        for change in [dict(status='running'),dict(error='APP_FAILURE'),dict(resolution={'decision':'retry'})]:
            self.assertFalse(app.can_resume(dict(row,**change),request))
        for change in [dict(copyJobId='other'),dict(confirmation='other'),dict(originalJobId='other')]:
            self.assertFalse(app.can_resume(row,dict(request,**change)))
        self.assertEqual(remote.activation_budget(32*2**30,4*2**30),36*2**30)
        with self.assertRaises(ValueError):
            remote.activation_budget(0,0)


    def test_quartz_and_unopened(self):
        import isolated_app_agent as remote
        props=remote.properties('db','redis')
        self.assertRegex(props,rb'org.quartz.scheduler.instanceId=drill[0-9a-f]{16}\n')
        row=dict(action=app.RESUME,target='test',status='failed',id=self.id,effectsStarted=True,error='APP_BACKEND_EXIT',
                 payload=dict(self.payload,copyJobId='JOB-1111111111',previewJobId='JOB-2222222222',
                              originalJobId='JOB-3333333333',rebuildJobId='JOB-4444444444'),
                 remoteOperations=[dict(env='backup',action='epoch-app-resume')])
        request=dict(row['payload'],resumeJobId=self.id,confirmation='RETRY '+self.id)
        self.assertTrue(app.can_restart(row,request))
        for change in [dict(status='running'),dict(error='APP_HTTP'),dict(resolution={'decision':'retry'})]:
            self.assertFalse(app.can_restart(dict(row,**change),request))
