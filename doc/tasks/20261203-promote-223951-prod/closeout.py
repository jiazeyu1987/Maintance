import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).parent
private=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
read=lambda n:json.loads((private/n).read_bytes())
cleanup=read('maintenance-cleanup.json')
assert cleanup['status']=='passed' and cleanup['physicalPathExists'] is False and cleanup['registeredAfter'] is False
assert cleanup['producedNewCommits'] is False
assert not Path(cleanup['path']).exists()
audit=read('final-audit.json');assert audit['status']=='PASS'
stable=read('stable-executor.json');assert stable['pid']==68024
result=dict(audit,status='completed',cleanup=cleanup,stableExecutor=stable)
(task/'release-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
for n in ('prod-final-runtime-verification.json','final-audit.json','maintenance-cleanup.json','stable-executor.json'):
 (task/n).write_text(json.dumps(read(n),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
evidence=[]
for p in sorted(private.rglob('*')):
 if p.is_file() and p.suffix in ('.json','.png','.py','.cjs'):
  evidence.append(dict(path=p.relative_to(private).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(task/'evidence-index.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
p=task/'task.md';s=p.read_text(encoding='utf-8').replace('ready_for_closeout','completed').replace('里程碑4待清理和最终记录提交。','里程碑4已完成工作区清理及稳定执行器核对；最终任务记录单独提交。')
s+='\n## 最终收尾\n专用维护worktree已实际删除且Git登记不存在；未产生新提交，无需合回。稳定执行器PID68024和启动时间、稳定目录均未改变。本轮不构建、无新本机服务或槽位，未操作其他任务工作区。验证详见 verification-report.md 和 release-result.json。\n'
p.write_text(s,encoding='utf-8')
p=task/'execution-log.md';s=p.read_text(encoding='utf-8')
s+='\n- GREEN: formal cleanup.py -> PASS, owned maintenance worktree physically absent/unregistered, no newcommits, no integration needed. Stable executor PID68024 creation/cwd unchanged; no own local service/slot to restore. Final evidence hashes recorded; task completed, final records scoped commit only.\n'
p.write_text(s,encoding='utf-8')
p=task.parents[2]/'docs/request-command-log.md'
s=p.read_text(encoding='utf-8');s+='- 最终结果：同包正式晋级和开放均成功；9项只读页面/打印认证及3阶段全量10契约通过，UP/200/镜像与manifest一致，无pending，原7调度恢复。工作区已清理，稳定执行器不变；保留已审定观察，不声明完整业务写入或物理打印。任务 completed。\n'
p.write_text(s,encoding='utf-8')
for p in task.iterdir():
 if p.is_file() and p.suffix in ('.py','.json','.md'):
  s=p.read_text(encoding='utf-8');assert '\ufffd' not in s,p
print('Closeout evidence exported, UTF-8 verified, task completed.')
