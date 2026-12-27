import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import archive_exceptions as cases
import online_backup_preflight as check


class ArchiveExceptions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.node = shutil.which('node')
        self.assertTrue(self.node)
        self.facts = [record['fact'] for record in cases.registry().values()]

    def classify(self, facts=None, env='TEST58'):
        return cases.classify(env, self.facts if facts is None else facts, self.base, self.node)

    def test_exact_source_and_evidence(self):
        for env in ('TEST58','PROD57'):
            rows = self.classify(env=env)
            self.assertEqual([r['archiveId'] for r in rows], [15,16,18])
            self.assertEqual([r['status'] for r in rows], ['PENDING']*3)
            self.assertEqual(rows[0]['binding']['source'], env)
        self.assertEqual(self.classify([]), [])
        with self.assertRaises(ValueError):
            self.classify(env='ISOLATED59')
        with self.assertRaises(ValueError):
            self.classify(self.facts*2)
        for change in (dict(tenant=1), dict(identity='c'*64), dict(registration='DELETED'),
                       dict(test='0'), dict(workOrder=None), dict(seals=0), dict(events=4)):
            row = self.classify([dict(self.facts[0], **change)])[0]
            self.assertEqual(row['status'], 'CHANGED')
            self.assertNotIn('binding',row)
        self.assertEqual(self.classify([dict(self.facts[0],id=20)])[0]['status'],'BUSINESS')

    def test_rows_and_unrelated_archives(self):
        line = '\t'.join(['20','1','52','700','1'*64,'DELETED','sample','2026-12-25 09:00:00',
                          'NULL','2'*64,'0','1','1'])
        facts = cases.facts([line])
        self.assertIsNone(facts[0]['workOrder'])
        self.assertEqual(self.classify(facts)[0]['status'],'BUSINESS')
        self.assertNotIn('sample', json.dumps(facts))
        self.assertNotIn('1'*64, json.dumps(facts))

    def test_bound_decision(self):
        binding = self.classify()[0]['binding']
        name = 'TEST58-EDHR-20260528-015'
        doc = dict(binding=binding, reviewer='test-only', ticket='test-only-01',
                   reviewedAt=int(time.time()), decision='HISTORICAL_TEST')
        def sign(data):
            subprocess.run([self.node,'-e',"""
const fs=require('node:fs'), c=require('node:crypto')
const k=c.generateKeyPairSync('ed25519'), raw=fs.readFileSync(0)
fs.writeFileSync('authority.spki',k.publicKey.export({type:'spki',format:'der'}))
fs.writeFileSync(process.argv[1]+'.json',raw)
fs.writeFileSync(process.argv[1]+'.sig',c.sign(null,raw,k.privateKey))
""", name], input=json.dumps(data).encode(), cwd=self.base, check=True)
        sign(doc)
        self.assertEqual(self.classify()[0]['status'],'HISTORICAL_TEST')
        self.assertEqual(self.classify(env='PROD57')[0]['status'],'PENDING')
        self.assertEqual(self.classify([dict(self.facts[0],tenant=1)])[0]['status'],'CHANGED')
        source = dict(unregisteredClients=0,unregisteredBuckets=0,unversioned=0,nonInnoDB=0,
                      transactions=0,references=dict(missing=0,unmatchedSizes=0), protected=dict(unprotected=0),
                      documents=dict(batch=dict(total=12,verified=9,missingRegistration=3),
                                     copies=dict(total=9,verified=9)),archiveFacts=self.facts)
        result = check.report(source,dict(targetExists=False),self.base,self.node)
        self.assertIn('BATCH_ARCHIVE',result['blockers'])
        self.assertEqual(result['archiveReview'][0]['status'],'HISTORICAL_TEST')
        self.assertFalse(result['recoveryPointIssued'])
        self.assertEqual(result['source']['documents']['batch']['missingRegistration'],3)
        self.assertNotIn('archiveFacts',result['source'])
        with self.assertRaises(ValueError):
            check.report(dict(source,archiveFacts=[]),dict(targetExists=False),self.base,self.node)
        sign(dict(doc, decision='REJECTED'))
        self.assertEqual(self.classify()[0]['status'],'REJECTED')
        for change in (dict(binding=dict(binding,source='PROD57')),dict(decision='IGNORE'),
                       dict(reviewer=''),dict(reviewedAt=1),dict(reviewedAt=int(time.time())+600)):
            sign(dict(doc,**change))
            self.assertEqual(self.classify()[0]['status'],'INVALID')
        sign(doc)
        (self.base/(name+'.json')).write_bytes(b'{}')
        self.assertEqual(self.classify()[0]['status'],'INVALID')
        (self.base/(name+'.sig')).unlink()
        self.assertEqual(self.classify()[0]['status'],'INVALID')
