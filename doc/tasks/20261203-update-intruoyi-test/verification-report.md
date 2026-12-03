# 测试服发布结果

- 环境：172.30.30.58，入口http://172.30.30.58:8081。
- 版本：2026-12-03-18-44-40；来源：7f5d393e283d00bce4ef25b44c623a9812aeb602，已融合应用int_main。
- 发布：JOB-e769cf9e35 / OP-79ff8ba8544842c22eea，SUCCESS。
- 运行：backend UP、frontend HTTP200、非维护、无opening pending；manifest、.env和实际容器镜像完全对应同包。
- package SHA256：596b13c470a604dfd6eb08807849d29e4134d8e39528aa1b61bbdb26f45851b6。
- manifest SHA256：014f8d19689b414782184693d6ef685ec6d86aaad6617a5ae38ac5a7f6085572。
- 数据库合同：after-migrations、before-backend-open、before-public-open均PASS，每阶段10项；两项新迁移由正式发布器执行，恢复数据库及数据卷原件保留。
- 页面：真实admin登录，9项基础冒烟通过；10条非阻断观察均逐条记录。外部统计/头像资源失败仍未修复，只读拦截的工作台context、签名图片初始化不是已验收业务。排产/下载流水真实空列表，操作日志列表真实2162项；未造数据。
- 调度：原8项启用任务全部恢复，其他28项保持。
- 清理：三处自有临时worktree删除，槽位10释放，稳定执行器未切换或重启。
- 边界：只发布测试服；未进行正式晋级或完整业务E2E。

公开核验：release-result.json、execution-log.md；私密原始证据位于C:/SpugHandoff/release/private/update-test-20261203，含首轮失败和逐条页面评审，不提交凭据或私密原件。

## 最终收尾

audit-closeout.py PASS，见release-result.json。三个自有临时worktree均物理删除且无Git登记，槽位10释放，稳定执行器68024及创建时间/cwd未变。应用修复提交7f5d393e283d00bce4ef25b44c623a9812aeb602已合入int_main并以同一提交验证；维护发布worktree未产生新提交。未改其他任务资源。

构建原任务JOB-f05a5b35d5在封包后清理超时FAILED，原失败保留；正式resolve-task JOB-01193f6b8d验证同一原包并完成清理/NAS后SUCCEEDED。publish-test JOB-e769cf9e35及远端OP-79ff8ba8544842c22eea成功。全程只有releaseTag 2026-12-03-18-44-40，未重编或拼接版本，未执行mark-tested、promote-prod、promote-backup。

验证命令：登记与真实MySQL9项回归、candidate/target预检、test-actions.py snapshot/observe/metadata、final-runtime.py、inspect-deployment.py、真实页面menu-page-check.cjs、scheduler-control.cjs pause/restore、cleanup-owned-worktrees.py、release-slot.ps1、audit-closeout.py。首两轮页面菜单脚本失败原件保留，第三轮9项通过；10条观察逐项评审。原8项定时任务恢复后再次核UP/200及版本、镜像、manifest/.env一致。
