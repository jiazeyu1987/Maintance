

## 2026-12-03 update-intruoyi-test 发布收尾
- 需求：更新IntRuoyi最新代码并仅发布测试服。
- 执行：同步origin/int_main，补齐两迁移登记/物料目标前检并9项回归；修复提交7f5d393e融合主线；固定同包构建、清理超时后的正式续办、目标准入、publish-test、真实页面和运行态验收、8项调度恢复、三处自有工作区清理和槽位释放。
- 结果：测试58的2026-12-03-18-44-40成功，UP/200、manifest/.env/实际镜像一致，9项页面基础冒烟通过并逐条保留10观察。构建和前两次页面脚本失败原件保留。未执行正式/备份晋级，未声称完整业务E2E。
- 证据：doc/tasks/20261203-update-intruoyi-test/verification-report.md、release-result.json、execution-log.md。任务completed，最终记录独立提交。
