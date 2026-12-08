# UI 执行记录

范围：仅既有发布中心控件和状态渲染，不添加样式、不执行真实发布。
样式前置：原 D:/ProjectPackage/Int/IntPP/FRONTEND_STYLE.md 经 Test-Path 不存在；在本机已知 ProjectPackage 范围未找到该文档。主代理指示记录限制并沿用现有 field/notice/button，不进行新样式设计。

BDD: 显式提前停写 -> Given 普通构建表单，When 未勾选提前准备，Then 请求不含 prepareTest；When 主动勾选，Then 请求包含 prepareTest=true，且提示保持停写。
BDD: 并行结果与取消 -> Given 原 build 的准备记录，When 查看任务，Then 分别显示本地构建和测试服准备状态；仅原任务已终态且 prepared/recovery-required 才提供核对后取消入口，绑定原 jobId/tag 和用户说明。
BDD: 安全展示 -> Given 未知或含 HTML 的错误文本，When 渲染，Then 转义文本且不凭准备成功声称发布成功。

RED: node ops/spug/release-center/test_ui_test_preparation.cjs -> FAIL，testPreparationOption 未定义，确认缺少显式准备入口。
GREEN: 同命令 -> PASS，默认不勾、显式请求参数、分支状态、转义与原任务取消绑定通过。
RED: 增加轮询重绘保留当前勾选场景 -> FAIL，Polling must preserve the current explicit selection。
GREEN: 同命令 -> PASS，内存保留当前选择，切换提交/应用和成功提交请求后清除，不跨会话继承停写授权。
REGRESSION: node ops/spug/release-center/test_ui_remote.cjs -> PASS，既有九页发布、恢复、技术验收、原任务续办与构建收尾等合同全部通过。
GREEN: node --check ops/spug/release-center/ui/app.js -> PASS。
GREEN: git diff --check -- ops/spug/release-center/ui/app.js ops/spug/release-center/test_ui_test_preparation.cjs -> PASS。

最终范围：ui/app.js、test_ui_test_preparation.cjs；沿用已有 field/reviewbox/input/sub/button，index.html 和 style.css 无需修改。UI 单元测试在 VM 中使用快照，仅证明渲染与事件合同，不是远端发布或真实业务 E2E 验收。代码交主代理集成，未提交。

## 2026-12-08 未开始终态补充

BDD: 准备只读预检拒绝 -> Given controller 确认 status=not-started、noTargetEffects=true，When 查看任务，Then 显示准备未开始、未停止测试服无需恢复，不显示取消或保持停写提示；preparation-not-started 处理决定显示同一真实结论。
RED: node ops/spug/release-center/test_ui_test_preparation.cjs -> FAIL，准备未开始断言失败，原界面显示状态未知及保持停写提示。
GREEN: 同命令 -> PASS，新增未开始终态和取消不可用断言通过。
REGRESSION: node ops/spug/release-center/test_ui_remote.cjs -> PASS；node --check ui/app.js、目标文件 git diff --check 均 PASS。未执行远端操作。
