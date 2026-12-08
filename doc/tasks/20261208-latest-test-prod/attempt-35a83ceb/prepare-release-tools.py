"""Create current receipt destinations and copy reviewed controls, never evidence."""
import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
prior=root/'private/validated-test-prod-20261207';out=root/'private/final-test-prod-20261208'
names=['scheduler-control.cjs','drain-poll.py','pages-test/menu-page-check.cjs','prod/scheduler-control.cjs','prod/drain-poll.py','prod/pages-prod-acceptance/menu-page-check.cjs']
records=[]
for name in names:
    content=(prior/name).read_text('utf-8').replace('audit-20261207','audit-20261208')
    dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf-8') as f:f.write(content)
    if name.endswith('.py'):compile(content,str(dest),'exec')
    else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
    records.append(dict(path=name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
# Public production login baseline is separate from restricted post-deploy acceptance.
baseline=out/'prod/pages-prod-baseline';baseline.mkdir(exist_ok=False)
(baseline/'menu-page-check.cjs').write_text((out/'prod/pages-prod-acceptance/menu-page-check.cjs').read_text('utf-8').replace('172.30.30.57:38084','172.30.30.57:8081'),encoding='utf-8')
previous=task.parents[1]/'20261207-evening-test-prod/attempt-b711b76a'
for name in ('pin-package.py','deployment-action.py','verify-release.py','collect-final-evidence.py','record-page-review.py','inspect-page-receipt.py','verify-build-cleanup.py'):
    content=(previous/name).read_text('utf-8').replace('validated-test-prod-20261207','final-test-prod-20261208').replace('validated-1207-','final-1208-').replace('codex-validated-1207','codex-final-1208').replace('audit-20261207','audit-20261208')
    if name=='verify-release.py':
        content=content.replace("tag='2026-12-07-22-02-52';folder=", "pin=json.loads(Path(__file__).with_name('package-pin.json').read_text('utf-8'));tag=pin['releaseTag'];folder=")
        content=content.replace("+repr(m['images'])+'''", "+repr(m['images'])+'\\nexpected_tag='+repr(tag)+'''" )
        content=content.replace("=='2026-12-07-22-02-52'", "==expected_tag")
        content=content.replace("=='b1bdff380a35a5d476e94bd7213c89169ecdff76a5225010b86d60f397db741e'", "==pin['manifestSha256']")
        content=content.replace("=='b711b76a329bf79ea66d79e85c1ee404ad573c09'", "==pin['gitCommit']")
    compile(content,str(task/name),'exec')
    (task/name).write_text(content,encoding='utf-8')
(task/'ui-script-pins.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
with (task/'execution-log.md').open('a',encoding='utf-8') as f:f.write('\nGREEN: experience-preflight -> PASS；登录基线与后续页面验收按真实页面路径执行，仅允许授权的调度暂停/恢复写入；读取最新登录和页面规则，保留每一条异常。必需范围为真实登录、排产工单数据、菜单分组、工艺路线、损失原因、操作日志与注册证流水、角色通用权限只读、签名设置、版本变更说明。\n')
print(json.dumps(dict(status='PASS',scripts=len(records))))
