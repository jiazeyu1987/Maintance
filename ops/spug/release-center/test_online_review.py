import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

import online_review as review


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.tag='2026-12-25-02-33-39'
        self.job='JOB-1234567890'
        self.payload=dict(applicationId='intruoyi',target='test',releaseTag=self.tag,
                          backupKind='FULL',captureJobId=self.job,requestId='f'*32)
        self.receipt=dict(job=self.job,state='UNSEALED',releaseTag=self.tag,backupKind='FULL',
                          recoveryPointIssued=False,fileCount=7,verifiedFiles=7,objects={'inventorySha256':'0'*64},
                          **{k:'a'*64 for k in review.DIGESTS})
        self.row=dict(id=self.job,action='online-acquire',releaseTag=self.tag,target='test',
                      status='succeeded',result=self.receipt)

    def test_binding(self):
        check=lambda p:review.validate(p,self.tag,[self.row])
        self.assertEqual(check(self.payload),self.receipt)
        for change in [dict(target='prod'),dict(host='x'),dict(backupKind='INCREMENTAL'),
                       dict(captureJobId='JOB-abcdef1234'),dict(signatureVerified=True)]:
            with self.assertRaises(ValueError):
                check(dict(self.payload,**change))
        for change in [dict(indexSha256='x'),dict(recoveryPointIssued=True),dict(verifiedFiles=6),
                       dict(job='JOB-abcdef1234'),dict(state='COMPLETE')]:
            with self.assertRaises(ValueError):
                review.validate(self.payload,self.tag,[dict(self.row,result=dict(self.receipt,**change))])
        for k in review.DIGESTS:
            with self.assertRaises(ValueError):
                review.check_receipt(self.receipt,dict(self.receipt,**{k:'b'*64}))

    def test_routes(self):
        import online_acquisition as ac
        source=dict(environment='test',host='172.30.30.58',stagingRoot=str(ac.BASE))
        target=dict(environment='backup',host='172.30.30.59',
                    stagingRoot=str(ac.ROOT/'intruoyi-release-workflow/backup/packages'))
        for host,other,action in [(source,target,review.SOURCE),(target,source,review.DEST)]:
            ac.check_route(host,action)
            with self.assertRaises(ValueError):
                ac.check_route(other,action)

    def test_metadata(self):
        src=review.metadata(['1\tMISSING\t124\t'+'d'*64+'\t2','2\tDELETED\t13\t'+'c'*64+'\t0'],
                            ['3\t'+'e'*64+'\t'+'b'*64+'\tHMAC_SHA256'],
                            ['6\t'+'a'*64+'\t151'])
        self.assertEqual(src['signatureCount'],1)
        self.assertNotIn('b'*64,json.dumps(src))
        self.assertEqual(src['missing'][1]['state'],'DELETED')
        self.assertEqual(src['waves'][0]['fileId'],6)
        with self.assertRaises(ValueError):
            review.metadata([],[],[])
        with self.assertRaises(ValueError):
            review.metadata([],['3\tNULL\tNULL\tNULL'],[])

    def test_tar_content_comparison(self):
        import io
        import tarfile
        raw=b'not a WAV'
        key=review.sha(raw)
        data=review.encode(dict(bucket='yudao',isLatest=True,key='showroom/x.wav',size=len(raw),
                                sha256=key,kind='version'))
        src=dict(signatureLinks=[],missing=[dict(archiveId=3,sha256=key,expectedBytes=len(raw))],
                 waves=[dict(pathDigest=review.sha(b'showroom/x.wav'),fileId=123,size=100)])
        cap=dict(objects=dict(inventorySha256=review.sha(data),versionCount=1))
        with tempfile.TemporaryFile() as buf:
            with tarfile.open(fileobj=buf,mode='w') as tar:
                for name,content in [('media/versions.jsonl',data),
                                     ('media/objects/sha256/'+key[:2]+'/'+key+'.bin',raw)]:
                    m=tarfile.TarInfo(name)
                    m.size=len(content)
                    tar.addfile(m,io.BytesIO(content))
            buf.seek(0)
            with tarfile.open(fileobj=buf) as tar:
                result=review.compare(tar,src,cap)
                self.assertEqual(result['missing'][0]['matches'],1)
                self.assertNotIn(key,json.dumps(result))
                self.assertEqual(result['waveIssues'][0]['status'],'NOT_WAVE')
                cap['objects']['inventorySha256']='0'*64
                with self.assertRaises(ValueError):
                    review.compare(tar,src,cap)

    def test_matching_length_still_checks_headers_and_signature_files(self):
        import io
        import tarfile
        raw=b'RIFF'+(90).to_bytes(4,'little')+b'WAVE'
        key=review.sha(raw)
        path='showroom/narration/x.wav'
        pid=review.sha(path.encode())
        rows=[dict(bucket='yudao',isLatest=True,key=name,size=len(raw),sha256=key,kind='version')
              for name in (path,'showroom/y.wav','showroom/old.wav','other.wav')]
        rows[2]['isLatest']=False
        data=b'\n'.join(review.encode(r) for r in rows)
        cap=dict(objects=dict(inventorySha256=review.sha(data),versionCount=len(rows)))
        link=[pid,key,str(len(raw)),'28']
        line='\t'.join(['1']+link*3+['1','1','SHA-256','SHA256'])
        links=review.signature_links([line],['1\tmetadata'])
        src=dict(missing=[],waves=[dict(pathDigest=pid,fileId=1,size=len(raw))],signatureLinks=links)
        with self.assertRaises(ValueError):
            review.signature_links([line,line],['1\tmetadata'])
        with self.assertRaises(ValueError):
            review.signature_links([line],['2\tmetadata'])
        with io.BytesIO() as buf:
            with tarfile.open(fileobj=buf,mode='w') as tar:
                for name,content in [('media/versions.jsonl',data),
                                     ('media/objects/sha256/'+key[:2]+'/'+key+'.bin',raw)]:
                    m=tarfile.TarInfo(name)
                    m.size=len(content)
                    tar.addfile(m,io.BytesIO(content))
            buf.seek(0)
            with tarfile.open(fileobj=buf) as tar:
                result=review.compare(tar,src,cap)
                self.assertEqual(result['waveIssues'],[])
                self.assertEqual(result['waveInventory'],dict(total=2,unregistered=1,invalid=2,
                                 consistent=0,notWave=0,registeredInvalid=1,headerLonger=2))
                self.assertEqual(result['signatureFiles'],dict(signatures=1,source=1,image=1,copy=1,complete=1))
                self.assertNotIn(key,json.dumps(result))
                for index in (2,3,4,13,14,15,16):
                    parts=line.split('\t')
                    parts[index]='0'
                    src['signatureLinks']=review.signature_links(['\t'.join(parts)],['1\tmetadata'])
                    self.assertEqual(review.compare(tar,src,cap)['signatureFiles']['complete'],0)
                src['signatureLinks']=[]
                buf.seek(tar.getmembers()[-1].offset_data)
                buf.write(b'X')
                with self.assertRaisesRegex(ValueError,'REVIEW_OBJECT_HASH'):
                    review.compare(tar,src,cap)

    def test_wave_container(self):
        import struct
        fmt=struct.pack('<4sIHHIIHH',b'fmt ',16,1,1,8000,16000,2,16)
        raw=b'RIFF'+struct.pack('<I',36)+b'WAVE'+fmt+b'data'+struct.pack('<I',0)
        self.assertEqual(review.wave_status(raw),'CONSISTENT')
        self.assertEqual(review.wave_status(raw[:-1]),'INVALID')
        self.assertEqual(review.wave_status(b'other'),'NOT_WAVE')

    def test_custodian_proof(self):
        node=shutil.which('node')
        self.assertTrue(node)
        now=int(time.time())
        request={'captureJobId':self.job,'collectionSha256':'d'*64,'signatureCount':9}
        report=dict(binding=request,owner='test-only',custodyRef='lab-01',verificationRef='lab-02',
                    issuedAt=now-60,expiresAt=now+600,isolated=True,independent=True,verified=9)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            self.assertEqual(review.attestation(base,node,request,now)['state'],'ABSENT')
            def sign(data):
                subprocess.run([node,'-e',"""
const c=require('node:crypto'),fs=require('node:fs')
const k=c.generateKeyPairSync('ed25519')
const raw=fs.readFileSync(0)
fs.writeFileSync('authority.spki',k.publicKey.export({type:'spki',format:'der'}))
fs.writeFileSync('JOB-1234567890.json',raw)
fs.writeFileSync('JOB-1234567890.sig',c.sign(null,raw,k.privateKey))
"""],input=json.dumps(data).encode(),cwd=d,check=True)
            sign(report)
            self.assertEqual(review.attestation(base,node,request,now)['state'],'SIGNED')
            for wrong in [dict(request,signatureCount=8),dict(request,collectionSha256='c'*64)]:
                with self.assertRaises(ValueError):
                    review.attestation(base,node,wrong,now)
            with self.assertRaises(ValueError):
                review.attestation(base,node,request,now+600)
            for change in [dict(verified=8),dict(independent=False),dict(isolated=False),dict(owner='')]:
                sign(dict(report,**change))
                with self.assertRaises(ValueError):
                    review.attestation(base,node,request,now)
            sign(report)
            (base/(self.job+'.json')).write_bytes(b'{}')
            with self.assertRaises(ValueError):
                review.attestation(base,node,request,now)
