import hashlib,json,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release')
task=Path(__file__).parent
out=root/'private/update-test-20261203'
progress=json.loads((out/'build-progress.json').read_text(encoding='utf-8'))
tag=progress['releaseTag']
assert tag and progress['id']=='JOB-f05a5b35d5'
commit=json.loads((task/'candidate-preflight.json').read_text(encoding='utf-8'))['commit']
source=root/'private/refresh-test-20261202/test-actions.py'
text=source.read_text(encoding='utf-8')
text=text.replace("tag = '2026-12-02-22-39-51'",'tag = '+repr(tag))
text=text.replace("commit = '82e01988789eadbbcf567637fcbb77ee17246f81'",'commit = '+repr(commit))
text=text.replace('scheduler-test-audit-20261202','scheduler-test-audit-20261203')
text=text.replace('refresh-test-223951-', 'update-test-20261203-'+tag+'-')
text=text.replace('codex-refresh-test-20261202','codex-update-test-20261203')
needle="    with urlopen(request, timeout=60) as response:\n"
assert needle in text
text=text.replace(needle,"    with (out / (mode + '-intent.json')).open('x', encoding='utf-8') as intent:\n        json.dump(payload, intent, indent=2)\n"+needle)
destination=out/'test-actions.py'
assert not destination.exists()
compile(text,str(destination),'exec')
destination.write_text(text,encoding='utf-8')
report=dict(releaseTag=tag,commit=commit,buildJobId=progress['id'],actionHelper=str(destination),sha256=hashlib.sha256(destination.read_bytes()).hexdigest())
(task/'release-binding.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
