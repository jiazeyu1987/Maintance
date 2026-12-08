"""Explicit local Docker integration; no published ports or external data."""
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
import uuid

from intruoyi_runtime import capture_sql_snapshot, restore_sql_snapshot


class FencedMySQLCapture(unittest.TestCase):
    def test_root_writes_refused_but_complete_capture_and_restore_work(self):
        name='codex-test-preparation-'+uuid.uuid4().hex[:12]
        label='codex.task=20261207-parallel-test-preparation'
        def run(args,**kwargs):
            return subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=kwargs.pop('timeout',120),**kwargs)
        image=run(['docker','image','inspect','mysql:8.0.39','--format','{{.Id}}'])
        self.assertEqual(image.returncode,0,image.stderr.decode(errors='replace'))
        image_id=image.stdout.decode().strip()
        start=run(['docker','run','-d','--name',name,'--label',label,'--network','none',
                   '--tmpfs','/var/lib/mysql:rw','-e','MYSQL_ALLOW_EMPTY_PASSWORD=yes',image_id,'--skip-log-bin'])
        self.assertEqual(start.returncode,0,start.stderr.decode(errors='replace'))
        container=start.stdout.decode().strip()
        def sql(query,check=True):
            p=run(['docker','exec','-i',container,'mysql','-uroot','--batch','--skip-column-names'],input=query.encode())
            if check:self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
            return p
        try:
            deadline=time.monotonic()+100
            while time.monotonic()<deadline:
                command=run(['docker','exec',container,'cat','/proc/1/comm'])
                if command.returncode==0 and command.stdout.strip()==b'mysqld' and sql('SELECT 1;',False).returncode==0:break
                time.sleep(1)
            else:self.fail('MySQL final PID1 did not become ready')
            sql('CREATE DATABASE preparation_contract; USE preparation_contract; CREATE TABLE proof(id INT PRIMARY KEY, data VARBINARY(20)); INSERT INTO proof VALUES(1,0x00FF4142);')
            before=sql('CHECKSUM TABLE preparation_contract.proof EXTENDED;').stdout
            sql('SET GLOBAL super_read_only=ON;')
            self.assertEqual(sql('SELECT @@global.read_only,@@global.super_read_only;').stdout.strip(),b'1\t1')
            rejected=sql('INSERT INTO preparation_contract.proof VALUES(2,0x43);',False)
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn(b'1290',rejected.stderr)
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'recovery.sql.gz'
                proof=capture_sql_snapshot(['docker','exec',container,'mysqldump','-uroot','--single-transaction',
                    '--routines','--events','--triggers','--hex-blob','--set-gtid-purged=OFF','preparation_contract'],path)
                self.assertGreater(proof['uncompressedBytes'],0)
                self.assertEqual(sql('CHECKSUM TABLE preparation_contract.proof EXTENDED;').stdout,before)
                sql('SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF; DROP TABLE preparation_contract.proof;')
                restore_sql_snapshot(path,['docker','exec','-i',container,'mysql','-uroot','preparation_contract'])
                self.assertEqual(sql('CHECKSUM TABLE preparation_contract.proof EXTENDED;').stdout,before)
                self.assertEqual(sql('SELECT HEX(data) FROM preparation_contract.proof;').stdout.strip(),b'00FF4142')
            print('Local isolated MySQL: fenced write rejected; actual gzip dump/restore and table checksum passed; container='+container)
        finally:
            identity=run(['docker','inspect',container])
            self.assertEqual(identity.returncode,0)
            info=json.loads(identity.stdout)[0]
            self.assertEqual(info['Name'],'/'+name)
            self.assertEqual(info['Config']['Labels']['codex.task'],'20261207-parallel-test-preparation')
            stopped=run(['docker','stop','--time','30',container]);self.assertEqual(stopped.returncode,0)
            removed=run(['docker','rm','-v',container]);self.assertEqual(removed.returncode,0)
            self.assertNotEqual(run(['docker','inspect',container]).returncode,0)


if __name__=='__main__':unittest.main()
