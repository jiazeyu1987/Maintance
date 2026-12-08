"""Pin the committed integration and keep previous attempt evidence intact."""
import json
from pathlib import Path
import subprocess

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
source=task/'attempt-589e9918'; target=task/'attempt-35a83ceb'
commit='35a83ceba64528fa967a1bad10fc396153387783'
def git(path,*args):
    return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(path),*args])
assert git(root/'app-latest-1208','rev-parse','HEAD').decode().strip()==commit
assert not git(root/'app-latest-1208','status','--porcelain').strip()
target.mkdir(exist_ok=False)
private=root/'private/final-test-prod-20261208';private.mkdir(exist_ok=False)
(target/'task.md').write_text('''# 最终合并候选发布验证

## Current Status
in_progress

## 目标与里程碑
上游589e9918与已提交文件访问/受控预览测试合同修复合并为35a83ceb。先验证所有变更测试及授权回归，再融合主线并固定同包测试到正式发布；最终恢复原调度与清理自有worktree。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，测试恢复实际授权和来源绑定合同。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：最终合并候选构建发布。
- Preflight check：沿用父任务已读发布、工作区、登录和PowerShell门禁；固定已提交内容、完整验证、同tag发布，逐步核实际状态。
- Blocker：测试/迁移失败、同环境活动任务、身份或恢复依据不明。
- Verification：变更测试、迁移、实际登录和页面、manifest/IMAGE_TAG/双镜像/UP/200及调度恢复。
- Forbidden action：不纳入脏文件、不吞失败、不扩大到备份服、不删除其他任务工作区。
- Evidence：本目录逐项回执及父任务execution-log.md，敏感原始回执仅在私密目录。
''',encoding='utf-8')
(target/'execution-log.md').write_text('''# 执行记录

BDD: 合并修复回归 -> Given 已提交上游业务修复和两项测试合同修复，When 在隔离工作区执行变更测试与授权回归，Then 正常/拒绝场景全部通过且无跳过。
GREEN: experience-preflight -> PASS；已读父任务门禁及对应经验文档，工作区无脏改动才更新固定提交。
实现提交已通过菜单迁移与分支运行端口钩子；没有绕过钩子。最终合并提交35a83ceba64528fa967a1bad10fc396153387783。
''',encoding='utf-8')
for name in ('validate.py','build-action.py','watch.py','review-build-preflight.py','inspect-baseline.py'):
    content=(source/name).read_text('utf-8').replace('repaired-test-prod-20261208','final-test-prod-20261208').replace('repaired-1208-','final-1208-')
    if name=='validate.py':
        content=content.replace("    assert names\n", "    names=sorted(set(names+['BusinessFileAccessServiceTest','DccControlledFilePreviewProtectionTest','DccControlledFileDetailAuthorizationGuardTest','DccControlledFileBodyReadCurrentSourceTest','DccBusinessFileAccessProviderTest','DccBusinessFileAccessProviderContextTest','DccOnlineFilePreviewServiceTest','DccOnlineFilePreviewReadingSessionServiceTest','DccOnlineFilePreviewControllerTest','DccControlledFilePreviewDownloadApiTest']))\n    assert names\n")
        content=content.replace("    command=['C:/Users/D01021/AppData/Local/Programs/JavaMaven", "    modules=sorted(set(modules+['yudao-module-dcc','yudao-module-infra']))\n    command=['C:/Users/D01021/AppData/Local/Programs/JavaMaven")
    (target/name).write_text(content,encoding='utf-8')
(target/'local-baseline.json').write_bytes((source/'local-baseline.json').read_bytes())
pin=json.loads((source/'candidate-pin.json').read_text('utf-8'))
pin['previousCommit']=pin['commit'];pin['commit']=commit
pin['worktrees'][0]['commit']=commit
(target/'candidate-pin.json').write_text(json.dumps(pin,indent=2),encoding='utf-8')
app=root/'app-repaired-1208'
assert git(app,'rev-parse','HEAD').decode().strip()==pin['previousCommit']
assert not git(app,'status','--porcelain').strip()
run=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(app),'checkout','--detach',commit],capture_output=True)
(private/'pin-final.log').write_bytes(run.stdout+run.stderr)
assert run.returncode==0
assert git(app,'rev-parse','HEAD').decode().strip()==commit
assert not git(app,'status','--porcelain').strip()
print(json.dumps(dict(commit=commit,status='PINNED',worktree=str(app))))
