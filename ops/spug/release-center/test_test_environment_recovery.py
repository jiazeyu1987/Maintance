"""Fail-closed release recovery proof bound to the original test publish job."""
import unittest

from test_environment_recovery import make_test_environment_recovery_proof


class TestEnvironmentRecoveryProofTests(unittest.TestCase):
    def fixture(self):
        original = dict(id='JOB-1111111111', requestId='publish-1234', action='publish-test',
                       status='failed', target='test', releaseTag='2026-12-16-10-11-12',
                       originState=dict(releaseTag='2026-12-01-00-00-00',
                           images={'backend':'sha256:'+'a'*64, 'frontend':'sha256:'+'b'*64},
                           schemaSha256='c'*64, ledgerSha256='d'*64, fingerprint='e'*64))
        recovery_job = dict(id='JOB-2222222222', requestId='recovery-1234', action='accept-recovery',
            originalDeploymentJobId=original['id'], target='test', releaseTag=original['releaseTag'],
            originalRequestId=original['requestId'],
            recoveryJobId='JOB-3333333333',
            payload={'jobId':original['id']})
        observed = dict(releaseTag=original['originState']['releaseTag'],
            images=original['originState']['images'], schemaSha256=original['originState']['schemaSha256'],
            ledgerSha256=original['originState']['ledgerSha256'], fingerprint=original['originState']['fingerprint'],
            maintenance=False, backendHealth={'status':'UP'}, frontendHttpStatus=200)
        receipt = dict(jobId='JOB-3333333333', originalJobId=original['id'],
                       phase='opened', openingJobId=recovery_job['id'])
        return original, recovery_job, observed, receipt

    def test_proof_is_bound_to_original_publish_and_verified_opened_baseline(self):
        original, recovery_job, observed, receipt = self.fixture()
        proof = make_test_environment_recovery_proof(original, recovery_job, observed, receipt)
        self.assertEqual(proof, dict(version='TestEnvironmentRecovery/v1', status='recovered',
            target='test', releaseTag=original['releaseTag'], requestId=original['requestId'],
            baselineRestored=True, recoveryJobId=recovery_job['id'], receipt=dict(
                jobId=receipt['jobId'], originalJobId=receipt['originalJobId'],
                phase=receipt['phase'], confirmedByJobId=recovery_job['id'])))
        confirmed_receipt = dict(receipt, confirmedByJobId=recovery_job['id'])
        confirmed_receipt.pop('openingJobId')
        proof = make_test_environment_recovery_proof(original, recovery_job, observed, confirmed_receipt)
        self.assertEqual(proof['receipt']['confirmedByJobId'], recovery_job['id'])

    def test_no_proof_for_wrong_owner_partial_recovery_or_unverified_baseline(self):
        mutations = (
            ('request-id', lambda o,j,x,r: j.update(originalRequestId='wrong-request')),
            ('wrong-original', lambda o,j,x,r: j.update(originalDeploymentJobId='JOB-9999999999')),
            ('wrong-target', lambda o,j,x,r: j.update(target='prod')),
            ('candidate-still-running', lambda o,j,x,r: x.update(maintenance=True)),
            ('changed-schema', lambda o,j,x,r: x.update(schemaSha256='f'*64)),
            ('changed-fingerprint', lambda o,j,x,r: x.update(fingerprint='f'*64)),
            ('receipt-not-opened', lambda o,j,x,r: r.update(phase='restored')),
            ('receipt-wrong-recovery-job', lambda o,j,x,r: r.update(jobId='JOB-4444444444')),
            ('receipt-unconfirmed', lambda o,j,x,r: r.pop('openingJobId')),
            ('original-already-resolved', lambda o,j,x,r: o.update(resolution={'decision':'restored'})),
        )
        for name, mutate in mutations:
            with self.subTest(name=name):
                original, recovery_job, observed, receipt = self.fixture()
                mutate(original, recovery_job, observed, receipt)
                with self.assertRaises(ValueError):
                    make_test_environment_recovery_proof(original, recovery_job, observed, receipt)


if __name__ == '__main__':
    unittest.main()
