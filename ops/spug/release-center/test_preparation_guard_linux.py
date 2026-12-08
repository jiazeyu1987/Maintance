"""Linux-only real journal/process/descriptor integration; run in local container."""
import json
import subprocess
import sys
import unittest

import operation_journal as journal
from test_preparation_guard import PreparationGuard


class LinuxPreparationGuard(PreparationGuard):
    def test_common_lock_then_durable_reservation_after_worker_death(self):
        child = subprocess.Popen([sys.executable,'-B','-c',
            'import fcntl,sys,time;f=open(sys.argv[1],"a");'
            'fcntl.flock(f,fcntl.LOCK_EX);print("locked",flush=True);time.sleep(30)',
            str(self.root/'runtime-operation.lock')],stdout=subprocess.PIPE,text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(),'locked')
            payload = self.payload('maintenance')
            payload.update(operationId='OP-'+'a'*20)
            with self.assertRaises(BlockingIOError):
                journal.execute(payload,lambda p:self.fail('Dispatch must not run'))
        finally:
            child.terminate();child.wait(timeout=10);child.stdout.close()
        # flock is now released, but the persisted owner still blocks mutation.
        with self.assertRaisesRegex(ValueError,'preparation'):
            journal.execute(payload,lambda p:self.fail('Dispatch must not run'))
        self.assertFalse(journal.location(payload['profile'],payload['operationId']).exists())

    def test_journalled_read_and_exact_owner_stage_leave_original_reservation(self):
        raw=self.path.read_bytes()
        payload=self.payload('stage-directory');payload['operationId']='OP-'+'b'*20
        result=journal.execute(payload,lambda p:dict(validated=True))
        self.assertEqual(result,dict(validated=True))
        self.assertEqual(self.path.read_bytes(),raw)
        receipt=journal.inspect(payload['profile'],payload['operationId'],payload['workflowJobId'])
        self.assertEqual(receipt['status'],'succeeded')

    def test_symlink_reservation_rejected(self):
        source=self.root/'reservation';self.path.rename(source);self.path.symlink_to(source)
        with self.assertRaisesRegex(ValueError,'Unsafe'):
            journal.require_no_test_preparation(self.root)


if __name__ == '__main__':unittest.main()
