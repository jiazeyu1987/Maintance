# 执行记录

- 用户授权：读取聊天 01a241fe-4079-7621-874f-b6cda71e1721，删除测试服务器老旧备份数据包。
- UTF-8 bootstrap：已读取 AGENTS.md、experience-index.md、powershell-memory.md；原聊天显示发布因测试服空间不足暂停，提出两个历史重复包清理清单。
- BDD: 历史重复包清理 -> Given 已核验历史重复包及保留副本，When 精确删除已授权旧包，Then 释放空间且恢复依据与运行服务保持有效。
- 本任务为运维清理，不修改产品行为，不新增产品测试；以删除前检查和删除后真实状态验证验收。
- 原聊天最新记录已核实：两服 193958/7e8 同包开放、UP/200、页面与契约通过；旧两个运输包早已清理，本任务无重复删除。原发布任务 ready_for_closeout，属于另一聊天拥有，不更改其状态或工作区。
- 经验索引命中 release-backup-restore、server-access、powershell-memory 和 release-agent-checklist 的发布验收后旧载荷回收门禁。仅测试58明确授权，正式57与审查59不访问。
- 首轮只读盘点：数据盘约16GB可用。通用三服自动回收因大量历史包停在 tested/prod-accepted 阶段全量保留；本次显式测试服退役以已成功测试部署及技术验收为依据，保留未核销失败/活动演练/回滚引用与最近两个恢复点，不篡改任何发布状态或历史，不冒充自动三服清理。
- GREEN: experience-preflight -> PASS。测试58主机及数据盘、当前193958实际双镜像/UP/200/开放状态、本地无活动发布任务、远端公共锁与活动操作、所有候选manifest/recovery任务归属、挂载/设备/普通单链接身份通过。plan.json 固定130文件479901141764字节；每文件执行既有 remove_file 完整SHA核验，变更即失败。保留38组目录原因及当前/最近恢复点所有文件身份，禁止递归删除或清理镜像容器。用户本轮已授权删除测试服老旧备份包，无需另行重复确认。
- GREEN: cleanup.py apply -> PASS, exit0。130个文件完整SHA通过后精确unlink，共479901141764字节。远端回执 /var/lib/docker/intruoyi-release-workflow/test/packages/.cleanup/20261206-test-backup-cleanup.json；本地result.json完整记录。实际free净增479890452480字节，与文件逻辑大小差异来自同期系统写入。
- REGRESSION: verify.py -> PASS, exit0。全部目标不存在，保留文件size/inode/device/mtime/nlink不变；193958后端UP、前端200、maintenance=false，无pending。磁盘free495867805696字节。
- 期间两次本地工具轮询语法错误未执行，不影响原SSH清理进程；更正后继续观察同一进程，无重复删除请求。
- Closeout: ready_for_closeout -> completed；本任务无worktree/控制台/服务变动，清理进程已结束，所有生产代码零修改。只提交本任务脚本与脱敏证据，保留其他并发任务脏改动。
