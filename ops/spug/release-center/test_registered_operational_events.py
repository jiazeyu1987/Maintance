"""An approved target event must not authorize unrelated schema drift."""
import copy
import hashlib
import json
import unittest
from datetime import datetime, timezone

from registered_operational_events import inspect_events, bind_zero_migration_basis, require_release_window


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class RegisteredOperationalEventsTest(unittest.TestCase):
    def setUp(self):
        self.event = dict(name='approved_activation', status='ENABLED', definition='BEGIN SELECT 1; END',
                          eventType='ONE TIME', executeAtUtc='2030-01-02T05:00:00+00:00',
                          timeZone='+00:00', onCompletion='PRESERVE', definer='owner@localhost',
                          lastExecuted=None, sqlMode='STRICT_TRANS_TABLES', comment='Approved activation')
        self.application = dict(tables=['business'], columns='business\tid\tbigint', indexes='primary',
                                options='InnoDB', triggers='', routines='', events='')
        self.raw = dict(schema=copy.deepcopy(self.application), databaseIdentity='app\tuuid\t8.0\t0')
        self.raw['schema']['events'] = self.event['name']+'\tENABLED\t'+self.event['definition']
        self.raw['schemaSha256'] = digest(self.raw['schema'])
        self.contract = dict(version='registered-operational-events-v1', environment='prod',
                             releaseTag='2030-01-01-12-00-00', approvalReference='task/user-confirmation',
                             databaseIdentitySha256=digest(self.raw['databaseIdentity']),
                             releaseNotAfter='2030-01-02T03:00:00+00:00',
                             events=[dict(name=self.event['name'], sha256=digest(self.event))])
        self.profile = dict(environment='prod', registeredOperationalEvents=self.contract)
        self.plan = dict(status='passed', items=[dict(action='SKIP_ALREADY_APPLIED')])

    def inspect(self, events=None):
        return inspect_events(self.raw, self.profile, [self.event] if events is None else events)

    def test_exact_event_preserved_and_only_application_schema_compared(self):
        original=copy.deepcopy(self.raw)
        proof=self.inspect()
        self.assertEqual(proof['applicationSchemaSha256'],digest(self.application))
        self.assertEqual(proof['fullSchemaSha256'],self.raw['schemaSha256'])
        self.assertEqual(self.raw,original)
        basis=bind_zero_migration_basis(proof,digest(self.application),self.plan,
                                        self.profile,self.contract['releaseTag'])
        self.assertEqual(basis['expectedFullSchemaSha256'],self.raw['schemaSha256'])
        self.assertEqual(basis['sourceVerifiedSchemaSha256'],digest(self.application))

    def test_each_registered_metadata_change_is_rejected(self):
        for key in self.event:
            with self.subTest(key=key):
                event=copy.deepcopy(self.event);event[key]='changed'
                with self.assertRaises(ValueError):self.inspect([event])

    def test_missing_duplicate_and_unknown_events_rejected(self):
        for events in ([],[self.event,self.event],[self.event,dict(self.event,name='unknown')]):
            with self.subTest(events=len(events)):
                with self.assertRaises(ValueError):self.inspect(events)

    def test_wrong_database_environment_and_missing_approval_rejected(self):
        for key in ('databaseIdentitySha256','environment','approvalReference'):
            with self.subTest(key=key):
                original=self.contract[key];self.contract[key]=''
                with self.assertRaises(ValueError):self.inspect()
                self.contract[key]=original

    def test_schema_snapshot_must_match_event_inventory_and_full_digest(self):
        for key in ('events','columns'):
            with self.subTest(key=key):
                original=self.raw['schema'][key];self.raw['schema'][key]+='changed'
                with self.assertRaises(ValueError):self.inspect()
                self.raw['schema'][key]=original

    def test_business_schema_change_cannot_be_exempted(self):
        self.raw['schema']['columns']='changed business schema'
        self.raw['schemaSha256']=digest(self.raw['schema'])
        with self.assertRaises(ValueError):
            bind_zero_migration_basis(self.inspect(),digest(self.application),self.plan,self.profile,self.contract['releaseTag'])

    def test_migrations_wrong_candidate_and_modified_proof_rejected(self):
        proof=self.inspect()
        with self.assertRaises(ValueError):
            bind_zero_migration_basis(proof,digest(self.application),dict(status='passed',items=[dict(action='APPLY')]),self.profile,self.contract['releaseTag'])
        with self.assertRaises(ValueError):
            bind_zero_migration_basis(proof,digest(self.application),self.plan,self.profile,'other-release')
        proof['contractSha256']='changed'
        with self.assertRaises(ValueError):
            bind_zero_migration_basis(proof,digest(self.application),self.plan,self.profile,self.contract['releaseTag'])

    def test_admission_requires_complete_operation_window_before_schedule(self):
        now=datetime(2030,1,2,1,tzinfo=timezone.utc)
        require_release_window(self.inspect(),3600,now)
        with self.assertRaises(ValueError):require_release_window(self.inspect(),7201,now)
        with self.assertRaises(ValueError):require_release_window(self.inspect(),0,now)
        self.contract['releaseNotAfter']='2030-01-02T05:00:00+00:00'
        with self.assertRaises(ValueError):self.inspect()

    def test_ordinary_profiles_keep_original_full_schema_contract(self):
        self.assertIsNone(inspect_events(self.raw,dict(environment='prod'),[self.event]))


if __name__=='__main__':unittest.main()
