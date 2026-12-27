import unittest

import online_backup_preflight as check


class OnlineBackupPreflightTests(unittest.TestCase):
    def test_reject_redirected_hosts_before_ssh(self):
        for role in ('test', 'backup'):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, 'TARGET'):
                check.validate_target(role, dict(environment=role, host='172.30.30.57'))

    def test_reject_production_even_if_named_test(self):
        with self.assertRaisesRegex(ValueError, 'TARGET'):
            check.validate_target('test', dict(environment='prod', host='172.30.30.58'))

    def test_reference_sizes_and_missing_are_distinct(self):
        refs = [('a b', 1), ('a b', 2), ('a+b', 4), ('missing', 9)]
        result = check.references(refs, {'a b': 2, 'a+b': 7, 'other': 1})
        self.assertEqual(result, dict(rows=4, paths=3, missing=1, conflictingSizes=1,
                                      unmatchedSizes=1, otherObjects=1, differentRows=2, unmatchedRows=1))
        self.assertNotIn('a+b', str(result))

    def test_content_checks_start_from_business_rows(self):
        key = 'internal-file.pdf'
        digest = 'e'*64
        rows = [('1','0','0','','0',''), ('2','1','1',key,'7',digest),
                ('3','1','1',key,'7','f'*64), ('4','1','0',key,'7',digest),
                ('5','1','1','absent.pdf','7',digest), ('6','1','1',key,'6',digest)]
        report = check.compare_links(rows, {key:(7,digest)})
        self.assertEqual(report, dict(total=6, verified=1, missingRegistration=1, invalidMetadata=1,
                                      missingObject=1, sizeMismatch=1, hashMismatch=1))
        self.assertNotIn(key,str(report))
        self.assertNotIn(digest,str(report))
        with self.assertRaisesRegex(ValueError,'DUPLICATE_BUSINESS_ROW'):
            check.compare_links(rows+rows, {})

    def test_retention_expiry_and_hold_are_independent(self):
        import datetime
        now = datetime.datetime(2026,12,24,tzinfo=datetime.timezone.utc)
        headers = {'x-amz-object-lock-mode':'COMPLIANCE',
                   'x-amz-object-lock-retain-until-date':'2026-06-01T00:00:00Z',
                   'x-amz-object-lock-legal-hold':'ON'}
        self.assertEqual(check.lock_state(headers,now), (True,False))
        headers['x-amz-object-lock-legal-hold']='OFF'
        self.assertEqual(check.lock_state(headers,now), (False,False))
        headers['x-amz-object-lock-retain-until-date']='2026-12-25T00:00:00Z'
        self.assertEqual(check.lock_state(headers,now), (False,True))
        headers.pop('x-amz-object-lock-mode')
        with self.assertRaises(ValueError):
            check.lock_state(headers,now)

    def test_extra_recovery_reasons(self):
        source = dict(unregisteredClients=0, unregisteredBuckets=0, unversioned=0,
                      transactions=0, nonInnoDB=0, references=dict(missing=0, unmatchedSizes=0),
                      documents=dict(batch=dict(total=12,verified=9),copies=dict(total=9,verified=8)),
                      protected=dict(unprotected=1))
        data = check.report(source,dict(targetExists=False))
        self.assertTrue({'BATCH_ARCHIVE','CONTROLLED_COPY','ARCHIVE_PROTECTION',
                         'ARCHIVE_REPLICA_UNPROVEN','SIGNATURE_RECOVERY_UNPROVEN'} <= set(data['blockers']))
        self.assertFalse(data['recoveryPointIssued'])

    def test_quiet_sample_cannot_authorize_a_backup(self):
        data = check.report(dict(unregisteredClients=0, unregisteredBuckets=0, unversioned=0,
                                 transactions=0, nonInnoDB=0, references=dict(missing=0, unmatchedSizes=0)),
                            dict(targetExists=False))
        self.assertFalse(data['recoveryPointIssued'])
        self.assertIn('COMMON_SNAPSHOT_UNPROVEN', data['blockers'])
        self.assertEqual(data['status'], 'BLOCKED')

    def test_unregistered_clients_and_occupied_target_block(self):
        data = check.report(dict(unregisteredClients=1, unregisteredBuckets=1, unversioned=1,
                                 transactions=0, nonInnoDB=0, references=dict(missing=1, unmatchedSizes=3)),
                            dict(targetExists=True))
        for reason in ('CLIENT_SCOPE', 'BUCKET_SCOPE', 'UNVERSIONED_BUCKET', 'TARGET_OCCUPIED',
                       'MISSING_OBJECTS', 'SOURCE_SIZE_MISMATCH'):
            self.assertIn(reason, data['blockers'])

    def test_version_drift_or_mixed_gateway_rejected(self):
        tag = '2026-12-24-16-42-43'
        self.assertEqual(check.same_release([tag] * 4), tag)
        for other in ('2026-12-23-22-03-26', None, 'latest'):
            with self.assertRaisesRegex(ValueError, 'RELEASE'):
                check.same_release([tag, tag, tag, other])


    def test_spug_limited_to_readonly_action_and_version(self):
        from smart_test import smart_view
        payload = dict(applicationId='intruoyi', target='test', requestId='a' * 32,
                       confirmation='CHECK', releaseTag='2026-12-24-16-42-43')
        check.validate_request(payload)
        for change in (dict(target='backup'), dict(host='other'), dict(confirmation='TEST'),
                       dict(path='/'), dict(command='ls')):
            with self.assertRaises(ValueError):
                check.validate_request(dict(payload, **change))
        view = smart_view(dict(application=dict(capabilities={}), jobs=[], environments=dict(test={})))
        self.assertTrue(view['application']['capabilities']['backupPreflight'])
