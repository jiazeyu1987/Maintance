import hashlib,json
from pathlib import Path
task=Path(__file__).parent
source=task.parent/'20261202-refresh-test-next/release-slot.ps1'
text=source.read_text(encoding='utf-8')
text=text.replace('refresh-test-20261202','app-test-1203')
text=text.replace("'codex/app-test-1203'","'codex/update-intruoyi-test-20261203'")
assert "-ne 'codex/update-intruoyi-test-20261203'" in text
assert '$rows[0].slot -ne 10' in text
target=task/'release-slot.ps1'
assert not target.exists()
target.write_text(text,encoding='utf-8')
print(json.dumps(dict(path=str(target),sha256=hashlib.sha256(target.read_bytes()).hexdigest(),executed=False)))
