"""Summarize real candidate reports, preserving the original private logs."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

task = Path(__file__).resolve().parent
private = Path('C:/SpugHandoff/release/private/repaired-test-prod-20261207')
app = Path('C:/SpugHandoff/release/app-repaired-1207')
candidate = json.loads((task / 'candidate-pin.json').read_text(encoding='utf-8'))['commit']
front = json.loads((task / 'frontend-result.json').read_text(encoding='utf-8'))
raw = (private / 'frontend.log').read_bytes()
assert hashlib.sha256(raw).hexdigest() == front['logSha256']
blocks = re.findall(r'^not ok .*?(?=^# Subtest:|^ok \d|^not ok |^1\.\.|\Z)', raw.decode('utf-8'), re.M | re.S)
failures = []
for block in blocks:
    failures.append({'name': block.splitlines()[0], 'details': block})
report = {'commit': candidate, 'logSha256': front['logSha256'], 'summary': front['summary'], 'failures': failures}
(task / 'frontend-failures.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'frontendFailureCount': len(failures), 'summary': front['summary']}))
backend_path = task / 'backend-result.json'
if backend_path.exists():
    back = json.loads(backend_path.read_text(encoding='utf-8'))
    entries = []
    for item in back['tests']:
        if not (item['errors'] or item['failures']):
            continue
        matches = list((app / 'IntRuoyiBackend').glob('**/target/surefire-reports/TEST-*.' + item['name'] + '.xml'))
        assert len(matches) == 1
        xml = ET.parse(matches[0]).getroot()
        for case in xml.findall('testcase'):
            for error in list(case.findall('error')) + list(case.findall('failure')):
                entries.append({'class': item['name'], 'name': case.attrib['name'], 'kind': error.tag, 'message': error.attrib.get('message'), 'details': error.text})
    out = {'commit': candidate, 'logSha256': back['logSha256'], 'totals': {key: sum(item[key] for item in back['tests']) for key in ('tests', 'errors', 'failures', 'skipped')}, 'failures': entries}
    (task / 'backend-failures.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'backend': out['totals'], 'failingCases': [{'class': x['class'], 'name': x['name']} for x in entries]}))
