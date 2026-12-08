"""Save the explicit review of the ten observed production smoke events."""
import hashlib,json
from pathlib import Path
task=Path(__file__).resolve().parent
raw=Path('C:/SpugHandoff/release/private/final-test-prod-20261208/prod/events-attempt/pages-prod-acceptance/menu-page.private.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='adba67fc84c7b83079cde50c30ffc7ca6b683182d59da053db1b2f09945983c5'
data=json.loads(raw);assert len(data['observations'])==10
reasons={
0:('External Baidu analytics connection closed; actual login and all required application reads succeeded. Analytics availability is not accepted.','External analytics provider'),
1:('Console reports the same analytics request as event 0; no application data request failed.','External analytics provider'),
2:('Predeclared readonly policy blocked workbench context initialization POST; the required page navigation/read checks completed. This write path is outside smoke scope.','Readonly verification scope'),
3:('Exact workbench request blocked in event 2; all nine required checks completed.','Readonly verification scope'),
4:('Console matches the intentionally blocked workbench initialization, not a failed required read.','Readonly verification scope'),
5:('External test.yudao.iocoder.cn avatar returned 502; authentication, permissions, data reads, profile settings and version checks passed. Avatar availability remains unverified.','External avatar host'),
6:('Console matches the external avatar 502 in event 5; no additional application failure.','External avatar host'),
7:('Readonly policy blocked default signature image initialization POST. Profile settings navigation/read passed; creation or signature-image initialization is not accepted by this smoke.','Readonly verification scope'),
8:('Network failure is the exact signature initialization blocked in event 7, outside the readonly smoke scope.','Readonly verification scope'),
9:('Console matches the blocked signature initialization. It remains recorded; no claim that signature initialization or signing works.','Readonly verification scope')}
rows=[]
for i,event in enumerate(data['observations']):
    reason,owner=reasons[i]
    rows.append(dict(index=i,eventSha256=hashlib.sha256(json.dumps(event,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest(),classification='nonblocking-observation',reason=reason,followupOwner=owner))
(task/'prod-page-review-input.json').write_text(json.dumps(dict(receiptSha256=hashlib.sha256(raw).hexdigest(),observations=rows),indent=2),encoding='utf-8')
print('Ten production observations individually reviewed against exact receipt')
