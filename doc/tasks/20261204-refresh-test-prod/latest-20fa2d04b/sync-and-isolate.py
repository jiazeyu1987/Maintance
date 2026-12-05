import json,hashlib,subprocess,os
from pathlib import Path
task=Path(__file__).parent;parent=task.parent
candidate='20fa2d04b75a66c4a6343313032a1438552a13d2'
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/latest-20fa2d04b')
source=(parent/'integrate-candidate.py').read_text('utf8').replace("candidate='aa59d211c5ae27f55cf4623a14f0510a24b35afe'","candidate='"+candidate+"'")
source=source.replace("validation='Exact merged commit matches tested candidate; unrelated files retain SHA256'","validation='Exact merged commit matches freshly verified remote; unrelated files retain SHA256. Candidate tests pending.'")
dest=task/'integrate-candidate.py'
with dest.open('x',encoding='utf8') as f:f.write(source)
print(json.dumps({'helper':str(dest),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
