"""Create distinct helpers and evidence for the upstream repaired candidate."""
from pathlib import Path
import subprocess
parent = Path(__file__).resolve().parent
attempt = parent/'attempt-589e9918'
attempt.mkdir(exist_ok=False)
pin = '589e9918a405c8fbc41d1d0363a4aab3c62c6a7e'
names = ['prepare.py', 'inspect-local.py', 'inspect-baseline.py', 'validate.py',
         'validate-file-access.py', 'install-test-dependencies.py', 'build-action.py',
         'watch.py', 'review-build-preflight.py', 'observe-blocked.py']
for name in names:
    text = (parent/name).read_text(encoding='utf-8')
    text = text.replace('app-latest-1208', 'app-repaired-1208').replace('mt-latest-1208', 'mt-repaired-1208')
    text = text.replace('private/latest-test-prod-20261208', 'private/repaired-test-prod-20261208')
    text = text.replace('latest-1208-', 'repaired-1208-')
    text = text.replace('a1f3084c909b9da07714b79c53cd37b49d7b7e95', pin)
    if name == 'prepare.py':
        text = text.replace('maintenance=task.parents[2]', 'maintenance=task.parents[3]')
        text = text.replace("['git','-C'", "['git','-c','http.proxy=http://127.0.0.1:7890','-C'")
        text = text.replace("['git','-c','core.longpaths=true'", "['git','-c','http.proxy=http://127.0.0.1:7890','-c','core.longpaths=true'")
    compile(text, name, 'exec')
    (attempt/name).write_text(text, encoding='utf-8')
(attempt/'task.md').write_text('''# 上游修复候选589e9918发布验证

## Current Status
in_progress

## 目标与里程碑
固定上游已提交修复；新app-repaired-1208/mt-repaired-1208隔离工作区验证原失败和本轮变更，单一新releaseTag构建、测试服验收后正式服晋级，最后清理全部自有工作区。

## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，复验上游正式修复。
- 是否存在临时补丁或绕过：否。

## 经验门禁
Trigger：用户通知修复后续发测试与正式服。Preflight check：固定589e9918已提交输入、保全主区旧改动、逐服实际状态/恢复证据及迁移历史。Blocker：旧失败未解除、新回归失败、活动发布/来源未知、容量不足。Verification：源码回归、同包技术及真实页面验收、调度恢复和清理。Forbidden action：不混用旧PASS、不跳过失败测试、不发布脏源码、不操作审查服或共享NAS。Evidence：本目录结果及父任务日志。
''', encoding='utf-8')
(attempt/'execution-log.md').write_text('''# 执行记录
用户已授权更新修复后发布两服，父任务旧失败保持。已代理fetch589e9918a405c8fbc41d1d0363a4aab3c62c6a7e，15文件修改。旧app-latest-1208只有新建分支、无源码改动/新提交；保留至最终清理。
GREEN: experience-preflight -> PASS；新建专属隔离worktree，固定已提交源码，主区原修改不纳入。沿用父任务发布/迁移/运行态/页面/worktree门禁。构建仍沿用稳定安装执行器，未声称并行优化已安装。
''', encoding='utf-8')
print(attempt)
