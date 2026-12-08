"""Read actual UI evidence for explicit review; never classify events automatically."""
import hashlib
import json
from pathlib import Path
import sys

env = sys.argv[1]
assert env in ('test', 'prod')
base = Path('C:/SpugHandoff/release/private/final-test-prod-20261208')
folder = base / 'pages-test' if env == 'test' else base / 'prod/events-attempt/pages-prod-acceptance'
raw = (folder / 'menu-page.private.json').read_bytes()
receipt = json.loads(raw)
print(json.dumps({'releaseTag': receipt['releaseTag'], 'status': receipt['status'],
                  'receiptSha256': hashlib.sha256(raw).hexdigest(),
                  'checks': receipt['checks'], 'error': receipt.get('error')}, ensure_ascii=False))
for index, event in enumerate(receipt['observations']):
    digest = hashlib.sha256(json.dumps(event, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
    print(json.dumps({'index': index, 'eventSha256': digest, 'event': event}, ensure_ascii=False))
