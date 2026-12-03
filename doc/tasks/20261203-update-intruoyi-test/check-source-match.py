import hashlib
import json
from pathlib import Path
root=Path('C:/SpugHandoff/release')
files=['intruoyi_build.py','intruoyi_runtime.py','intruoyi_runtime_agent.py','intruoyi_recovery_agent.py','executor.py','build_worktree_cleanup.py']
result=[]
for name in files:
    a=(root/'mt-test-1203/ops/spug/release-center'/name).read_text(encoding='utf-8')
    b=(root/'source/ops/spug/release-center'/name).read_text(encoding='utf-8')
    result.append(dict(file=name,normalizedEqual=a==b))
print(json.dumps(result))
(Path(__file__).parent/'installed-source-normalized-comparison.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
