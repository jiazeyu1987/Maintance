"""The existing precheck API accepts retryOf only for backup; deployment accepts test retryOf."""
import json,hashlib
from pathlib import Path
task=Path(__file__).resolve().parent;base=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206/test-retry1')
p=base/'test-actions.py';s=p.read_text('utf8')
assert "retryOf='JOB-fc02653259', requestId=" in s
s=s.replace("retryOf='JOB-fc02653259', requestId=",'requestId=')
s=s.replace("payload['operation'] = 'publish-test'", "payload['operation'] = 'publish-test'\n        payload['requestId'] += '-corrected'\n    else:\n        payload['retryOf'] = 'JOB-fc02653259'\n    receipt_name = 'check-prerequisites-corrected' if mode == 'check-prerequisites' else mode")
s=s.replace("(out/'check-prerequisites-submission.json')","(out/'check-prerequisites-corrected-submission.json')")
s=s.replace("(mode + '-intent.json')","(receipt_name + '-intent.json')").replace("(mode + '-submission.json')","(receipt_name + '-submission.json')")
compile(s,str(p),'exec');p.write_text(s,encoding='utf8')
(task/'corrected-precheck-helper.json').write_text(json.dumps(dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),reason='Separate existing precheck API parameters from deployment retry binding; retain failed precheck receipts'),indent=2),encoding='utf8')
