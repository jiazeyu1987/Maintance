GREEN: experience-preflight -> PASS；固定候选37193baa、新建自有目录，范围与门禁见父任务。先复验失败项，不改写旧报告。

## 续办审计第2轮
上一轮分类为 progress：更新到37193baa并实际复现2项静态回归失败，改变了发布门禁结论。当前继续核远端新提交及可独立处理的浏览器安装；不按旧失败宣称新候选全套失败，不修改应用业务规则。经验门禁沿用本任务固定提交、验证失败不得发布、保留原始日志和仅操作自有进程约束。

远端fetch成功，origin/int_main仍为37193baa。官方Playwright 1.60.0安装器通过直连下载固定v1223，进程/原日志见browser-install-process.json；同时在新工作区独立安装锁定前端依赖，不共享node_modules。为一次提供当前候选完整修复证据，继续运行候选前后端变更相关回归；这些仅为验证，不放行后续构建部署。Java输出显式UTF-8，旧报告保持原提交和原字节。

本轮等待证据：工具会话53185（browser installer PID51848）、90673（独立pnpm安装）、48397（backend validate.py）均已重新poll确认活跃。浏览器本次临时目录playwright-download-wPRyNp内zip达到10693910字节且mtime刚更新；前端1119项全部缓存命中、已导入496项；后端编译仍执行中。后续必须继续原会话，不因观察超时重启；前端安装完成后运行validate.py frontend。当前仍有2项已确认的源码回归门禁，尚不具备发布条件。

## 续办审计第3轮
上一轮分类为 progress + verified wait：已启动并确认三项独立验证进程实际运行，未放行发布。此轮首轮poll确认原会话90673、48397、53185仍活跃，前端导入已到851/1119。继续原操作直至终态，不将真实下载或验证等待误判为无可推进动作；源码回归门禁依然保持。

GREEN: 独立前端依赖安装 -> PASS，1119项缓存命中、0下载，363.7秒，原会话90673退出0。
RED: validate.py frontend -> FAIL，64文件482测试，452通过30失败0跳过；通知24、DCC签名2、排产静态2、缺浏览器2。原会话26162退出1，报告和原日志摘要已写入frontend-result.json；collect-regression-failures.py提取30项实际失败，未覆盖旧候选证据。

RED: validate.py backend -> FAIL，33类911项，909通过2断言失败0错误0跳过；PQC nextPatrolUsesLastActualQuantityAcrossProcesses及时间线shouldUseEventGrainWorkbenchAndHistoryFiltersWithoutReviewStatus仍失败。原会话48397退出1；H2/批记录90项和排产工单84项已全部通过。后端完整当前证据见backend-result.json/backend-failures.json。浏览器安装仍属原会话53185，未宣称依赖已解决。

## 续办审计第4轮
上一轮分类progress：当前候选前后端完整变更相关回归均获得终态与独立失败清单。此轮重新fetch，远端仍37193baa；原浏览器会话53185仍活跃，官方进度20%。已向用户请求明确剩余应用仓修复的归属（由本任务接手提交，或用户在上游继续修复），等待回答期间仅只读定位业务断言及跟踪原安装，不改应用业务语义、不发布。此请求用于修复分工，发布授权本身保持有效。

只读定位：PQC数量来源变更提交为ac766e2f3；时间线实际失败在测试第99行旧planned_quantity_snapshot字符串，当前XML以erp_fixed_quantity_snapshot及FrozenProductionQuantityCeiling片段计算，WORKBENCH/HISTORY前序断言已通过。定位已补入remaining-regressions.md，不通过修改产品恢复旧逻辑或删除断言绕过门禁。

## 续办审计第5轮
上一轮分类progress + verified wait：定位两个后端真实失败原因及对应来源变更，原浏览器下载持续写入。此轮原会话53185仍活跃、下载30989220字节且mtime实时更新；继续同一官方安装，不取消重启。预备verify-browser-tests.py只在安装成功回执存在后运行两个受影响文件，不把局部通过冒称全部前端通过。应用仓修复分工问题仍待用户回答。

网络新证据改变下一动作：curl严格TLS经代理访问cdn.playwright.dev失败，直连该域返回官方307到storage.googleapis.com/chrome-for-testing-public/148.0.7778.96/win64/chrome-headless-shell-win64.zip；官方目标经代理HEAD 200、Range GET 206下载1048576字节耗时7.23秒。安装器coreBundle.js 7959/7975逐跳读取getProxyForUrl并支持NO_PROXY。因此改用仅CDN直连、官方目标经代理的进程级路由，不修改下载来源、版本、证书校验或全局代理。
GREEN: experience-preflight -> PASS；允许停止本任务自启安装进程，仅按browser-install-process.json精确命令/PID/创建时间验证所属进程树；保留直连原日志与失败/主动取消回执，不因超时重启。新的路线证据是本次调整依据。

直连安装已按精确身份停止：主PID51848/createTime1796647811.936612及子PID55268/createTime1796647812.2796268；原会话53185退出1、实际安装器exitCode15，1423.63秒，见browser-install-direct-cancel.json与原result。新官方安装会话78994/PID55472，以独立routed日志/回执运行。下载分域路由已奏效，112.4MiB浏览器主体完成下载解压；等待配套FFmpeg，尚未提前标安装PASS。

GREEN: official routed install -> PASS，原会话78994退出0，376.67秒，v1223可执行文件存在，FFmpeg/Winldd完成，见browser-install-routed-result.json。
GREEN: verify-browser-tests.py -> PASS，原会话85815退出0，两文件9项通过0失败0跳过，原日志SHA256 fbc0841a0aa2d28fea6fc6b96b883379e9b0de6beca579bd407eba067d3afdc4；仅解除原2项环境失败，不覆盖完整回归中其它28项源码失败。后端仍2项断言失败。
BLOCKER: final remote revalidation -> fetch及独立ls-remote均报schannel TLS握手失败。组合命令末尾rev-parse的退出0不能作为fetch成功；本机HEAD/origin均37193baa仅为本地状态，本轮较早fetch成功时远端确为此提交，最后时刻远端未知。
BLOCKER: goal audit -> 同一源码回归问题在本次恢复后已连续至少5轮确认。独立可处理的依赖安装和复验均完成，所有自有验证会话终态。应用仓修复分工问题仍未回答，需用户回复或上游新修复才能推进；不继续无意义轮询，不发布、不清理失败工作区、不提交失败任务。归档网络经验至release-build-preflight-lessons，experience-index和release-agent-checklist同步入口，UTF-8读回通过。

用户回复正在另一台电脑复现前端，并要求后端失败测试名称和运行命令。已从本候选实际backend-failures.json/frontend-result.json提取两个JUnit方法及四个前端文件，提供PowerShell可执行的定向复现命令；明确时间线真实失败为第99行planned_quantity_snapshot断言，PQC为第109行1与101不符。仅交付复现信息，不修改应用源码或重新执行发布。
