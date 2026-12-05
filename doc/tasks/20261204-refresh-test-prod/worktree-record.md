# 本任务临时工作区记录

以下仅属于20261204-refresh-test-prod任务链；其他任务目录和控制台不在清理范围。

| 路径 | 固定提交 | 用途和验证 | 新提交/合回 | 删除结果 |
| --- | --- | --- | --- | --- |
| C:/SpugHandoff/release/app-refresh-1204 | 7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8 | 旧候选隔离验证，前端713项；被最新代码指示替代 | 未产生新提交 | 用户授权短暂停止共享esbuild所属前端后，正式清理器按原proof续办PASS；Git登记与物理路径均不存在，原前端已恢复 |
| C:/SpugHandoff/release/mt-refresh-1204 | e798b1bbaaf997a00608b66078767aa36dd8eeb9 | 旧候选维护脚本执行环境 | 未产生新提交 | 正式清理PASS，5641受控文件验证，物理目录/登记均不存在 |
| C:/SpugHandoff/release/app-refresh-1205 | d7a029af8f0f920c486e783ae964cbdc31a736d5 | 最新候选隔离验证；verify-frontend.py与verify-backend.py最终752/280项通过 | 两份测试修正d7a029af8，已FF合回并推送int_main；合并提交在此隔离复验通过 | 原Git删除180秒超时后路径已消失；正式按原proof续办PASS，登记/路径均不存在，slot11已释放 |
| C:/SpugHandoff/release/mt-refresh-1205 | e798b1bbaaf997a00608b66078767aa36dd8eeb9 | 最新候选维护脚本执行环境 | 未产生新提交 | 正式清理PASS，5641受控文件验证，物理目录/登记均不存在 |
| C:/SpugHandoff/release/build/2026-12-05-02-19-52 | d7a029af8f0f920c486e783ae964cbdc31a736d5 | 正式build-release JOB-c5b7e6e42d隔离构建；backend clean package/frontend build-prod/docker封包 | 未产生新提交 | 原清理180秒超时后Git进程完成；正式resolve-task JOB-41fbb6b5b7核验物理目录和Git登记删除，保留原失败 |

本轮命令入口均使用已确认Python3.12的`-X utf8 -B`：`final-d7a029af8/verify-frontend.py`、`verify-backend.py`、`submit-build.py`、`prod-actions.py`与`verify-release.py`。详细编译参数、目标测试类和产物摘要见对应已保存脚本及execution-log.md；未提交源码不进入包。

收口使用`final-d7a029af8/closeout-worktrees.py`调用正式清理器，先验证固定提交、完整文件、归属、进程和已合并分支，再保存外置回执后删除。随后`release-owned-slot.ps1`仅释放app-refresh-1205的slot11/8092/48092，并核其他登记保持。原稳定执行器PID68024及稳定source路径全程保持。
