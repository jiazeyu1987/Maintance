import unittest

import online_storage as storage


class StorageTests(unittest.TestCase):
    def test_permissions(self):
        documents = storage.policies()
        self.assertEqual(set(documents), {'files', 'archive'})
        for role, doc in documents.items():
            bucket = 'yudao' if role == 'files' else 'edhr-protected-storage-20260601'
            actions = set()
            for s in doc['Statement']:
                self.assertEqual(s['Effect'], 'Allow')
                actions.update(s['Action'])
                self.assertTrue(set(s['Resource']) <= {'arn:aws:s3:::' + bucket, 'arn:aws:s3:::' + bucket + '/*'})
            self.assertTrue({'s3:PutObject', 's3:GetObject'} <= actions)
            self.assertFalse(any('*' in s or not s.startswith('s3:') or 'Bypass' in s for s in actions))
            self.assertEqual('s3:DeleteObject' in actions, role == 'files')
            self.assertEqual('s3:PutObjectRetention' in actions, role == 'archive')

    def test_environment_unchanged_without_support(self):
        values = ['OTHER=1','EDHR_S3_ENDPOINT=http://172.29.235.23:9000',
                  'EDHR_S3_BUCKET=edhr-protected-storage-20260601',
                  'EDHR_S3_ACCESS_KEY=old','EDHR_S3_SECRET_KEY=prior']
        original = values.copy()
        accounts = storage.new_accounts()
        changed = storage.bind(values, accounts)
        self.assertEqual(values, original)
        self.assertNotIn('EDHR_S3_ACCESS_KEY=old', changed)
        self.assertNotIn('EDHR_S3_SECRET_KEY=prior', changed)
        self.assertIn('OTHER=1', changed)
        self.assertIn('INTRUOYI_RELEASE_CHECKPOINT_TARGET=test58', changed)
        self.assertNotEqual(accounts['files']['user'], accounts['archive']['user'])
        self.assertEqual(storage.bind(changed, accounts), changed)
        for bad in (values[1:] + ['EDHR_S3_ACCESS_KEY=other'], values[:1]+values[2:]):
            with self.assertRaises(ValueError):
                storage.bind(bad, accounts)
        with self.assertRaises(ValueError):
            storage.bind(values, dict(accounts, archive=accounts['files']))

    def test_live_identity(self):
        for role in ('backup','prod', 'test'):
            with self.assertRaises(ValueError):
                storage.validate(dict(environment=role, host='172.30.30.57'))

    def test_candidate_opt_in_and_legacy_restart(self):
        sha = 'c' * 40
        profile = dict(environment='test', host='172.30.30.58', entryUrl='http://172.30.30.58:8081',
                       minio='brlab-prod57-nas-test58-20261020-r3-minio',
                       minioBuckets=list(storage.BUCKETS.values()),
                       acceptanceNetwork='brlab-prod57-nas-test58-20261020-r1-net')
        self.assertFalse(storage.enabled(profile, sha))
        profile['onlineCheckpointCommits'] = [sha]
        self.assertTrue(storage.enabled(profile, sha))
        self.assertFalse(storage.enabled(profile, 'd'*40))
        with self.assertRaises(ValueError):
            storage.enabled(dict(profile, host='172.30.30.57'), sha)
        with self.assertRaises(ValueError):
            storage.enabled(dict(profile, onlineCheckpointCommits=['*']), sha)
        values = ['OTHER=1','EDHR_S3_ENDPOINT=http://172.29.235.23:9000',
                  'EDHR_S3_BUCKET=edhr-protected-storage-20260601',
                  'EDHR_S3_ACCESS_KEY=old','EDHR_S3_SECRET_KEY=prior']
        bound = storage.bind(values, storage.new_accounts())
        restored = storage.without_checkpoint(bound)
        self.assertTrue(all('CHECKPOINT' not in v for v in restored))
        self.assertEqual(len(restored), len(values))
