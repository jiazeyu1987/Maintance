"""Prepare exact owned closeout helpers; does not remove resources."""
import hashlib,json
from pathlib import Path
task=Path(__file__).resolve().parent
source=task.parent/'20261125-intruoyi-fenbeitong-test-prod-release/release-slot.ps1'
text=source.read_text(encoding='utf-8').replace('registration-config-release-fix-20261126','refresh-test-20261202')
text=text.replace('8090','8091').replace('48090','48091').replace(' -ne 9 ',' -ne 10 ').replace('slot 9 released','slot 10 released')
assert '$rows[0].slot -ne 10' in text
target=task/'release-slot.ps1'
assert not target.exists()
target.write_text(text,encoding='utf-8')
private=Path('C:/SpugHandoff/release/private/refresh-test-20261202')
files=['pages-test/menu-page-check.cjs','scheduler-control.cjs','drain-poll.py','final-runtime.py','test-actions.py']
pins=[dict(file=f,sha256=hashlib.sha256((private/f).read_bytes()).hexdigest()) for f in files]
(task/'verification-helper-current-pins.json').write_text(json.dumps(pins,indent=2),encoding='utf-8')
print('Prepared slot closeout; pinned five current helpers. No deletion performed.')
