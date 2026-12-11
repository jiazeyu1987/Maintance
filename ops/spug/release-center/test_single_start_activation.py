"""Candidate identity, real file records and external Docker boundaries; no server writes."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import intruoyi_runtime_agent as a
from intruoyi_runtime import RuntimeBlocked, validate_release_state


class SingleStartActivationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tag = '2026-12-11-01-02-03'
        self.root = Path(self.temp.name)/self.tag
        self.root.mkdir()
        self.instance = '12345678-1234-1234-1234-123456789abc'
        self.candidate = dict(releaseTag=self.tag, maintenanceProtocol=a.PROTOCOL,
                              images={'backend':{'id':'backend-image'},'frontend':{'id':'frontend-image'}},
                              releaseSettings={'gxpAuditMode':'FORMAL'})
        (self.root/'deployment-pending.json').write_text(json.dumps(self.candidate))
        self.backend = dict(Id='same-backend', Name='/backend', Image='backend-image',
                            Config={'Env':['INTRUOYI_RELEASE_MAINTENANCE=true']}, State={'Running':True})
        self.frontend = dict(Id='frontend', Image='frontend-image', State={'Running':False})
        self.profile = dict(stagingRoot=self.temp.name, backend='backend', frontend='frontend')
        self.opened = False
        self.state = dict(status='available', releaseTag=self.tag, maintenance=True, protocol=a.PROTOCOL,
                          startupReady=True, activationState='closed', instanceId=self.instance,
                          schedulingDisabled=True, consumersDisabled=True, flowableDisabled=True)
        self.inspect = patch.object(a.remote, 'inspect', side_effect=lambda name: self.backend if name == 'backend' else self.frontend).start()
        self.files = patch.object(a, 'container_json', side_effect=self.container_json).start()
        self.health = patch.object(a, 'health', side_effect=self.verify_health).start()
        self.run = patch.object(a.remote, 'run', side_effect=self.request).start()
        self.database = patch.object(a, 'verify_database_contract').start()
        self.fence = patch.object(a, 'check_fence').start()
        self.finish = patch.object(a, 'finish_reopen', return_value={'opened':True}).start()
        self.docker = patch.object(a, 'docker').start()
        self.replace = patch.object(a, 'replace').start()
        self.addCleanup(patch.stopall)

    def container_json(self, identifier, path):
        if path.endswith('release-info.json'): return {'releaseTag':self.tag}
        if path.endswith('business-enabled.json') and self.opened:
            return dict(protocol=a.PROTOCOL, state='enabled', releaseTag=self.tag, instanceId=self.instance)
        return None

    def request(self, command, data=None, timeout=None):
        self.assertEqual(command[:4], ['docker','exec','-i','same-backend'])
        self.assertEqual(json.loads(data), dict(releaseTag=self.tag, instanceId=self.instance))
        self.opened = True

    def verify_health(self, profile, tag, maintenance, **options):
        self.assertEqual(maintenance, not self.opened)
        return {'writerControls':copy.deepcopy(self.state)}

    def test_reopens_same_process_without_stop_replace_or_second_start(self):
        self.assertEqual(a.reopen(self.profile), {'opened':True})
        self.assertEqual(self.backend['Id'], 'same-backend')
        self.run.assert_called_once()
        self.replace.assert_not_called()
        self.docker.assert_not_called()
        self.database.assert_called_once_with(self.profile, self.root, 'before-backend-open')
        record=json.loads((self.root/'activation-request.private.json').read_text())
        self.assertEqual(record['backendId'], 'same-backend')
        self.assertEqual(record['instanceId'], self.instance)

    def test_unready_or_unfenced_writers_never_receive_activation(self):
        for field in ('startupReady','schedulingDisabled','consumersDisabled','flowableDisabled'):
            with self.subTest(field=field):
                before=self.state[field]; self.state[field]=False
                with self.assertRaises(RuntimeBlocked): a.reopen(self.profile)
                self.run.assert_not_called()
                self.finish.assert_not_called()
                self.state[field]=before

    def test_lost_response_can_finish_using_bound_durable_marker_without_reactivation(self):
        a.reopen(self.profile)
        self.finish.reset_mock(); self.run.reset_mock()
        self.assertEqual(a.reopen(self.profile), {'opened':True})
        self.run.assert_not_called()
        self.finish.assert_called_once()

    def test_different_process_marker_cannot_authorize_tail(self):
        a.reopen(self.profile)
        self.instance='99999999-1234-1234-1234-123456789abc'
        with self.assertRaisesRegex(RuntimeBlocked, 'activation evidence differs'): a.reopen(self.profile)

    def test_new_candidate_protocol_cannot_be_attested_by_old_or_unready_backend(self):
        state=copy.deepcopy(self.state)
        state.pop('protocol')
        with self.assertRaisesRegex(RuntimeBlocked, 'candidate protocol'):
            validate_release_state(state,self.tag,True,a.PROTOCOL)
        state=copy.deepcopy(self.state);state['startupReady']=False
        with self.assertRaisesRegex(RuntimeBlocked,'runners'):
            validate_release_state(state,self.tag,True,a.PROTOCOL)


if __name__ == '__main__': unittest.main()
