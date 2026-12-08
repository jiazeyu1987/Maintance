# 构建分支状态展示

同属已创建任务，当前 in_progress；只改既有任务记录中的状态展示及渲染单元测试，不进行安装或服务器操作。

经验门禁：Trigger 为构建并行状态展示；Preflight check 为核实 buildPipelines 实际字段与既有 UI；Blocker 为状态误报、未转义诊断或覆盖测试服准备状态；Verification 为 RED/GREEN/REGRESSION 渲染合同；Forbidden action 为将分支通过误称为封包或发布完成、不添加测试入口；Evidence 为本日志及 test_ui_build_pipelines.cjs。

设计约束检查：不引入 fallback/降级/吞异常；从稳定状态合同处理；无临时补丁。指定 FRONTEND_STYLE.md 本机不存在，ops 内无替代文档；不重新设计，复用既有 reviewbox/kv/errorbox 样式。

BDD: 双分支状态 -> Given 同一任务两个分支处于不同阶段，When 查看实际执行记录，Then 同时看到各自状态、阶段、镜像名额等待和开始/结束时间；保留测试服准备状态。
BDD: 失败与未知 -> Given 一分支失败另一分支取消或状态未知，When 查看记录，Then 明确显示各自结果，不宣称包完成；不可信阶段/诊断必须转义。
BDD: 历史任务 -> Given 没有 buildPipelines 的旧记录，When 查看记录，Then 不新增空状态面板。

RED: node ops/spug/release-center/test_ui_build_pipelines.cjs -> FAIL，buildPipelineResult 未定义，确认新展示合同尚未实现。
GREEN: 同命令 -> PASS。新增实际任务记录的双分支面板，识别 pending/running/passed/failed/cancelled，显示镜像名额等待、阶段及开始结束时间，未知值明确待核对，诊断转义。
REGRESSION: node ops/spug/release-center/test_ui_test_preparation.cjs 和 test_ui_remote.cjs -> PASS，原测试服准备、取消绑定、远端9页及本地示例渲染合同保持。
验证范围：Node VM 执行实际 app.js 的渲染单元测试，不是浏览器 E2E，不代表已安装或真实发布成功。未改 CSS、未添加动作按钮、未操作服务器；全部文本显式 UTF-8 读写。
本子项实现验证完成，交主代理统一回归/提交/融合/清理；未自行提交。
