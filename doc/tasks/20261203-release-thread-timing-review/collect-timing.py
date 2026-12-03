"""Read existing local receipts; emit only job identity and timing, no remote actions."""
import json
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path('C:/SpugHandoff/release/private')
state = json.loads((BASE / 'promote-223951-20261203/state.json').read_text(encoding='utf-8'))
ids = ['JOB-0737a74061', 'JOB-895ad6b3f6', 'JOB-c3c88a210c', 'JOB-95ecb3f957',
       'JOB-d46f726d3a', 'JOB-d518e78825', 'JOB-f914e35d37']
parse = lambda s: datetime.strptime(s, '%Y-%m-%d-%H-%M-%S')
rows = []
for identity in ids:
    job = next(j for j in state['jobs'] if j['id'] == identity)
    steps = [x for x in job['logs'] if x['message'].startswith('Step:')]
    row = {k: job[k] for k in ('id', 'action', 'status', 'createdAt', 'finishedAt')}
    row['seconds'] = int((parse(row['finishedAt']) - parse(row['createdAt'])).total_seconds())
    row['steps'] = []
    for i, step in enumerate(steps):
        end = steps[i+1]['time'] if i+1 < len(steps) else job['finishedAt']
        row['steps'].append({'step': step['message'][6:], 'start': step['time'], 'end': end,
                             'seconds': int((parse(end)-parse(step['time'])).total_seconds())})
    row['beforeFirstStepSeconds'] = int((parse(steps[0]['time'])-parse(job['createdAt'])).total_seconds())
    assert sum(s['seconds'] for s in row['steps']) + row['beforeFirstStepSeconds'] == row['seconds']
    rows.append(row)
(HERE/'timings.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
lines = ['# 最新发布包阶段明细', '', '版本 2026-12-02-22-39-51。时间均为 UTC+8。', '',
         '按 job createdAt 至 finishedAt 计算，步骤按相邻 Step 日志分段；包含等待、日志和检查开销，不是纯 CPU 时间。步骤前的调度开销单列；页面验证可能与 job 重叠，不能额外相加。', '']
for row in rows:
    lines += [f"## {row['action']} / {row['id']}", '',
              f"{row['createdAt']} → {row['finishedAt']}；总计 {row['seconds']//60}分{row['seconds']%60}秒；状态 {row['status']}。", '',
              '| 步骤 | 耗时 |', '|---|---:|', f"| 首个步骤前调度与准备 | {row['beforeFirstStepSeconds']}秒 |"]
    for s in row['steps']:
        lines.append(f"| {s['step']} | {s['seconds']//60}分{s['seconds']%60}秒 |")
    lines.append('')
(HERE/'stage-details.md').write_text('\n'.join(lines), encoding='utf-8')
print('PASS: 7 job totals reconcile exactly with their stage durations')
