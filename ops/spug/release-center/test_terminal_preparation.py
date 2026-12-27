"""Proofs required when the last reservation predates a failed preparation."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from intruoyi_runtime import RuntimeBlocked, sha
import operation_journal as journal
import test_preparation_agent as agent


class TerminalPreparation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name).resolve()
        self.profile = dict(environment='test', stagingRoot=str(root), operationLockRoot=str(root), host='test')
        self.current = dict(self.profile, onlineWindowScope='app', onlineCheckpointCommits=['v1'])
        self.binding = dict(version='TestBuildPreparation/v1', buildJobId='JOB-aaaaaaaaaa',
                            releaseTag='2026-12-08-00-00-00', gitCommit='a'*40)
        old = dict(self.binding, buildJobId='JOB-bbbbbbbbbb', releaseTag='2026-12-07-00-00-00')
        self.folder = root/'.test-build-preparations'/old['buildJobId']/old['releaseTag']
        self.folder.mkdir(parents=True)
        self.last = dict(schemaVersion='TestBuildPreparationReservation/v1', status='released',
                         preparation=old, recordRoot=str(self.folder), releasedAt='2026-12-07T00:00:00Z',
                         deploymentJobId='JOB-cccccccccc', profileSha256=agent.profile_digest(self.profile))
        agent.save(self.profile, self.last)
        op, job = 'OP-'+'a'*20, self.binding['buildJobId']
        self.payload = dict(preparation=self.binding, originalJobId=job, originalBuildJobId=job,
                            preparationOperationId=op, workflowJobId='JOB-dddddddddd')
        self.operation = journal.location(self.current, op)
        self.operation.parent.mkdir()
        self.record = dict(operationId=op, jobId=job, action='prepare-test-build', status='failed',
                           startedAt='2099-01-01T00:00:00.123456+00:00', finishedAt='2099-01-01T00:01:00+00:00',
                           pid=os.getpid(), processStart='different', errorType='RuntimeBlocked',
                           binding=sha(dict(profile=self.current, action='prepare-test-build', operationId=op,
                                            workflowJobId=job, preparation=self.binding)))
        journal.write(self.operation, self.record)

    def test_only_terminal_history_can_be_archived(self):
        with self.assertRaises(RuntimeBlocked):
            agent.load(self.current, self.last['preparation'])
        self.assertEqual(agent.terminal_history(self.current), (self.last, self.folder))
        for change in [dict(status='preparing'), dict(recordRoot=str(self.root)), dict(profileSha256='0'*64)]:
            agent.save(self.profile, dict(self.last, **change))
            with self.assertRaises(RuntimeBlocked):
                agent.terminal_history(self.current)

    def test_failed_before_reservation_is_verified_without_changing_history(self):
        self.assertEqual(agent.verify_unstarted(self.current, self.payload), self.last['preparation'])
        self.assertEqual(journal.read_test_preparation(self.root), self.last)
        self.assertFalse((self.folder/'reservation-final.private.json').exists())

    def test_unverified_or_later_activity_is_rejected(self):
        for change in [dict(status='running'), dict(status='succeeded'), dict(binding='f'*64),
                       dict(action='deploy'), dict(startedAt='2000-01-01T00:00:00.000001+00:00')]:
            journal.write(self.operation, dict(self.record, **change))
            with self.assertRaises(RuntimeBlocked):
                agent.verify_unstarted(self.current, self.payload)
        journal.write(self.operation, self.record)
        with self.assertRaises(RuntimeBlocked):
            agent.verify_unstarted(dict(self.current, host='other'), self.payload)
        (self.folder.parent.parent/self.binding['buildJobId']).mkdir()
        with self.assertRaises(RuntimeBlocked):
            agent.verify_unstarted(self.current, self.payload)
