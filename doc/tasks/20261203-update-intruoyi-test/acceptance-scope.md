# 测试发布验收范围

目标：测试服172.30.30.58，候选7f5d393e283d00bce4ef25b44c623a9812aeb602。releaseTag、包摘要和jobId在封包后、运行前绑定记录。正式服与备份服不在本任务范围。

基础页面冒烟：真实芋道源码/admin登录并核身份；从菜单进入排产工单，核真实列表和最新排产结果请求；工艺路线与损耗原因菜单可导航；操作日志列表、注册证下载流水请求与页面通过；租户通用权限只读打开/取消；个人电子签名设置只读加载；版本按钮、变更说明及release-info sourceCommit等于候选。

每个必需请求同时核HTTP与业务code。导航前监听console/pageerror/requestfailed/http/business，保留全部原始记录。除了身份登录，业务页面脚本事前阻止写请求，不创建业务数据；若阻止必要路径即BLOCKED。调度暂停/恢复是测试发布的独立运行控制动作，仅允许真实前端、精确作业ID与目标状态，记录原状态后逐项恢复。

页面只证明上述基础冒烟，不宣称物料登记、DCC审批、批量导入或完整业务流程E2E完成；本次为测试环境候选发布，未执行业务验收不据此标记正式晋级可用。本次维护修复验收为迁移登记、单SELECT目标前检和真实MySQL准入的9项回归；原业务DDL不变。全量业务验收由来源任务负责。

运行态：同一tag的build-release、publish-test，operation SUCCESS、manifest/sourceCommit/包摘要、远端.env IMAGE_TAG、实际容器镜像name和ID、backend UP、frontend HTTP200、maintenance=false且无opening pending。核迁移台账及备份恢复依据。页面后重新观察运行态，恢复本次暂停作业，再复核。

异常由主agent逐条按release-page-acceptance.md判断。基础必要功能失败、未知影响或版本不符均阻断。外部统计资源失败只有当前必需动作全部通过、请求用途和失败证据明确时才允许PASS_WITH_OBSERVATIONS，保留原始事件数量和未修责任。
