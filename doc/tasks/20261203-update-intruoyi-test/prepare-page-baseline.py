import hashlib
import json
import subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release/private')
source=root/'refresh-test-20261202/pages-test/menu-page-check.cjs'
out=root/'update-test-20261203/pages-baseline'
out.mkdir(parents=True,exist_ok=True)
dest=out/'menu-page-check.cjs'
assert not dest.exists()
data=source.read_bytes()
dest.write_bytes(data)
subprocess.run(['node','--check',str(dest)],check=True)
proof=dict(source=str(source),destination=str(dest),sha256=hashlib.sha256(data).hexdigest(),scope='login-only old test version 2026-12-02-22-39-51; no candidate acceptance')
(Path(__file__).parent/'page-baseline-helper.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
print(json.dumps(proof))
