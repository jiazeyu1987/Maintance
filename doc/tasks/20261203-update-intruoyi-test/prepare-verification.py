import hashlib, json, subprocess
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release/private')
old=root/'refresh-test-20261202'
out=root/'update-test-20261203'
pins=[]
def save(source,destination,text):
    assert not destination.exists(), str(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(text,encoding='utf-8')
    if destination.suffix=='.cjs':
        subprocess.run(['node','--check',str(destination)],check=True)
    else:
        compile(text,str(destination),'exec')
    pins.append(dict(source=str(source),path=str(destination),sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))

source=old/'scheduler-control.cjs'
text=source.read_text(encoding='utf-8').replace('audit-20261202','audit-20261203')
text=text.replace("{waitUntil:'networkidle'}","{waitUntil:'domcontentloaded'}")
text=text.replace("await page.waitForLoadState('networkidle');", "await page.locator('.el-table').first().waitFor();")
save(source,out/'scheduler-control.cjs',text)
for name in ('drain-poll.py','final-runtime.py'):
    source=old/name
    save(source,out/name,source.read_text(encoding='utf-8'))
source=out/'pages-baseline-2/menu-page-check.cjs'
text=source.read_text(encoding='utf-8')
# Required responses, page controls and real data are awaited explicitly throughout.
# Analytics connections must not define application readiness; all errors remain recorded.
text=text.replace("await page.waitForLoadState('networkidle');", "await page.locator('.el-menu').first().waitFor();")
save(source,out/'pages-test/menu-page-check.cjs',text)
(task/'verification-helper-pins.json').write_text(json.dumps(pins,indent=2),encoding='utf-8')
print(json.dumps(pins))
