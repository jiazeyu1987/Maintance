"""Verify current scheduler restoration and record closeout prerequisites."""
import json
from pathlib import Path
task=Path(__file__).parent
private=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
for env,folder,count in [('test',private,8),('prod',private/'prod',7)]:
    pause=json.loads((folder/f'scheduler-control-startupfix-{env}-pause.private.json').read_text('utf8'))
    restore=json.loads((folder/f'scheduler-control-startupfix-{env}-restore.private.json').read_text('utf8'))
    audit=json.loads((folder/f'scheduler-{env}-audit-20261206.private.json').read_text('utf8'))
    assert all(c['status']=='PASS' for c in restore['checks']) and len(restore['checks'])==4
    assert restore['observations']==pause['observations'] and len(restore['observations'])==7
    assert set(audit['changed'])==set(audit['restored']) and len(audit['restored'])==count and not audit.get('intent')
    result=dict(status='PASS_WITH_OBSERVATIONS',environment=env,releaseTag=audit['releaseTag'],restored=audit['restored'],checks=restore['checks'],observations=7,review='Exact same individually reviewed external analytics/avatar and predeclared readonly context boundary events as pause; required scheduler requests and readback passed.',blockers=[])
    (task/f'{env}-scheduler-restoration.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(env,'scheduler restoration PASS',count)
p=task/'task.md';s=p.read_text('utf8');start=s.index('## Current Status\n');end=s.index('\n## ',start+3)
s=s[:start]+'## Current Status\nready_for_closeout — 同包021147/1cb7测试及正式发布、开放、运行态/契约/索引/9页面验收通过；两服原8/7项调度已恢复。剩余本任务工作区清理、端口预约释放及最终记录提交。'+s[end:]
s=s.replace('等待前后端回归完成再提交。','前端79项、后端475项及两份真实MySQL迁移验证通过；提交1cb7已推送并合回int_main。')
p.write_text(s,encoding='utf8');assert 'ready_for_closeout' in p.read_text('utf8')
p=task/'execution-log.md'
with p.open('a',encoding='utf8') as f:f.write('\n正式accept-prod JOB-91e403a772 succeeded；正常入口独立运行核验同tag/manifest/env/双镜像、UP/200及所有pending=false，四阶段各10项数据库契约通过。正式原7项调度真实页面恢复，4项读回检查PASS；恢复观察与已逐条审阅暂停事件完全一致。两服调度恢复摘要已归档。\n\nGREEN: experience-preflight -> PASS；状态ready_for_closeout，归属明确仅清理app-refresh-1206@1cb7及mt-refresh-1206@56a627；应用新提交已推送合回int_main并通过同提交验证；构建工作区已正式恢复清理。执行closeout-worktrees.py记录归属/ignored清单及删除回执，随后release-owned-slot.ps1只释放本任务slot11；不停止其他进程、不删除其他worktree。\n')
