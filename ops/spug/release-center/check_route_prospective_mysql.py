"""Explicit real-MySQL integration check; requires a committed application checkout.

Run from the maintenance worktree with APP_CHECKOUT pointing to the source checkout.
Only the application's isolated synthetic MySQL fixture is mutated.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import intruoyi_runtime_agent as agent
from intruoyi_runtime import package_identity, RuntimeBlocked
from test_route_prospective_handler import ProspectiveAdmissionTests, CONTRACT, MID

app = Path(os.environ['APP_CHECKOUT']).resolve()
def committed(name):
    return subprocess.check_output(['git','-C',str(app),'show','HEAD:'+name])

# Execute exactly the committed fixture module, never dirty application files.
fixture_module = type(os)('committed_fixture')
fixture_module.__file__ = str(app/'scripts/tests/route_snapshot_prospective_mysql_check.py')
exec(compile(committed('scripts/tests/route_snapshot_prospective_mysql_check.py'),
             fixture_module.__file__, 'exec'), fixture_module.__dict__)


class RealOrchestrationCheck(fixture_module.RouteSnapshotProspectiveCheck):
    def test_real_staged_admission_and_terminal_drift(self):
        factory=ProspectiveAdmissionTests();factory.setUp()
        manifest=factory.manifest
        with tempfile.TemporaryDirectory(prefix='prospective-stage-') as folder:
            root=Path(folder)
            paths=[factory.item['file'],factory.item['targetPreflight']['reference'],CONTRACT['file'],
                   'sql/mysql/20261102_mes_route_snapshot_prospective_identity.sql']
            for name in paths:
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
                raw=committed('IntRuoyiBackend/'+name).replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
                path.write_bytes(raw)
            self.assertEqual(factory.item['sha256'],hashlib.sha256((root/factory.item['file']).read_bytes()).hexdigest())
            catalog=dict(schemaVersion='ApplicationDatabaseContract/v1',
                         contracts=[dict(id=CONTRACT['id'],file=Path(CONTRACT['file']).name)])
            catalog_path='sql/mysql/database-contracts/catalog.json'
            (root/catalog_path).write_text(json.dumps(catalog),encoding='utf-8')
            from ops.release.release_database_contract import collect
            descriptor,_=collect(root);manifest['databaseContract']=descriptor
            manifest['files']=[dict(name=c['file'],sha256=c['sha256']) for c in [descriptor['catalog']]+descriptor['checks']]
            (root/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
            (root/'stage-verified.json').write_text(json.dumps(dict(manifestSha256=package_identity(manifest),
                validatedPreflights=[dict(file=factory.item['targetPreflight']['reference'],
                    sha256=factory.item['targetPreflight']['sha256'],migrationId=MID,
                    allowedEnvironments=['test','backup','prod'])])),encoding='utf-8')
            fixture_module.ROOT=root/'sql/mysql'
            self.fixture(False);before=self.digest()
            plan=[dict(migrationId=m['migrationId'],action='APPLY' if m['migrationId']==MID else 'SKIP_IMMUTABLE')
                  for m in manifest['migrations']]
            # Transport adapter executes every query against the real isolated DB.
            # Old CLI is forbidden rather than given a synthetic success result.
            with patch.object(agent,'directory',return_value=root), \
                 patch.object(agent.remote,'sql',side_effect=lambda profile,text:self.sql(text)), \
                 patch.object(agent,'run_snapshot_cli',side_effect=AssertionError('Old full-history CLI invoked')):
                self.assertEqual('STRUCTURAL_PREFLIGHT',agent.snapshot_precheck({'environment':'test'},manifest,plan)[0]['mode'])
                with self.assertRaises(RuntimeBlocked):
                    agent.terminal_snapshot_readiness({'environment':'test'},root,manifest,{})
                self.migrate()
                agent.terminal_snapshot_readiness({'environment':'test'},root,manifest,{})
                self.assertEqual(before,self.digest())
                plan[-1]['action']='SKIP_ALREADY_APPLIED'
                agent.snapshot_precheck({'environment':'test'},manifest,plan)
                plan[0]['action']='APPLY'
                with self.assertRaises(RuntimeBlocked):agent.snapshot_precheck({'environment':'test'},manifest,plan)
                plan[0]['action']='SKIP_IMMUTABLE'
                self.sql('DROP TRIGGER mes_route_snapshot_identity_update;')
                with self.assertRaises(RuntimeBlocked):agent.snapshot_precheck({'environment':'test'},manifest,plan)
                with self.assertRaises(RuntimeBlocked):agent.terminal_snapshot_readiness({'environment':'test'},root,manifest,{})


if __name__=='__main__':
    suite=unittest.TestSuite([RealOrchestrationCheck('test_real_staged_admission_and_terminal_drift')])
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
