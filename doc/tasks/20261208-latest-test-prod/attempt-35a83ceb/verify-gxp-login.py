"""Re-observe the original failing login through the installed formal verifier."""
import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_login import verify_login
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))
report=verify_login(config,config['gxpConfigurationSourceUrl'],root/'private/final-test-prod-20261208/gxp-login-recheck',dict(jobId='diagnostic-original-JOB-10fcab93ee',gitCommit=pin['commit']),read_gxp_mode=True)
(task/'gxp-login-recheck.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({key:report[key] for key in ('status','authenticated','authenticatedShellVisible','gxpAuditMode','runtimeGxpAuditMode','pendingRestart')}))
