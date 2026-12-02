import hashlib, json
from pathlib import Path
root=Path('C:/SpugHandoff/release/private')
old=root/'test-only-e81-20261202'
out=root/'refresh-test-20261202'
copies=['pages-test/menu-page-check.cjs','scheduler-control.cjs','drain-poll.py','final-runtime.py']
report=[]
for relative in copies:
    source=old/relative
    destination=out/relative
    destination.parent.mkdir(parents=True,exist_ok=True)
    assert not destination.exists(),'Do not overwrite task evidence/helpers'
    data=source.read_bytes()
    destination.write_bytes(data)
    report.append(dict(file=relative,sha256=hashlib.sha256(data).hexdigest()))
Path(__file__).with_name('verification-helper-pins.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Prepared owned verification helpers',len(report))
