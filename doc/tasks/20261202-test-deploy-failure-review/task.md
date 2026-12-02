# 本轮测试发布失败原因核查

## Current Status
completed

## Goal
回答用户“这次又是什么原因失败的”，以当前原任务、原始失败记录和相关代码解释本轮失败阶段与证据，不把之前构建超时或日志安装问题混为本轮原因。

## Milestones
- [x] 读取原发布聊天及本地持久任务，确认本轮失败编号和错误。
- [x] 核对相关日志/代码，区分直接失败点、已证实原因与未知项。
- [x] 记录脱敏证据与结论，完成只读核查收口。

## Expected Verification
原任务编号、releaseTag、阶段、错误和时间一致；失败推断有日志/代码依据，当前状态注明读取时间。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否，仅只读分析。
- 是否从根因和长期维护角度解决：是，先核原始证据，未知项明确标记。
- 是否存在临时补丁或绕过：否，不修改发布流程或远端环境。

## 经验门禁
- Trigger：发布失败追问；Preflight check：experience-index命中发布原失败和离线超时证据门禁，先核原任务/manifest/脚本合同；Blocker：原日志不包含足够证据时不得猜测根因；Verification：本地SQLite只读查询、原聊天及原日志交叉核对；Forbidden action：改写失败历史、重试发布、重启或输出凭据；Evidence：execution-log.md及本任务脱敏摘要。
- 前序自有offline-probe-diagnostics任务已completed。本轮不接管其他聊天、不发送消息，不操作正式/测试服务器；如必须远端只读排障，先按server-access文档核准范围。
- 显式UTF-8处理，仅记录本任务文件，不提交其他任务变更。本任务没有实现或行为变更，无BDD/TDD实现要求。

## Findings
- 原任务JOB-de001b6889、版本2026-12-02-16-34-34，18:07:39开始，18:48:19终态failed，阶段technical-login。日志18:46:24进入登录，18:48:04记录失败，耗时40分40秒。
- 原任务technicalVerification中version/upgrade均passed，952条迁移台账、remainingApplyCount=0、backendHealth=UP、frontendHttpStatus=200、maintenance=false。构建与离线Java校验已经通过，本次失败发生在发布后登录验收。
- 原错误为“Real frontend login or its authentication evidence could not be verified”。intruoyi_login._cli丢弃底层stdout/stderr，verify_login再把异常统一变成上述文案；失败分支不生成成功证据JSON。因此无法由现存证据证明首次失败是点击/等待/网络/认证中的哪一项，也不能直接断言是超时。
- 与原时间窗匹配的唯一临时浏览器目录18:46:39创建，仅保留137字节console和0字节初始页面快照；console只有资源ERR_CONNECTION_CLOSED，未保留触发验收失败的异常栈。不能用这一条错误单独认定根因。
- 19:03:31保存的独立真实登录复核（binding.jobId=diagnostic-JOB-de001b6889）通过，authenticated、authenticationResponseObserved、authenticatedShellVisible均true，版本和包SHA绑定原任务。它证明后续真实登录成功，不覆盖原失败记录，不代表正式发布验收已闭合。
- 读取时原任务仍failed，原聊天正在补充独立verify-test技术复核入口。上轮新日志范围为离线Java探针，尚不包含该前端登录链路的异常取证。

## Verification and Closeout
本地SQLite mode=ro、原聊天、原任务文档、真实独立登录证据及已安装登录脚本交叉核对；已安装登录脚本与仓库按换行归一一致。仅增加本任务文档和脱敏摘要，没有新建工作区/进程、没有远端操作或发布重试。底层首次登录失败原因仍未知，已明确向用户说明，不以重新登录成功代替原原因证实。
