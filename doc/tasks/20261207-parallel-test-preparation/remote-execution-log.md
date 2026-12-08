# 远端准备合同实现记录

BDD: 并行准备 -> Given 测试服真实固定目标及构建身份，When 停写并捕获恢复资料，Then 保持数据库只读和全部写入服务停止，只有同一构建的已校验最终包可消费恢复点。
BDD: 失败收尾 -> Given 准备阶段没有迁移或替换，When 构建或捕获明确失败，Then 核原容器和数据身份后精确恢复；未知围栏结果、已部署或任何身份漂移均拒绝自动恢复。
BDD: 连续停止 -> Given 准备完成，When writer曾重启、备份被修改或数据库围栏改变，Then 校验和发布合流失败。

RED: Python312 -X utf8 -B -m unittest test_test_preparation_agent -> FAIL，TestBuildPreparation模块尚未实现，ModuleNotFoundError。
GREEN: 同命令 -> PASS，18项（6项身份门禁，生命周期继承同6项并覆盖6个状态流）；真实磁盘回执/文件摘要与内存Docker/MySQL边界，不冒充真实服务器验证。
REGRESSION: test_test_preparation_agent test_intruoyi_runtime test_stopped_origin_recovery -> PASS，42项（扩展生命周期前）；test_release_recovery联跑 -> PASS，24项。

GREEN: experience-preflight -> PASS；下阶段仅本机Docker隔离MySQL合同验证，使用固定mysql:8.0.39已缓存镜像sha256:ccb8f749bb5e59f9f8f03bf7282c7ef27a93a1814a24f0a8a926fb4e19b7fb97、--network none、无端口映射、独立tmpfs，不连接远端或现有数据。验证实际super_read_only、mysqldump和恢复校验；精确记录/清理本任务容器。

GREEN: Python312 -X utf8 -B -m unittest test_test_preparation_mysql -> PASS，1项，69.575秒。本机容器f6598dc28a8e7b04585a52f7514c9833d71c57ab416bd71afd433475bd1d6dd7实际super_read_only下root INSERT报1290；生产capture_sql_snapshot通过实际mysqldump生成gzip；生产restore_sql_snapshot回放后CHECKSUM TABLE与二进制内容完全一致。精确label/Id核验后stop、rm -v，inspect确认已不存在。仅证明MySQL围栏/采集兼容，非测试服真实发布验收。
REGRESSION: test_test_preparation_agent test_intruoyi_runtime test_stopped_origin_recovery test_release_prerequisites -> PASS，65项，11.649秒。
实现约束：全局预约保持，DB围栏由本任务显式建立与解除；Redis/MinIO在构建等待期间保持停止。最终绑定仅在原资料完整校验及最终包验证后同文件系统rename，旧准备回执保留并追加绑定回执。绑定中断、围栏结果未知或恢复期间身份变化必须保留recovery-required/原证据，不自动重放或伪造恢复成功。

RED: 新增早期容量失败无副作用回执、缺少数据库身份2项 -> FAIL（RuntimeBlocked外抛与KeyError，未提供not-started合同）。GREEN: 只读预检边界返回持久journal可证明的not-started/noTargetEffects/errorType，并核规范数据库UUID后20项通过。控制文件错误不伪称服务器已恢复。
绑定事务加固：owner登记延后至完整已staged包和准备资料验证后；写不可变move-plan及摘要后才移动。失败取消持公共锁检查原deploy worker已退出、数据库1/1围栏、原容器/ledger/no迁移、每个成员仅在源/目标之一且SHA一致，再逆向恢复精确前缀。保留旧绑定与取消回执，不能盲重派deploy。第二次rename故障注入后正式rollback helper成功复原，完整verify再次通过。
完整绑定后若数据库解除围栏的两条SET之间中断，标准recover先read_bound核完整点，再使用原owner/DB/writer/无迁移/表校验完成本任务围栏释放；不开放业务或跳过恢复。故障注入验证1项PASS。
REGRESSION: test_test_preparation_agent test_release_recovery test_intruoyi_runtime test_stopped_origin_recovery test_release_prerequisites -> PASS，87项，21.279秒；其后新增bound围栏故障注入单项PASS。最终父任务统一运行完整回归。
RED: stopped_frontend_has_no_live_release_tag -> FAIL，停止态真实HTTP无法返回releaseTag，被错误当作数据库/容器身份不完整。GREEN: 当前停止态只核非空fingerprint/schema/ledger与规范databaseIdentity，原已验证origin仍强制releaseTag；24项准备合同全部PASS（14.944秒）。最终恢复开放才重新要求真实HTTP版本及健康。
最终远端定向REGRESSION: Python312 -X utf8 -B -m unittest test_test_preparation_agent test_preparation_abort_resume test_release_recovery test_intruoyi_runtime test_stopped_origin_recovery test_release_prerequisites -> PASS，114项，59.380秒，0失败/0跳过。包含协作完成的abort逐步骤恢复及未知回执观察，原恢复功能保持；只出现既有tarfile Python未来版本弃用提示。代码范围已冻结，交父任务统一联合回归与提交。
