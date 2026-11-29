"""Pure admission tests for the reviewed prospective snapshot policy."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent))
import intruoyi_runtime_agent as agent
from intruoyi_runtime import RuntimeBlocked, validate_migration_handler
from test_route_snapshot_handler import SnapshotHandlerTests

MID = '20261130_mes_route_snapshot_prospective_contract'
IDENTITY = '20261102_mes_route_snapshot_prospective_identity'
CONTRACT = dict(id='mes-route-snapshot-prospective',
                file='sql/mysql/database-contracts/mes-route-snapshot-prospective.sql',
                sha256='0b1e36aca35978799a920b4f2bc823d7b0c0e5fdd1398de3cdc09861ff1a0976')


class ProspectiveAdmissionTests(unittest.TestCase):
    def setUp(self):
        legacy = SnapshotHandlerTests()
        legacy.setUp()
        self.item = dict(migrationId=MID, file='sql/mysql/'+MID+'.sql',
            sha256='dd866bccb32a0464cb55dd6965b1e66dff08a588c9658f4df27fc44a7fc90b32',
            type='schema', allowedEnvironments=['test','backup','prod'],
            dependsOn=[IDENTITY], riskLevel='medium', requiresTargetPreflight=True,
            supersedes=[agent.ROUTE_LEGACY_MIGRATION], allowedPublishScopes=[],
            applyOrder=10, sessionProfile='', approvedHook='', resultAssertion='',
            targetPreflight=dict(reference='sql/mysql/target-preflight/'+MID+'.preflight.sql',
                sha256='eb70c8846faf0f54ce16c9514b9a055837ad9d53477478ec7ee506edca9b0460', readOnly=True))
        self.manifest = dict(legacy.manifest,
            migrations=[legacy.item,legacy.successor(),dict(migrationId=IDENTITY,
                sha256='10c206823daafb0d98989aeff768e3fd8b6b8a29322cc6bafcea805e13767b18'),self.item],
            databaseContract=dict(schemaVersion='ApplicationDatabaseContract/v1',checks=[CONTRACT]),
            files=[dict(name=CONTRACT['file'],sha256=CONTRACT['sha256'])])

    def test_exact_successor_selected_without_old_cli(self):
        self.assertEqual(agent.reviewed_snapshot_migrations(self.manifest), [self.item])

    def test_handler_rejects_changed_reviewed_identity(self):
        self.assertEqual(validate_migration_handler(self.item), '')
        for field,value in dict(sha256='0'*64,dependsOn=[],supersedes=[],approvedHook='arbitrary',
                requiresTargetPreflight=False,applyOrder=11,type='data',allowedPublishScopes=['full']).items():
            with self.subTest(field=field),self.assertRaises(RuntimeBlocked):
                validate_migration_handler(dict(self.item,**{field:value}))

    def test_contract_and_original_chain_are_required(self):
        cases=[]
        for index in range(3):
            case=copy.deepcopy(self.manifest);case['migrations'].pop(index);cases.append(case)
        for field in ('databaseContract','files'):
            case=copy.deepcopy(self.manifest);case.pop(field);cases.append(case)
        case=copy.deepcopy(self.manifest);case['databaseContract']['checks'][0]['sha256']='0'*64;cases.append(case)
        case=copy.deepcopy(self.manifest);case['migrations'][2]['sha256']='0'*64;cases.append(case)
        case=copy.deepcopy(self.manifest);case['migrations'].append(dict(migrationId='unknown',supersedes=[MID]));cases.append(case)
        for case in cases:
            with self.subTest(case=case),self.assertRaises(RuntimeBlocked):
                agent.reviewed_snapshot_migrations(case)

    def test_preflight_descriptor_is_pinned(self):
        for change in (dict(sha256='0'*64),dict(readOnly=False),dict(reference='other.sql')):
            case=copy.deepcopy(self.manifest)
            case['migrations'][-1]['targetPreflight'].update(change)
            with self.subTest(change=change),self.assertRaises(RuntimeBlocked):
                agent.reviewed_snapshot_migrations(case)


if __name__ == '__main__':
    unittest.main()
