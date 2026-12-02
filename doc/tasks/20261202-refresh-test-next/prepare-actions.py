import hashlib, json
from pathlib import Path
root=Path('C:/SpugHandoff/release/private')
out=root/'refresh-test-20261202'
progress=json.loads((out/'build-progress.json').read_text(encoding='utf-8'))
assert progress['id']=='JOB-e942328408' and progress['releaseTag']=='2026-12-02-21-27-40'
source=root/'test-only-e81-20261202/test-actions.py'
data=source.read_text(encoding='utf-8')
for old,new in [('2026-12-02-16-34-34','2026-12-02-21-27-40'),('11a2c165cd652afc6e6111709b2c85a82d054f93','82e01988789eadbbcf567637fcbb77ee17246f81'),('test-only-163434-','refresh-test-212740-'),('codex-test-only-e81-20261202','codex-refresh-test-20261202')]:
    assert old in data
    data=data.replace(old,new)
compile(data,'test-actions.py','exec')
destination=out/'test-actions.py'
assert not destination.exists()
destination.write_text(data,encoding='utf-8')
print('Prepared test-only actions for',progress['releaseTag'])
