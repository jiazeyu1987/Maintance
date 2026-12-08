"""Reservation contracts using actual files; Linux cases use actual flock."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import operation_journal as journal


class PreparationGuard(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binding = dict(version='TestBuildPreparation/v1', buildJobId='JOB-aaaaaaaaaa',
                            releaseTag='2026-12-07-22-00-00', gitCommit='a'*40)
        self.reservation = dict(schemaVersion='TestBuildPreparationReservation/v1',
                                preparation=self.binding, status='prepared')
        self.path = self.root/'.test-build-preparation.json'
        self.write()

    def write(self):
        journal.write(self.path, self.reservation)

    def payload(self, action, job='JOB-bbbbbbbbbb'):
        return dict(action=action, profile=dict(stagingRoot=str(self.root), environment='test'),
                    workflowJobId=job, preparation=copy.deepcopy(self.binding))

    def test_unrelated_mutation_cannot_consume_reservation(self):
        for action in ('maintenance', 'artifact-auto-clean', 'deploy', 'stage-directory'):
            p=self.payload(action);p.pop('preparation')
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, 'preparation'):
                journal.guard_test_preparation(p)

    def test_bound_staging_and_read_only_observation(self):
        for action in ('stage-directory','verify-stage','preflight','deploy','verify-test-preparation'):
            journal.guard_test_preparation(self.payload(action))
        p=self.payload('observe');p.pop('preparation');journal.guard_test_preparation(p)

    def test_manifest_binding_and_conflict(self):
        p=self.payload('deploy');p['manifest']={'testPreparation':p.pop('preparation')}
        journal.guard_test_preparation(p)
        p['preparation']=dict(self.binding,gitCommit='b'*40)
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_prepared_resource_probes_require_exact_binding(self):
        for action in ('dependencies','prerequisite-resources','acceptance-check'):
            p=self.payload(action)
            journal.guard_test_preparation(p)
            p.pop('preparation')
            with self.subTest(action=action), self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_recovery_inspection_binds_original_deployment(self):
        self.reservation.update(status='deploying',deploymentJobId='JOB-dddddddddd');self.write()
        p=self.payload('inspect-release-recovery');p['originalJobId']='JOB-dddddddddd'
        journal.guard_test_preparation(p)
        p['originalJobId']='JOB-eeeeeeeeee'
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_resume_tail_requires_original_deployment(self):
        self.reservation.update(status='deploying',deploymentJobId='JOB-dddddddddd');self.write()
        p=self.payload('resume-test-deployment-tail');p['originalJobId']='JOB-dddddddddd'
        journal.guard_test_preparation(p)
        p['originalJobId']='JOB-eeeeeeeeee'
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_wrong_identity_is_rejected(self):
        for key,value in [('buildJobId','JOB-cccccccccc'),('gitCommit','b'*40),('releaseTag','2026-12-08-22-00-00')]:
            p=self.payload('stage-directory');p['preparation'][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_only_original_build_may_prepare(self):
        with self.assertRaises(ValueError):journal.guard_test_preparation(self.payload('prepare-test-build'))
        journal.guard_test_preparation(self.payload('prepare-test-build','JOB-aaaaaaaaaa'))

    def test_explicit_cancel_has_original_build_identity(self):
        p=self.payload('abort-test-preparation')
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)
        p['originalJobId']=self.binding['buildJobId'];journal.guard_test_preparation(p)

    def test_cancel_before_deployment_claim_requires_explicit_build_identity(self):
        p=self.payload('abort-test-preparation');p['originalJobId']='JOB-dddddddddd'
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)
        p['originalBuildJobId']='JOB-eeeeeeeeee'
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)
        p['originalBuildJobId']=self.binding['buildJobId']
        journal.guard_test_preparation(p)
        for owner_key in ('deploymentJobId','cancelledDeploymentJobId'):
            self.reservation[owner_key]='JOB-eeeeeeeeee';self.write()
            with self.subTest(owner_key=owner_key),self.assertRaises(ValueError):
                journal.guard_test_preparation(p)
            del self.reservation[owner_key]

    def test_failed_binding_cancel_requires_exact_deployment_owner(self):
        self.reservation.update(status='deploying',deploymentJobId='JOB-dddddddddd');self.write()
        p=self.payload('abort-test-preparation');p['originalJobId']='JOB-dddddddddd'
        journal.guard_test_preparation(p)
        p['originalJobId']=self.binding['buildJobId']
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_cancelled_binding_keeps_original_deployment_owner_for_abort_tail(self):
        self.reservation.update(status='recovery-required',cancelledDeploymentJobId='JOB-dddddddddd');self.write()
        p=self.payload('abort-test-preparation');p['originalJobId']='JOB-dddddddddd'
        journal.guard_test_preparation(p)
        p['originalJobId']=self.binding['buildJobId']
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_deployment_owner_and_recovery(self):
        self.reservation.update(status='deploying',deploymentJobId='JOB-dddddddddd');self.write()
        with self.assertRaises(ValueError):journal.guard_test_preparation(self.payload('deploy'))
        journal.guard_test_preparation(self.payload('deploy','JOB-dddddddddd'))
        p=self.payload('recover-release');p['originalJobId']='JOB-dddddddddd'
        journal.guard_test_preparation(p)
        p['originalJobId']='JOB-eeeeeeeeee'
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)
        p=self.payload('abort-test-preparation','JOB-aaaaaaaaaa')
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)

    def test_active_reservation_blocks_service_restart(self):
        for status in ('preparing','prepared','deploying','recovery-required'):
            self.reservation['status']=status;self.write()
            with self.subTest(status=status),self.assertRaisesRegex(ValueError,'preparation'):
                journal.require_no_test_preparation(self.root)

    def test_terminal_or_absent_reservation_allows_normal_operations(self):
        for status in ('released','aborted'):
            self.reservation['status']=status;self.write()
            journal.require_no_test_preparation(self.root)
            journal.guard_test_preparation(self.payload('artifact-auto-clean'))
        self.path.unlink();journal.require_no_test_preparation(self.root)

    def test_corrupt_unknown_oversized_and_hardlinked_reservation_fail_closed(self):
        for value in ('{', '{}', json.dumps(dict(self.reservation,status='unknown')), ' '*65537):
            self.path.write_text(value,encoding='utf-8')
            with self.assertRaises(ValueError):journal.require_no_test_preparation(self.root)
        self.write();os.link(self.path,self.root/'alias')
        with self.assertRaises(ValueError):journal.require_no_test_preparation(self.root)

    def test_nested_staging_cannot_escape_common_reservation(self):
        p=self.payload('maintenance');p['profile']['operationLockRoot']=str(self.root)
        p['profile']['stagingRoot']=str(self.root/'child')
        with self.assertRaises(ValueError):journal.guard_test_preparation(p)


if __name__ == '__main__':unittest.main()
