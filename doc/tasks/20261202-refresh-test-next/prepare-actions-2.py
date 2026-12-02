import json
from pathlib import Path
root=Path('C:/SpugHandoff/release/private/refresh-test-20261202')
progress=json.loads((root/'build-progress-2.json').read_text(encoding='utf-8'))
assert progress['id']=='JOB-0737a74061' and progress['releaseTag']=='2026-12-02-22-39-51'
destination=root/'test-actions.py'
old=destination.read_text(encoding='utf-8')
assert "tag = '2026-12-02-21-27-40'" in old
assert not (root/'publish-test-submission.json').exists()
assert not (root/'check-prerequisites-submission.json').exists()
archive=root/'prepared-not-executed-test-actions-212740.py'
assert not archive.exists()
archive.write_bytes(destination.read_bytes())
updated=old.replace('2026-12-02-21-27-40','2026-12-02-22-39-51').replace('refresh-test-212740-','refresh-test-223951-')
compile(updated,str(destination),'exec')
destination.write_text(updated,encoding='utf-8')
print('Test actions now pinned to 223951; old unused helper archived')
