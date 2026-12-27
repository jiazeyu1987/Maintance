"""Disposable real MinIO pair on Docker Desktop, only loopback random ports."""
from pathlib import Path
import contextlib
import os
import secrets
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'backup_engine'/'online'))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'backup_engine'/'formal'))
from verify_isolated_window import docker, MINIO, until
from formal_s3_export import IsolatedRestoreS3
import online_replica as ar


@contextlib.contextmanager
def isolated():
    if os.getenv('DOCKER_HOST') or os.getenv('DOCKER_CONTEXT') or docker('context','show')!='desktop-linux':
        raise ValueError('Local Docker required')
    user, password = secrets.token_hex(12),secrets.token_hex(22)
    name = 'archive-lab-'+secrets.token_hex(10)
    cid = docker('run','-d','--pull=never','--name',name,'--label','test.archive='+name,
                 '--publish','127.0.0.1::9000','--tmpfs','/data:rw,size=128m',
                 '-e','MINIO_ROOT_USER','-e','MINIO_ROOT_PASSWORD','-e','MINIO_BROWSER=off',
                 MINIO,'server','/data',env=dict(os.environ,MINIO_ROOT_USER=user,MINIO_ROOT_PASSWORD=password))
    try:
        endpoint = 'http://'+docker('port',cid,'9000/tcp')
        if not endpoint.startswith('http://127.0.0.1:'):
            raise ValueError('Lab exposure')
        until(lambda:docker('exec',cid,'sh','-ec',
              'if curl -sf http://127.0.0.1:9000/minio/health/ready; then echo up; fi').endswith('up'))
        docker('exec',cid,'sh','-ec','export MC_HOST_lab="http://$MINIO_ROOT_USER:$MINIO_ROOT_PASSWORD@127.0.0.1:9000"; mc mb --with-lock lab/'+ar.BUCKET)
        yield IsolatedRestoreS3(endpoint,user,password,approved_endpoint=endpoint)
    finally:
        import json
        record = json.loads(docker('inspect',cid))[0]
        if record['Id']!=cid or record['Config']['Labels']['test.archive']!=name or record['Image']!=MINIO or any(
                m['Type']!='tmpfs' for m in record['Mounts']):
            raise ValueError('Ownership changed')
        docker('rm','-f',cid)


class TestCopy(unittest.TestCase):
    def test_copy_and_compare(self):
        with isolated() as src, isolated() as dst, tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            file = folder/'original'
            for key,raw in [('k + 1.txt',b'v1'),('k + 1.txt',b'v2'),('doc.pdf',b'pdf-test')]:
                file.write_bytes(raw)
                meta = {'content-type':'application/octet-stream','x-amz-object-lock-mode':'COMPLIANCE',
                        'x-amz-object-lock-legal-hold':'ON','x-amz-object-lock-retain-until-date':
                        (ar.now()+ar.dt.timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ')}
                src.put_version(ar.BUCKET,key,file,meta,len(raw),ar.sha(raw))
                time.sleep(.04)
            rows, fingerprint = ar.collect(src)
            self.assertEqual(len(rows),3)
            mapping=ar.put_all(dst,rows,folder)
            self.assertEqual(ar.verify(dst,rows,mapping),3)
            self.assertEqual(ar.collect(src)[1],fingerprint)
            with self.assertRaisesRegex(ValueError,'OCCUPIED'):
                ar.put_all(dst,rows,folder)
            with self.assertRaisesRegex(ValueError,'VERSION_ORDER'):
                ar.verify(dst,rows,mapping[::-1])
            mapping[0]['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'REPLICA_HASH'):
                ar.verify(dst,rows,mapping)
