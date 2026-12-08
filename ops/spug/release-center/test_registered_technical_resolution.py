import copy
import threading
import unittest
from unittest.mock import patch
from intruoyi_executor import IntRuoyiExecutor


class RegisteredTechnicalResolutionTest(unittest.TestCase):
    def fixture(self):
        e=IntRuoyiExecutor.__new__(IntRuoyiExecutor)
        e.c={'applicationId':'intruoyi'};e.lock=threading.RLock()
        e.ensure_persistence=lambda:None;e.save=lambda:None
        checks={k:dict(status='passed') for k in ('version','upgrade','login')}
        proof=dict(jobId='accepted',env='prod',releaseTag='old-tag',packageSha256='hash',status='passed',checks=checks,reconcilesJobIds=['failed'])
        failed=dict(id='failed',requestId='failed-request',action='promote-prod',target='prod',releaseTag='old-tag',status='failed',effectsStarted=True,currentStep='technical-login',finishedAt='2026-12-02-10-00-00',reconciledBy='accepted',superseded=True,
                    technicalVerification=dict(proof,jobId='failed',status='failed',checks=dict(checks,login=dict(status='failed'))))
        accepted=dict(id='accepted',requestId='accepted-request',action='accept-prod',target='prod',releaseTag='old-tag',status='succeeded',createdAt='2026-12-02-10-01-00',technicalVerification=proof)
        p=dict(releaseTag='old-tag',packageSha256='hash',outcomes={'prod':dict(deployment=dict(status='succeeded',jobId='failed'),technical=proof)})
        e.state=dict(packages=[p],jobs=[failed,accepted],environments={'prod':dict(maintenance=False)})
        return e,failed,accepted,p

    def submit(self,e):
        with patch('intruoyi_executor.threading.Thread'):
            return e.submit('register-targets',dict(applicationId='intruoyi',target='prod',requestId='register-proven-history'),'tester')

    def test_proven_old_technical_reconciliation_allows_registration_without_rewriting_failure(self):
        e,f,a,p=self.fixture();before=copy.deepcopy(f)
        result=self.submit(e)
        self.assertEqual(result['status'],'running');self.assertEqual(f,before)
        self.assertEqual(result['reconciledTechnicalIncidents'],[dict(failedJobId='failed',reconciledBy='accepted',releaseTag='old-tag',environment='prod',packageSha256='hash')])

    def test_incomplete_or_mismatched_reconciliation_is_rejected(self):
        changes=[lambda f,a,p:f.pop('reconciledBy'),lambda f,a,p:f.update(currentStep='apply-migrations'),
            lambda f,a,p:f.update(superseded=False),lambda f,a,p:a.update(status='failed'),
            lambda f,a,p:a.update(target='test'),lambda f,a,p:a.update(releaseTag='different'),
            lambda f,a,p:a.update(createdAt='2026-12-01-00-00-00'),lambda f,a,p:a.update(action='build-release'),
            lambda f,a,p:a['technicalVerification'].update(reconcilesJobIds=[]),
            lambda f,a,p:a['technicalVerification']['checks']['login'].update(status='failed'),
            lambda f,a,p:p.update(packageSha256='changed'),
            lambda f,a,p:p['outcomes']['prod']['deployment'].update(jobId='another'),
            lambda f,a,p:f.update(remoteOperations=[dict(env='test',action='deploy')])]
        for change in changes:
            with self.subTest(change=changes.index(change)):
                e,f,a,p=self.fixture();change(f,a,p)
                with self.assertRaisesRegex(ValueError,'Failed remote effects'):self.submit(e)


if __name__=='__main__':unittest.main()
