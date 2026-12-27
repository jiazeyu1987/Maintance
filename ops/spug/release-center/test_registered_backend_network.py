import copy
import io
import json
import unittest
from unittest.mock import patch
import intruoyi_runtime_agent as agent
from intruoyi_runtime import RuntimeBlocked
from test_resume_test_tail import AcceptanceIngressTest


class RegisteredNetworkTest(unittest.TestCase):
    def test_explicit_network_selects_address_without_mutating_endpoints(self):
        backend={'NetworkSettings':{'Networks':{'egress':{'IPAddress':'172.18.0.2'},'registered':{'IPAddress':'172.29.235.25'}}}}
        before=copy.deepcopy(backend)
        self.assertEqual(agent.registered_backend_address({'acceptanceNetwork':'registered'},backend),'172.29.235.25')
        self.assertEqual(backend,before)

    def test_missing_registration_or_address_never_uses_other_network(self):
        backend={'NetworkSettings':{'Networks':{'egress':{'IPAddress':'172.18.0.2'},'registered':{'IPAddress':''}}}}
        for profile in ({},{'acceptanceNetwork':'missing'},{'acceptanceNetwork':'registered'}):
            with self.subTest(profile=profile),self.assertRaises(RuntimeBlocked):
                agent.registered_backend_address(profile,backend)

    def test_acceptance_ingress_preserves_additional_egress_network(self):
        fixture=AcceptanceIngressTest();fixture.setUp()
        fixture.backend['NetworkSettings']['Networks']['egress']={'IPAddress':'172.18.0.2'}
        before=copy.deepcopy(fixture.backend)
        with patch.object(agent.remote,'run',side_effect=fixture.remote_run),patch.object(agent.remote,'inspect',side_effect=fixture.inspect):
            spec=agent.acceptance_spec(fixture.profile)
        self.assertIn('http://172.29.235.25:48081',spec['nginx'])
        self.assertNotIn('172.18.0.2',spec['nginx'])
        self.assertEqual(fixture.backend,before)

    def test_health_and_tail_probe_only_registered_address(self):
        backend={'State':{'Running':True},'Config':{'Env':['INTRUOYI_RELEASE_MAINTENANCE=true']},
                 'NetworkSettings':{'Networks':{'egress':{'IPAddress':'172.18.0.2'},'registered':{'IPAddress':'172.29.235.25'}}}}
        profile={'backend':'backend','acceptanceNetwork':'registered','acceptanceUrl':'http://acceptance',
                 'entryUrl':'http://public','startupTimeout':1}
        urls=[]
        def response(url,timeout):
            urls.append(url)
            if url.endswith('/release-info.json'):value={'releaseTag':'tag'}
            elif url.endswith('/health'):value={'status':'UP'}
            else:value={'status':'available','releaseTag':'tag','maintenance':True,'schedulingDisabled':True,
                        'consumersDisabled':True,'protocol':agent.PROTOCOL,'startupReady':True,
                        'activationState':'closed','flowableDisabled':True}
            result=io.BytesIO(json.dumps(value).encode());result.status=200;return result
        with patch.object(agent.remote,'inspect',return_value=backend),patch.object(agent,'urlopen',side_effect=response):
            agent.health(profile,'tag',True)
            agent.resume_backend_health(profile,'tag')
        self.assertTrue(any(url.startswith('http://172.29.235.25:48081') for url in urls))
        self.assertFalse(any('172.18.0.2' in url for url in urls))


if __name__=='__main__':unittest.main()
