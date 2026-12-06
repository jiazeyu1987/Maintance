from pathlib import Path
task=Path(__file__).resolve().parent
paragraph='- 2026-12-06 latest-7e8ece9d: 用户重新激活最新IntRuoyi先测试后同包正式目标；远端7e8ece9d已通过7890代理fetch，前次021147两服实时仍UP/200且无pending，执行器无活动任务。本轮新建隔离worktree验证13文件排产增量，无新增SQL，不纳入主工作区脏文件。无凭据输出。'
(task/'request-command-log.md').write_text(paragraph+'\n',encoding='utf8')
p=task.parents[2]/'docs/request-command-log.md'
assert paragraph not in p.read_text('utf8')
with p.open('a',encoding='utf8') as f:f.write('\n\n'+paragraph+'\n')
print('Request recorded')
