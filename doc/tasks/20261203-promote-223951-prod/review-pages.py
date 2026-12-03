import hashlib,json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
stage=sys.argv[1]
assert stage in ('maintenance','public')
folder=root/('pages-prod-maintenance' if stage=='maintenance' else 'pages-prod')
for name,count in [('menu-page',9),('print-page',4)]:
 p=folder/(name+'.private.json');v=json.loads(p.read_bytes())
 assert not v.get('error') and len(v['checks'])==count and all(c['status']=='PASS' for c in v['checks'])
 assert v['releaseTag']=='2026-12-02-22-39-51'
 assert v['checks'][-1]['sourceCommit']=='82e01988789eadbbcf567637fcbb77ee17246f81'
 events=v['observations'];reviews=[]
 assert len(events)==(10 if name=='menu-page' else (7 if stage=='maintenance' else 5))
 for i,e in enumerate(events):
  url=e.get('path',e.get('location',{}).get('url',''))
  if url.startswith('https://hm.baidu.com/hm.js'):
   assert e['kind'] in ('console','requestfailed')
   note='External analytics failure; not needed for authenticated page operations.'
  elif '/user/avatar/20251220/blob_1766215463801.jpg' in url:
   assert e['kind'] in ('http','console')
   note='External cosmetic avatar 502; actual authenticated identity independently verified.'
  elif url.endswith('/admin-api/workbench/context') or url.endswith('/admin-api/dcc/electronic-signature-authorizations/my-image/initialize-default'):
   assert e['kind'] in ('interception','requestfailed','console')
   if e['kind']=='interception':assert e['method']=='POST' and e['reason']=='predeclared read-only boundary'
   else:assert 'ERR_BLOCKED_BY_CLIENT' in e.get('error',e.get('message',''))
   note='Predeclared readonly write interception and companion error. Workbench/image initialization excluded; visible Network Error preserved, not claimed functional.'
  else:raise AssertionError('Unreviewed event '+str(i))
  reviews.append(dict(eventIndex=i,event=e,assessment=note,disposition='nonblocking'))
 report=dict(status='PASS_WITH_OBSERVATIONS',stage=stage,scope='Nine readonly page checks or print ticket and authenticated iframe; no physical printing/business writes/full signature image acceptance',rawSha256=hashlib.sha256(p.read_bytes()).hexdigest(),checks=v['checks'],observations=reviews)
 (folder/(name+'.review.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(name+': PASS_WITH_OBSERVATIONS '+str(len(events)))
