"""Commit only this task's records and owned additions to shared documentation."""
import hashlib,json,re,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent.parent;repo=task.parents[2]
proof=json.loads((task/'closeout-verification.json').read_text('utf-8'));assert proof['status']=='PASS'
def git(*args,input=None):return subprocess.check_output(['git','-C',str(repo),*args],input=input)
assert not git('diff','--cached','--name-only').strip(),'Unrelated staged content must remain untouched'
assert git('rev-parse','HEAD').decode().strip()=='e4f5acd765b21a67d43210f747176ef4e8d9a370'
text='''completed — 同包2026-12-08-19-27-35已在测试服和正式服发布、验收并开放。双镜像、manifest、IMAGE_TAG、UP/200、真实页面和原调度恢复全部通过；Asia/Shanghai与12月9日05:00 ERP事件保持。自有七份遗留工作区和成功构建工作区均已删除、Git登记已移除；端口槽11释放，执行器稳定入口及源码身份核验PASS。最终发布和收尾证据见attempt-35a83ceb/final-release-evidence.json及closeout-verification.json。'''
for p in (task/'task.md',task/'operational-events/task.md'):
    raw=p.read_text('utf-8')
    assert 'ready_for_closeout' in raw
    raw=re.sub(r'(## Current Status\n)[^\n]+',lambda m:m.group(1)+text,raw,count=1)
    p.write_text(raw,encoding='utf-8')
summary='''
## 最终验证与收尾（2026-12-09）
应用固定35a83ceba64528fa967a1bad10fc396153387783（上游589e9918及两项测试修复），隔离后端1177项、前端218项、迁移965项通过。维护修复主线e4f5acd7、稳定安装af5664b9，两树186项回归0skip；全部实现提交已融合。
同包2026-12-08-19-27-35：build JOB-2c2b0a007d、publish-test JOB-4f4f0af6df、mark-tested JOB-656d8fdebc、promote-prod JOB-b85dd87d67、accept-prod JOB-fc0bed1e7b均成功。正式OP-6c618f9887ec44f7aa4e SUCCESS且worker stopped。包SHA bb4331705a02129837619921c2472f9e9a3da8d18aea813c94eba8acd2896e34，manifest SHA 8d1d8e2d5ade5f9fe0aff64e12fb9564918079848c348c4b7969c9b9b245d01f。
两服manifest/IMAGE_TAG/双镜像/UP/HTTP200/非维护/无pending独立复核PASS；数据库合同每阶段10项；各9项真实只读页面检查PASS，外部资源和只读边界观察逐条保留。排产和证书列表实际为空，验收不覆盖业务行写入或签名初始化。
原调度测试8项、正式7项真实前端逐项恢复。正式Asia/Shanghai与intruoyi_erp_plan166_enable_20261209_0500完整元数据保持，计划未提前执行，05:00自动启用仍由原事件负责。
工作区精确清理：app-latest-1208、app-repaired-1208、mt-latest-1208、mt-repaired-1208、mt-operational-events-1208、mt-events-install-1208、失败构建build/2026-12-08-19-16-10均已删除且Git无登记；成功构建build/2026-12-08-19-27-35亦已删除。新提交均合入对应int_main并在合并树验证；生成物由正式清理器核验，旧失败保留。端口槽11已释放，未启动本地业务进程。稳定执行器PID62800/createTime1796745722.7551324，cwd=C:/SpugHandoff/release/source/ops/spug/release-center，18112监听及实际源码摘要PASS。
本任务范围止于测试和正式服，未发布备用服；正式恢复沿既有external合同，不声称本轮重新制作全量备份。新并行构建功能没有随本次修复安装，不以本轮发布推断其已启用或提速。
'''
for p in (task/'task.md',task/'execution-log.md',task/'operational-events/execution-log.md'):
    with p.open('a',encoding='utf-8') as f:f.write(summary)
with (task/'operational-events/task.md').open('a',encoding='utf-8') as f:
    f.write('\n## 最终工作区结果\n主线最终e4f5acd7与稳定安装af5664b9均已融合int_main；run-regression.py及registration回归两树186项PASS，实际发布与保全PASS。两个维护worktree均已删除、Git无登记，源文件和稳定入口核验PASS。安装/构建命令及原始失败/成功证据保留在本目录；本维护修复未重新构建应用包。\n')
with (repo/'docs/request-command-log.md').open('a',encoding='utf-8') as f:
    f.write('\n2026-12-09 latest-test-prod完成：用户确认保留ERP计划后，以精确事件合同和历史正式复核关联修复继续同包发布；两树186项回归、实装原子/ACL/历史保持核验PASS。测试与正式2026-12-08-19-27-35均验收开放、原调度恢复，Asia/Shanghai和05:00 ERP事件逐字段保持；本任务工作区全部清理，槽位释放、稳定入口PASS。最终记录doc/tasks/20261208-latest-test-prod/，不含私密原件。\n')
# Shared files contain unrelated dirty additions. Stage only this task's appendices
# against HEAD, while preserving their complete working bytes exactly.
markers={'docs/experience-index.md':'# 已授权数据库事件与发布起点登记（2026-12-09）',
 'docs/release-agent-checklist.md':'# 已登记运维事件与历史技术核销门禁（2026-12-09）',
 'docs/request-command-log.md':'2026-12-08 latest-test-prod：'}
pins={}
for name,marker in markers.items():
    p=repo/name;raw=p.read_bytes();pins[name]=hashlib.sha256(raw).hexdigest()
    working=raw.decode('utf-8').replace('\r\n','\n');assert working.count(marker)==1
    section=working[working.index(marker):]
    base=git('show','HEAD:'+name).decode('utf-8').replace('\r\n','\n');assert marker not in base
    separator='' if base.endswith('\n\n') else ('\n' if base.endswith('\n') else '\n\n')
    blob=(base+separator+section.rstrip()+'\n').encode('utf-8')
    oid=git('hash-object','-w','--stdin',input=blob).decode().strip()
    git('update-index','--cacheinfo','100644',oid,name)
git('add','--',task.relative_to(repo).as_posix())
names=git('diff','--cached','--name-only').decode().splitlines()
assert names and all(n in markers or n.startswith(task.relative_to(repo).as_posix()+'/') for n in names)
git('diff','--cached','--check')
for name,pin in pins.items():assert hashlib.sha256((repo/name).read_bytes()).hexdigest()==pin
git('commit','-m','任务: 完成最新版本两服发布与事件保全')
assert not git('diff','--cached','--name-only').strip()
assert not git('status','--porcelain','--',task.relative_to(repo).as_posix()).strip()
for name,pin in pins.items():assert hashlib.sha256((repo/name).read_bytes()).hexdigest()==pin
print(json.dumps(dict(status='PASS',commit=git('rev-parse','HEAD').decode().strip(),taskRecordsCommitted=True,unrelatedSharedEditsPreserved=True)))
