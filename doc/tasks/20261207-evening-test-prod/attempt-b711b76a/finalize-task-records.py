"""Finalize records only after release, cleanup and console proofs pass."""
import json
from datetime import datetime, timezone
from pathlib import Path

attempt = Path(__file__).resolve().parent
task = attempt.parent
names = ('app-evening-1207', 'mt-evening-1207', 'app-repaired-1207',
         'mt-repaired-1207', 'app-validated-1207', 'mt-validated-1207')
proofs = []
for name in names:
    proof = json.loads((attempt / (name + '-cleanup.json')).read_text(encoding='utf-8'))
    assert proof['status'] == 'passed' and not proof['registeredAfter'] and not proof['physicalPathExists']
    assert not Path(proof['path']).exists() and proof['producedNewCommits'] is False
    proofs.append(proof)
for name in ('final-release-evidence.json', 'console-closeout.json'):
    assert json.loads((attempt / name).read_text(encoding='utf-8'))['status'] == 'PASS'
assert json.loads((attempt / 'build-cleanup-final.json').read_text(encoding='utf-8'))['status'] == 'passed'

def replace_status(path, status):
    text = path.read_text(encoding='utf-8')
    before, rest = text.split('## Current Status\n', 1)
    old, after = rest.split('\n\n', 1)
    assert old.startswith('ready_for_closeout'), (path, old)
    path.write_text(before + '## Current Status\n' + status + '\n\n' + after, encoding='utf-8')

summary = ('completed — 最新int_main提交b711b76a已封存为2026-12-07-22-02-52，'
           '测试服验收后同包晋级正式服并开放。两服运行身份、数据库合同、真实只读页面及原调度恢复通过；'
           '本任务六份验证工作区和构建工作区均已核验删除，无新提交、无需合回。'
           '稳定执行器身份与路径核验通过，本机8081未停止或修改，旧失败证据保留。')
replace_status(task / 'task.md', summary)
replace_status(attempt / 'task.md', summary)
historical = task / 'attempt-37193baa/task.md'
replace_status(historical, 'completed — 本历史候选37193baa未构建、未发布，原失败结果保持。'
               '其阻塞已由后续b711b76a正式修复及482/911项实际回归解除；两份本候选工作区已核验删除，'
               '没有产生新提交、合回不适用。最终同包两服发布与验收见父任务当前候选记录。')
replacements = [
    (task / 'task.md', '里程碑1至4完成，里程碑5进行中。', '里程碑1至5完成，最终证据及发布结论已记录。'),
    (attempt / 'task.md', '新提交无；合回不适用；未删除。', '新提交无；合回不适用；两份目录已核验删除，Git登记与物理路径均不存在。'),
    (historical, '未产生新提交、未合回、因验证失败未删除。', '未产生新提交、合回不适用；两份目录已核验删除，Git登记与物理路径均不存在。'),
    (task / 'release-result.md', '状态：ready_for_closeout。测试服和正式服已发布、验收并恢复原调度；六份本任务验证工作区正在核验清理，最终收尾尚未完成。',
     '状态：completed。测试服和正式服已发布、验收并恢复原调度；六份验证工作区及构建工作区均已完成来源核验并删除，Git登记与物理路径双验通过。稳定执行器保持原身份及路径，本机8081未改动。')]
for path, old, new in replacements:
    text = path.read_text(encoding='utf-8')
    assert text.count(old) == 1, path
    path.write_text(text.replace(old, new), encoding='utf-8')

stamp = datetime.now(timezone.utc).isoformat()
cleanup_start = datetime.fromisoformat('2026-12-07T16:15:28+00:00')
cleanup_seconds = round((datetime.fromisoformat(stamp) - cleanup_start).total_seconds())
with (task / 'release-result.md').open('a', encoding='utf-8') as stream:
    stream.write('\n本地收尾：六份验证工作区从12月8日00:15:28开始核验，至' + stamp +
                 '全部删除并完成稳定控制台验证，约' + str(cleanup_seconds) +
                 '秒。其间包括记录准备；不能全部归为文件删除时间。三份维护目录先完成，首份应用目录核验后删除，'
                 '其余两份应用目录并行核验。旧失败候选的额外目录属于本任务实际成本，不包含在前述2小时9分22秒内。\n')
lines = ['\n## 最终收尾 ' + stamp,
         'GREEN: release closeout -> PASS；同包两服发布、运行/数据库/真实只读页面及原调度恢复均已验收。',
         'GREEN: console closeout -> PASS；verify-console-closeout.py核验稳定执行器PID66224及创建时间/运行路径；本任务未修改或停止本机8081。',
         'GREEN: task helper syntax -> PASS；最终提交前对本任务全部Python源码执行compile语法检查，不运行其业务动作。',
         '验证工作区通过closeout-worktrees.py执行来源/未知文件/消费者门禁及原删除操作终态核验；无新提交，合回不适用：']
for proof in proofs:
    lines.append('- ' + proof['path'] + '；目标' + proof['commit'] + '；Git登记/物理路径均不存在；证据attempt-b711b76a/' + Path(proof['path']).name + '-cleanup.json。')
lines.append('构建工作区已核验25758个受控文件并删除，见build-cleanup-final.json。先前候选失败记录保留，由b711b76a实际通过解除阻塞，不改写旧结果。最终记录在审计后独立提交，不纳入其他任务改动。\n')
for path in (task / 'execution-log.md', attempt / 'execution-log.md'):
    with path.open('a', encoding='utf-8') as stream:
        stream.write('\n'.join(lines))
print(json.dumps({'status': 'PASS', 'closedAt': stamp, 'validationWorktreesRemoved': len(proofs)}))
