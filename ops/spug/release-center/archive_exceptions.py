"""Evidence for missing sealed PDFs. Classifications never authorize recovery."""
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

# Include ALL missing registrations, even when business or tenant joins fail.
# The historical tenant tombstone is part of the identity, not a cause of loss.
SQL = """SELECT a.id,a.tenant_id,a.execution_id,a.file_size,LOWER(a.sha256),
 IF(f.id IS NULL,'MISSING','DELETED'),a.archive_code,a.sealed_at,
 e.work_order_id,
 SHA2(JSON_ARRAY(a.archive_version,a.artifact_type,a.archive_valid_status,a.file_id,
  t.name,t.deleted+0,e.execution_code,e.batch_code,e.work_order_code,e.deleted+0,
  w.code,w.name,w.batch_code,w.product_id,w.deleted+0,i.code,i.name,i.deleted+0),256),
 IF(HEX(t.name)='E6B58BE8AF95E7A79FE688B7' AND t.deleted=1
    AND a.artifact_type='PDF' AND a.archive_valid_status='VALID'
    AND e.deleted=0 AND w.deleted=0 AND i.deleted=0 AND BINARY e.batch_code=BINARY w.batch_code
    AND BINARY e.work_order_code=BINARY w.code AND w.name LIKE '%E2E Work Order%APPROVE flow%'
    AND i.name LIKE 'eDHR Test Item %' AND w.batch_code LIKE '%-E2E-APPROVE-STORAGE%',1,0),
 (SELECT COUNT(*) FROM `ruoyi-vue-pro`.mes_pro_batch_record_execution_archive_event x
    WHERE x.archive_id=a.id AND x.tenant_id=a.tenant_id AND x.deleted=0),
 (SELECT COUNT(*) FROM `ruoyi-vue-pro`.mes_pro_batch_record_execution_archive_event x
    WHERE x.archive_id=a.id AND x.tenant_id=a.tenant_id AND x.deleted=0 AND x.event_type='ARCHIVE_SEAL')
 FROM `ruoyi-vue-pro`.mes_pro_batch_record_execution_archive a
 LEFT JOIN `ruoyi-vue-pro`.infra_file f ON f.id=a.file_id
 LEFT JOIN `ruoyi-vue-pro`.system_tenant t ON t.id=a.tenant_id
 LEFT JOIN `ruoyi-vue-pro`.mes_pro_batch_record_execution e ON e.id=a.execution_id AND e.tenant_id=a.tenant_id
 LEFT JOIN `ruoyi-vue-pro`.mes_pro_work_order w ON w.id=e.work_order_id AND w.tenant_id=a.tenant_id
 LEFT JOIN `ruoyi-vue-pro`.mes_md_item i ON i.id=w.product_id AND i.tenant_id=a.tenant_id
 WHERE a.deleted=0 AND a.archive_status='SEALED' AND (f.id IS NULL OR f.deleted<>0)
 ORDER BY a.id"""


def facts(lines):
    result = []
    for line in lines:
        (idx, tenant, execution, size, _, state, _, sealed, order, _,
         test, events, seals) = line.split('\t')
        result.append(dict(id=int(idx), tenant=int(tenant), execution=int(execution),
                           workOrder=None if order == 'NULL' else int(order), sealed=sealed,
                           events=int(events), seals=int(seals), test=test, registration=state,
                           bytes=int(size), identity=hashlib.sha256(line.encode()).hexdigest()))
    return result


def unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError('DUPLICATE_FIELD')
    return dict(pairs)


def registry():
    path = Path(__file__).with_name('archive-exceptions.json')
    records = json.loads(path.read_text('utf-8'), object_pairs_hook=unique)
    result = {}
    names = set()
    for item in records:
        fact = item['fact']
        name = item['caseId']
        if not (set(item) == {'caseId','fact','evidence','observedOn','category','cause','disposition'}
                and re.fullmatch(r'EDHR-[0-9]{8}-[0-9]{3,}', name) and name not in names
                and item['category'] == 'HISTORICAL_TEST_CANDIDATE' and item['cause'] == 'UNKNOWN'
                and item['disposition'] == 'KEEP_AND_INVESTIGATE'
                and set(item['evidence']) <= {'TEST58','PROD57'} and item['evidence']
                and all(item['evidence'].values()) and fact['id'] not in result
                and fact['test'] == '1' and fact['seals'] == 1 and fact['registration'] == 'MISSING'
                and re.fullmatch('[a-f0-9]{64}', fact['identity'])):
            raise ValueError('ARCHIVE_REGISTER')
        result[fact['id']] = item
        names.add(name)
    return result


def decision(base, node, binding):
    from online_review import _VERIFY, encode, sha
    stem = binding['source'] + '-' + binding['caseId']
    files = [base / name for name in ('authority.spki', stem+'.json', stem+'.sig')]
    if not any(os.path.lexists(f) for f in files[1:]):
        return dict(status='PENDING')
    invalid = dict(status='INVALID')
    for f, limit in zip(files, (44, 16384, 64)):
        if not (f.is_file() and f.resolve() == f.absolute() and f.stat().st_nlink == 1
                and 0 < f.stat().st_size <= limit):
            return invalid
    key, raw, sig = [f.read_bytes() for f in files]
    args = [base64.b64encode(b).decode() for b in (key,raw,sig)]
    check = subprocess.run([node,'-e',_VERIFY], input=encode(args), capture_output=True, timeout=10)
    if check.returncode:
        return invalid
    try:
        doc = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    except ValueError:
        return invalid
    observed = datetime.fromisoformat(binding['observedOn'] + 'T00:00:00+08:00')
    if not (isinstance(doc,dict) and set(doc) == {'binding','decision','reviewer','ticket','reviewedAt'}
            and encode(doc['binding']) == encode(binding)
            and doc['decision'] in ('HISTORICAL_TEST','REJECTED')
            and all(isinstance(doc[k],str) and re.fullmatch('[A-Za-z0-9_.-]{1,96}',doc[k])
                    for k in ('reviewer','ticket'))
            and type(doc['reviewedAt']) is int and observed.timestamp() <= doc['reviewedAt'] <= time.time()):
        return invalid
    return dict(status=doc['decision'], ticket=doc['ticket'], reviewer=doc['reviewer'],
                reviewedAt=doc['reviewedAt'], reportSha256=sha(raw), authoritySha256=sha(key))


def classify(source, observed, base, node):
    if source not in ('TEST58','PROD57') or len({f['id'] for f in observed}) != len(observed):
        raise ValueError('ARCHIVE_SCOPE')
    records = registry()
    results = []
    for fact in observed:
        row = dict(archiveId=fact['id'], status='BUSINESS')
        item = records.get(fact['id'])
        if item and source in item['evidence']:
            row.update(caseId=item['caseId'], status='CHANGED')
            if json.dumps(fact,sort_keys=True) == json.dumps(item['fact'],sort_keys=True):
                binding = dict(item, source=source, evidence=item['evidence'][source])
                row.update(binding=binding, **decision(base,node,binding))
        results.append(row)
    return results
