# 发布前回归差异定位

候选：5a41fdf124f507eb70397e00d9cb16360e933205。仅只读定位，未修改应用、测试或运行数据。原始结果仍为前端37失败、后端7 failures及4 errors。

## 已证实

- H2测试schema的`sql/create_tables.sql:1464`定义mes_pro_route但没有parent_id/node_type；实际`MesProRouteDO.java:25`和`:28`包含这两个持久字段。相关测试SQL异常是测试schema与当前模型不一致的证据，不是生产库缺字段的证明。
- `MesFrontlinePqcPatrolRoundTest.java:103`构造上一轮实际数量1并要求新轮次采样总量1；`MesFrontlinePqcContextServiceImpl.java:431`明确使用工单数量作为新巡检的采样总量。这是测试契约与实现规则冲突，不能只改期望值放行，须核对当前批准的业务规则。
- 前端24项通知组件测试因新增notificationTime依赖未被测试加载器识别而失败；2项DCC分发测试同样因SignatureCredentialInput依赖失败。需要适配真实模块依赖后重跑，不能直接返回mock成功。
- 6项SRM审批测试引用当前完整、Git洁净候选中不存在的页面。需要确认对应功能是否应随int_main合入；不能创建占位页面或无条件跳过。
- 其余3项前端断言、5项其他后端断言/来源差异仍需应用范围内沿调用链核验；浏览器两项的固定版本下载因网络错误未完成。

## 本轮续办核查

通过指定代理实时ls-remote确认int_main仍为同一候选，未出现可替代的修复提交。发布执行器身份匹配且无running/queued任务。应用修复范围答复未到；自动目标续办不等于答复。新构建、测试服部署、正式晋级继续阻塞。

没有重复执行已失败测试，没有重发发布请求，没有修改服务器或调度。两份自有worktree保留，等待正式修复或后续新候选；本目标未完成。
