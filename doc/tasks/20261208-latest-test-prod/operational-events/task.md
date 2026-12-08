# 已授权运维事件的发布合同

## Current Status
completed — 同包2026-12-08-19-27-35已在测试服和正式服发布、验收并开放。双镜像、manifest、IMAGE_TAG、UP/200、真实页面和原调度恢复全部通过；Asia/Shanghai与12月9日05:00 ERP事件保持。自有七份遗留工作区和成功构建工作区均已删除、Git登记已移除；端口槽11释放，执行器稳定入口及源码身份核验PASS。最终发布和收尾证据见attempt-35a83ceb/final-release-evidence.json及closeout-verification.json。

## 目标与用户边界
完成父任务同包测试到正式发布；用户明确确认今天设置 DCC_WORKFLOW_ZONE_ID=Asia/Shanghai，并要求保留明早05:00启用ERP同步计划的事件。禁止删除、禁用、提前执行或复制该事件到测试服。正式旧版本及原调度当前正常运行。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否；没有登记合同的差异继续拒绝。
- 是否从根因和长期维护角度解决：是；区分应用结构与明确登记的环境运维对象，同时保存并核对完整结构。
- 是否存在临时补丁或绕过：否；不得只改一个预期hash、覆写原验收记录或放宽全体事件检查。

## 设计评审要点
新增可审计、目标数据库身份绑定的运维事件合同，逐事件核对完整定义和执行元数据。只有已授权精确对象可以单独验证；未登记事件、定义/计划/状态漂移、目标身份不符均拒绝。完整schema与原版本/镜像/台账继续记录和校验；同包应用结构仍必须一致。首版仅准许零APPLY迁移的既有事件保留，不能借此允许DDL差异或迁移改变事件。
实现前还需确定事件执行窗口与部署停写互斥，避免计划到点时被发布影响；缺少可证明的窗口/写者保护即阻塞，不能只解决哈希检查。现行执行器依赖与主线不同，安装必须完整核依赖、空闲、原子替换/ACL、备份与稳定入口，不能热改。

## BDD 与里程碑
1. Given 用户授权且精确登记的目标运维事件，When 零迁移同包晋级，Then 应用结构与测试验收一致、完整目标结构及事件保持。
2. Given 未登记对象、任一字段漂移、错误目标或存在APPLY，When 预检/部署/验收，Then 拒绝且不伪造成功。
3. Given 发布可能跨事件执行窗口或写者无法保护，When 部署准入，Then 在副作用前拒绝。
4. RED -> 最小实现 -> GREEN/REGRESSION；真实只读MySQL核合同；实现提交/融合验证；空闲安装验证；同包正式发布；最终收尾独立提交。

## 经验门禁
- Trigger：已授权正式运维事件造成发布结构差异。
- Preflight check：父任务发布/登录/PowerShell/worktree门禁、来源与用户授权、全量结构比较、精确事件元数据、全部写者与执行窗口、源码/安装依赖闭包。
- Blocker：未知差异、未知写者、窗口不足、验证失败、活动任务或安装来源不明。
- Verification：正常与拒绝BDD、RED/GREEN/回归、真实只读对照；原包双摘要、完整schema与应用schema、事件合同摘要、实际运行和页面证据。
- Forbidden action：不删事件、不复制事件到测试、不修改原包/台账/旧成功记录、不按名称泛忽略事件、不绕过执行窗口与写保护。
- Evidence：本目录execution-log.md及父任务attempt-35a83ceb私密回执。

## 工作区
C:/SpugHandoff/release/mt-operational-events-1208，基于维护主线f064d37bd3a7ef94ab9ccac88934b2207db15b33，分支codex/registered-operational-events-1208；实现a28d1cf8，融合f72ca864。C:/SpugHandoff/release/mt-events-install-1208基于现行核心文件字节完全匹配的2db8d911，分支codex/registered-operational-events-install-1208，提交219577b0已包含于f72ca864并快进到int_main。两树运行run-regression.py，各184项0skip通过；构建命令不适用（执行器源码依赖闭包安装），实际主程序包保持原tag和双摘要。两工作区尚未删除，待同包发布和收尾验证。

## 最终工作区结果
主线最终e4f5acd7与稳定安装af5664b9均已融合int_main；run-regression.py及registration回归两树186项PASS，实际发布与保全PASS。两个维护worktree均已删除、Git无登记，源文件和稳定入口核验PASS。安装/构建命令及原始失败/成功证据保留在本目录；本维护修复未重新构建应用包。
