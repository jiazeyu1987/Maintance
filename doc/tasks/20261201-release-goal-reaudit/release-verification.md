# 224109版本两服发布验收

2026-12-02完成。测试58与正式57均运行同一发布包2026-12-01-22-41-09，源码fec078e9710bbed783330f0072c84939f66512ca。

## 结果

- 测试部署JOB-33a050e49f、正式晋级JOB-5df9b4f437、正式开放JOB-3fa7be536f均成功；对应远端操作已成功且worker停止。
- manifest、包摘要、IMAGE_TAG、实际backend/frontend镜像一致；两服health UP、HTTP200、非维护，开放及备份来源绑定pending均false，数据库只读保护已正常解除。
- 两服schema摘要一致。迁移后、prospective-readiness、后端开放前与公开入口开放前均完整9项数据库合同通过；迁移前selected范围未冒充完整就绪。
- 真实登录、排产既有列表、工艺与损耗菜单导航、操作日志20行既有记录、版本与变更说明、打印助手票据和认证iframe通过。未执行物理打印或完整业务E2E。
- 测试原8项、正式原7项调度经真实页面精确恢复并读回；其他原暂停任务保持。

## 异常与修复

- 应用新增3份SQL最初缺发布登记，由IntRuoyi提交fec078e97修复；独立登记5项测试、实际951迁移/1309产物解析及两服三项真实前置检查通过后才构建。
- 原build JOB-16c5544442在封包后清理worktree超时，失败记录保留。正式绑定原包续办JOB-ab65b0ca88成功完成清理核验及NAS上传，未重新编译或混包。
- 测试菜单首次脚本错误定位未显示的单子菜单父节点，原失败证据保留；按实际“系统管理→操作日志”修正私密定位器后完整重跑通过，未改产品。
- 页面统计脚本连接失败、外部头像502及事前非必要工作台context拦截逐项评审为PASS_WITH_OBSERVATIONS；完整原始事件保留，不能理解为所有资源无异常。
- 正式正常启动窗口健康探测短暂URLError已保留，原进程正常完成启动，最终UP/200。

## 执行与收尾

构建输入来自专属worktree：C:/SpugHandoff/release/app-reaudit-20261201及C:/SpugHandoff/release/build/2026-12-01-22-41-09，固定fec提交，不含主工作区脏文件。构建使用actions.py action build-release；原包续办resolve-task；同包check-prerequisites、publish-test、promote-prod、accept-prod依序执行。测试发布器技术验收后自动置tested，未重复mark-tested。

验证命令为显式tag/完整commit的menu-page-check.cjs、print-page-check.cjs；scheduler-control-startupfix.cjs执行逐服pause/restore；final-runtime.py与prod-final-runtime.py核远端真实镜像；finalize-evidence.py核6成功任务、10轮页面评审、全部合同与清理证明。

两专属worktree无新提交，已删除物理目录和Git登记；稳定执行器PID66112及原source路径保持。维护仓其他任务修改未纳入提交。任务由ready_for_closeout转completed。

正式沿用已确认独立外部恢复策略，本次不宣称重采正式全量备份。未补造业务数据，未部署59，未修改公司NAS挂载。原始凭据/受保护日志保存在私密目录，不进入Git。

机器可读结果见release-result.json，逐轮页面检查及异常归因见page-acceptance.json，完整过程见execution-log.md。
