import json,hashlib
from pathlib import Path
source=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/repaired-7e48ceecbf0a')
out=source/'prod';out.mkdir(exist_ok=True)
specs=[('scheduler-control.cjs','scheduler-control.cjs',[("environment!=='test'","environment!=='prod'")]),
 ('drain-poll.py','drain-poll.py',[("assert env == 'test'","assert env == 'prod'")]),
 ('pages-test/menu-page-check.cjs','pages-prod-acceptance/menu-page-check.cjs',[("http://172.30.30.58:8081","http://172.30.30.57:38084"),("environment:'test'","environment:'prod'")])]
pins=[]
for origin,target,replacements in specs:
 content=(source/origin).read_text('utf8')
 for a,b in replacements:
  assert content.count(a)==1,(origin,a)
  content=content.replace(a,b)
 dest=out/target;dest.parent.mkdir(exist_ok=True)
 with dest.open('x',encoding='utf8') as f:f.write(content)
 pins.append({'source':str(source/origin),'path':str(dest),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
Path(__file__).with_name('prod-helper-pins.json').write_text(json.dumps(pins,indent=2),encoding='utf8')
print(json.dumps({'prepared':len(pins),'scope':'prod only; acceptance through registered38084'}))
