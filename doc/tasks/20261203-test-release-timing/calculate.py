"""Read existing local release evidence and calculate elapsed wall-clock time."""
import datetime as dt
import json
import pathlib
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parent
PRIVATE = pathlib.Path('C:/SpugHandoff/release/private/update-test-20261203')
ZONE = dt.timezone(dt.timedelta(hours=8))
def parse(value):
    if len(value) == 19 and 'T' not in value:
        return dt.datetime.strptime(value, '%Y-%m-%d-%H-%M-%S').replace(tzinfo=ZONE)
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(ZONE)
def span(label, start, end):
    a, b = parse(start), parse(end)
    seconds = (b-a).total_seconds()
    assert seconds >= 0
    return dict(label=label, start=a.isoformat(), end=b.isoformat(), seconds=seconds)
def duration(seconds):
    seconds = round(seconds)
    return f'{seconds//60}分{seconds%60:02d}秒'
def table(rows):
    return '\n'.join(['| 步骤 | 北京时间 | 耗时 |', '|---|---|---:|'] + [
        f"| {r['label']} | {r['start'][11:19]}–{r['end'][11:19]} | {duration(r['seconds'])} |" for r in rows])

with sqlite3.connect('file:C:/SpugHandoff/release/state/state.sqlite3?mode=ro', uri=True) as c:
    state = json.loads(c.execute('select payload from release_state where rowid=1').fetchone()[0])
ids = ['JOB-f05a5b35d5','JOB-01193f6b8d','JOB-52178a756b','JOB-e769cf9e35']
jobs = {j['id']: j for j in state['jobs'] if j.get('id') in ids}
assert len(jobs) == 4
build, resume, precheck, publish = [jobs[i] for i in ids]
# Goal timestamps were returned by update_goal upon completion in the preceding task.
start = dt.datetime.fromtimestamp(1796292790, ZONE).isoformat()
end = dt.datetime.fromtimestamp(1796305473, ZONE).isoformat()
rows = [
    span('更新源码、修复迁移登记、测试与融合', start, build['createdAt']),
    span('首次构建任务（含封包后清理失败）', build['createdAt'], build['finishedAt']),
    span('失败核查及原包续办', build['finishedAt'], resume['finishedAt']),
    span('发布准入检查（含提交间隔18秒）', resume['finishedAt'], precheck['finishedAt']),
    span('暂停8项定时任务、排空与提交部署', precheck['finishedAt'], publish['createdAt']),
    span('测试服发布任务', publish['createdAt'], publish['finishedAt']),
    span('完成页面验收、恢复调度、清理与记录收尾', publish['finishedAt'], end),
]
assert sum(r['seconds'] for r in rows) == 12683
steps = [l for l in build['logs'] if l.get('message','').startswith('Step:')]
build_rows = [span('排队与启动',build['createdAt'],steps[0]['time'])]
for i, item in enumerate(steps):
    build_rows.append(span(item['message'][6:], item['time'], steps[i+1]['time'] if i+1<len(steps) else build['finishedAt']))
assert sum(r['seconds'] for r in build_rows) == (parse(build['finishedAt'])-parse(build['createdAt'])).total_seconds()
remote = json.loads((PRIVATE/'remote-deployment.json').read_text(encoding='utf-8-sig'))
detail = [span('远端部署操作整体（发布任务内）',remote['startedAt'],remote['finishedAt'])]
for label, filename in [
    ('暂停定时任务：浏览器实际运行','scheduler-test-pause.review.json'),
    ('页面验收第1轮：失败','pages-test/attempt-1/menu-page.private.json'),
    ('页面验收第2轮：失败','pages-test/attempt-2/menu-page.private.json'),
    ('页面验收第3轮：9项通过','pages-test/menu-page.review.json'),
    ('恢复8项定时任务：浏览器实际运行','scheduler-test-restore.review.json'),
]:
    d = json.loads((PRIVATE/filename).read_text(encoding='utf-8-sig'))
    detail.append(span(label,d['startedAt'],d['endedAt']))
result = dict(releaseTag='2026-12-03-18-44-40', timezone='UTC+08:00', totalSeconds=12683,
              goalTimestampSource='preceding task update_goal completion receipt',
              timeline=rows, buildStages=build_rows, overlappingDetails=detail,
              jobs=[{k:j.get(k) for k in ['id','action','status','createdAt','finishedAt']} for j in [build,resume,precheck,publish]])
(ROOT/'timing.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
report = '# 测试服发布耗时核算\n\n'
report += '发布版本 `2026-12-03-18-44-40`。2026-12-03 北京时间18:13:10开始，21:44:33完成，合计 **3小时31分23秒**。发布任务21:03:30成功，距开始2小时50分20秒；之后收尾41分03秒。\n\n'
report += table(rows)+'\n\n## 构建任务阶段\n\n'+table(build_rows)+'\n\n'
report += '相邻Step日志的差值是阶段跨度，包括执行器记录、状态写入和阶段交接，不是单条命令CPU时间。最后 publish-original-package-to-nas 阶段先执行封包清理；本次在清理超时退出，不能将27分04秒认作NAS上传耗时。续办任务本身20:06:50–20:10:48耗时3分58秒，前有52秒核查与提交间隔，未重新编译。前端依赖阶段跨度6分56秒，安装器单独报告366.8秒。\n\n'
report += '## 并行或包含于主阶段的细项\n\n'+table(detail)+'\n\n'
report += '页面三轮从21:00:54到21:06:03，包含排障与脚本修复约5分09秒，第一轮及第二轮开头与发布任务技术验收重叠，不可重复相加。恢复调度21:07:50结束；至21:36:55最终清理审计约29分05秒，包含运行态复核、工作区核验/删除、槽位释放及证据整理，不代表纯删除命令耗时；再至21:44:33完成约7分38秒，包含记录校验、Git提交（21:41:38）及最终回复。\n\n'
report += '远端整体30分27.6秒；现有证据无法精确拆分数据库备份、附件归档、镜像载入及迁移各自的净执行时间，因此不编造细分数字。\n\n'
report += '## 可优化项\n\n优先处理封包后清理超时及末尾工作区清理/核验成本；其次评估前后端构建与依赖缓存。迁移登记应在合并前检查，页面验证器应使用真实可见性判断，减少本次这类排障。前轮四方向修复分支未安装到本次实际执行器，因此这次不是优化版性能验收，不能据此判定优化无效。当前数据不足以承诺固定节省时长。\n\n'
report += '证据：本机state.sqlite3只读jobs日志、原部署operation回执、三轮真实页面验收回执、调度暂停/恢复回执、上一任务release-result.json及最终提交时间。私密原件不复制进仓库。\n'
(ROOT/'report.md').write_text(report,encoding='utf-8')
print(table(rows))
print('Verified total seconds:',sum(r['seconds'] for r in rows))
