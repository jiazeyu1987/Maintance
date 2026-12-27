"""Interrupted prepared TEST rollout, including automatic addressing on egress."""
import copy
import unittest

import intruoyi_runtime_agent as agent
from intruoyi_runtime import RuntimeBlocked
from intruoyi_executor import _IntRuoyiExecutor


class PreparedSwitchTests(unittest.TestCase):
    def setUp(self):
        self.original = dict(Config={'Image':'previous'}, HostConfig={'NetworkMode':'primary'},
                             NetworkSettings={'Networks':{
                                 'primary':dict(IPAMConfig={'IPv4Address':'10.2.0.10'}, IPAddress='10.2.0.10'),
                                 'erp':dict(IPAMConfig=None, IPAddress='172.18.0.2')}})

    def test_automatic_egress_must_not_be_pinned_to_an_observed_address(self):
        old = copy.deepcopy(self.original)
        endpoints = agent.clone_config(self.original,'new')['NetworkingConfig']['EndpointsConfig']
        self.assertEqual(endpoints, {'primary':{'IPAMConfig':{'IPv4Address':'10.2.0.10'}},'erp':{}})
        self.assertEqual(self.original,old)

    def test_explicit_secondary_ip_is_preserved(self):
        self.original['NetworkSettings']['Networks']['erp']['IPAMConfig']={'IPv4Address':'172.18.0.8'}
        endpoint = agent.clone_config(self.original,'new')['NetworkingConfig']['EndpointsConfig']['erp']
        self.assertEqual(endpoint, {'IPAMConfig':{'IPv4Address':'172.18.0.8'}})

    def test_only_exact_failed_deployment_can_request_continuation(self):
        tag = '2026-12-10-01-02-03'
        binding = dict(buildJobId='JOB-aaaaaaaaaa', releaseTag=tag, gitCommit='a'*40, version='TestBuildPreparation/v1')
        owner = dict(id=binding['buildJobId'],action='build-release',status='succeeded',
                     testPreparation=dict(status='prepared',binding=binding))
        failed = dict(id='JOB-bbbbbbbbbb',action='publish-test',target='test',status='failed',
                      releaseTag=tag, testPreparationBinding=binding, effectsStarted=True)
        executor = _IntRuoyiExecutor.__new__(_IntRuoyiExecutor)
        executor.state = dict(jobs=[owner,failed], packages=[dict(releaseTag=tag,testPreparation=binding)])
        request = dict(jobId=failed['id'],decision='retry',releaseTag=tag)
        executor.check_test_preparation_admission('resolve-task', request)
        for change in [dict(decision='abandon'),dict(jobId=owner['id']),dict(releaseTag='other')]:
            with self.assertRaises(ValueError):
                executor.check_test_preparation_admission('resolve-task',dict(request,**change))
        failed['resolution'] = {'decision':'retry'}
        with self.assertRaises(ValueError):
            executor.check_test_preparation_admission('resolve-task',request)

    def test_detached_container_requires_exact_stopped_identity(self):
        old = dict(self.original, Id='old', Image='image', Mounts=[], RestartCount=0,
                   State=dict(Running=False, StartedAt='initial', FinishedAt='stop'))
        detached = dict(old,NetworkSettings=dict(Networks={}))
        agent.verify_detached_backend(old,detached)
        for change in [dict(Id='other'),dict(Image='other'),dict(NetworkSettings=old['NetworkSettings']),
                       dict(State=dict(old['State'],Running=True)),dict(RestartCount=1),
                       dict(Config=dict(Image='different'))]:
            with self.assertRaises(RuntimeBlocked):
                agent.verify_detached_backend(old,dict(detached,**change))


    def test_private_site_keeps_original_and_binds_new_header(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            root = base/'new'
            root.mkdir()
            previous = base/'site.conf'
            old, new = '2026-12-12-11-00-00', '2026-12-13-01-10-00'
            site = 'listen 127.0.0.1:39102; add_header X-Intruoyi-Release "'+old+'" always;'
            previous.write_text(site,encoding='utf8')
            mount = dict(Source=str(previous), Destination='/etc/nginx/conf.d/default.conf',RW=False)
            labels = {'intruoyi.online.port':'39102','intruoyi.online.tag':old,'intruoyi.online.role':'frontend'}
            config = dict(Labels=labels, HostConfig=dict(Binds=[str(previous)+':/etc/nginx/conf.d/default.conf:ro']))
            profile = dict(environment='test',stagingRoot=str(base))
            updated = agent.online_site(profile, root, dict(Mounts=[mount]), config, new)
            self.assertEqual(previous.read_text('utf8'),site)
            self.assertEqual(Path(updated['Source']).read_text('utf8'),site.replace(old,new))
            self.assertEqual(config['Labels']['intruoyi.online.tag'],new)
            with self.assertRaises(RuntimeBlocked):
                agent.online_site(profile,root,dict(Mounts=[mount]),config,new)
