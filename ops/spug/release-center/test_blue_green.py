import unittest

from blue_green import baseline, check_route, check_target, owned, validate_request


class BlueGreenTests(unittest.TestCase):
    tag = '2026-12-23-22-03-26'
    images = dict(frontend='sha256:'+'1'*64, backend='sha256:'+'2'*64)

    def test_confirmed_test_only(self):
        data = dict(target='test', applicationId='intruoyi', requestId='a'*32,
                    releaseTag=self.tag, confirmation='TEST')
        validate_request(data)
        for wrong in [dict(target='prod'), dict(target='backup'), dict(applicationId='other'),
                      dict(requestId=''), dict(confirmation=''), dict(host='localhost'), dict(releaseTag='latest')]:
            with self.assertRaises(Exception):
                validate_request(dict(data, **wrong))

    def test_host_bound(self):
        profile = dict(environment='test',host='172.30.30.58',url='http://172.30.30.58:8081')
        check_target(profile)
        for wrong in [dict(host='172.30.30.57'), dict(environment='prod'), dict(url='http://localhost')]:
            with self.assertRaises(Exception):
                check_target(dict(profile, **wrong))

    def test_baseline_pin(self):
        state = dict(baselineStatus='registered', releaseTag=self.tag, maintenance=False, images=self.images,
                     readOnly=dict(read_only=False,super_read_only=False))
        self.assertEqual(baseline(state,self.tag),self.images)
        for wrong in [dict(maintenance=True),dict(recoveryPending=True),dict(frontendPatchTag='p'),
                      dict(readOnly={}),dict(images={}),dict(releaseTag='older')]:
            with self.assertRaises(Exception):
                baseline(dict(state, **wrong),self.tag)

    def test_route_evidence(self):
        check_route(['blue']*6 + ['green']*6 + ['blue']*6)
        with self.assertRaises(RuntimeError):
            check_route(['blue','green','blue'])
        for bad in [[], ['blue'], ['blue','green'], ['green','blue'], ['blue','502','blue'],
                    ['blue','green','blue','green','blue']]:
            with self.assertRaises(Exception):
                check_route(bad)

    def test_existing_job_lock_and_replay(self):
        import threading
        from intruoyi_executor import IntRuoyiExecutor
        from intruoyi_runtime import Runtime
        e = IntRuoyiExecutor.__new__(IntRuoyiExecutor)
        e.lock = threading.RLock()
        e.c = dict(applicationId='intruoyi')
        e.runtime = Runtime(dict(targets=dict(test=dict(environment='test', host='172.30.30.58',
            url='http://172.30.30.58:8081', entryUrl='http://172.30.30.58:8081',
            frontend='frontend', backend='backend', database='db', python='python3'))))
        job = dict(id='JOB-123456abcd',status='running',action='publish-test')
        e.state = dict(jobs=[job],packages=[],environments={})
        data = dict(target='test', applicationId='intruoyi', requestId='a'*32,
                    releaseTag=self.tag, confirmation='TEST')
        with self.assertRaisesRegex(ValueError, '任务'):
            e.submit('blue-green-drill',data,'operator')
        job.update(action='blue-green-drill',payload=data,requestId=data['requestId'])
        self.assertIs(e.submit('blue-green-drill',data,'operator'), job)
        with self.assertRaises(ValueError):
            e.submit('blue-green-drill',data,'runtime-control-service')

    def test_ownership(self):
        info = dict(Id='a'*64,Name='/drill',Config=dict(Labels={'spug.bluegreen':'JOB-123456abcd'}))
        self.assertTrue(owned(info,'a'*64,'drill','JOB-123456abcd'))
        for wrong in [dict(Id='b'*64),dict(Name='/live'),dict(Config=dict(Labels={}))]:
            self.assertFalse(owned(dict(info,**wrong),'a'*64,'drill','JOB-123456abcd'))
