# 执行记录

GREEN: closeout -> PASS。cleanup-owned-worktree.py --apply精确保存并删除5个派生缓存后，正式清理器全量核6017个受控文件，Git worker exit0，物理路径不存在且登记消失，无残留补删。verify-closeout.py -> PASS：稳定PID66224/createTime匹配、原配置字节及622任务/73包完整历史指纹不变、实际UI HTTP候选摘要正确、实现已融合。任务从ready_for_closeout转completed；本次未运行业务构建/发布，未停止其它任务或8081。新增实际UI入口门禁写入已有release-agent-checklist及experience-index路由。最终记录单独提交，仅本任务文件和共享日志本任务行，保留主区既有无关改动。

GREEN: active UI deployment and installed acceptance -> PASS。身份匹配master HUP后观察到新28个worker，容器内/外HTTP均候选SHA cffa291b…17d1cfe、无新增Nginx错误、原18文件保持；active-ui-deployment.json保存完整回执。verify-installed.py --active-ui-only再次核所有安装源、实际HTTP和部署回执，保留66项已有回归结果，activeUiVerified/spugUiHttpVerified=true。初次15秒未完成的原因仍未知，失败与恢复证据保留。

GREEN: experience-preflight -> PASS，适用本任务缓存精确删除和worktree正式收尾。所有实现已提交并融合6010429f，177项融合及66项安装验证通过、UI实际入口验证通过；本任务验证子进程已结束。仅C:/SpugHandoff/release/pipeline-20261207，Git登记为本任务codex/release-pipeline-20261207，5个ignored缓存与受控源码精确派生匹配、已核无消费者；先私密备份原字节，再逐文件unlink及空目录rmdir，随后正式cleanup_build_worktree全量来源检查、原worker持久身份续办、Git登记与物理路径双验。不删除或停止其它任务资产/8081；未运行主程序业务构建。

GREEN: experience-preflight -> PASS，适用既有候选UI续办。只读核master PID10/startTime11950、/run/nginx.pid及精确argv一致，默认conf正确，容器内/外均旧UI，未发现emerg/alert/crit/error；不能据此断言首次15秒等待未切换的根因。active-ui-resume-plan.json固定原18文件、新候选全部摘要和worker代际；复用现有目录、切换前再核pin，nginx -T确认实际include/alias后只向身份匹配master发送HUP；有界90秒观测新worker代际与内外HTTP候选摘要，失败恢复原配置并核旧HTTP。禁止重启容器或重建候选。

GREEN: installed executor regression -> PASS，实际稳定安装路径优先导入，66项/0fail/0error/0skip，118.826s；API /state包含buildCloseouts，0active/0pending。此轮显式--executor-only，installed-regression.json保留activeUiVerified=false，不冒充实际静态入口验收。

BLOCKER: active UI apply -> 候选目录及所有文件pin核验、nginx -t均通过，但reload退出0后15秒HTTP仍旧UI，未宣称切换成功。异常分支已精确恢复原nginx配置并核HTTP旧SHA764022…68dac，private/…/active-ui/rollback.json两项true；原目录未改、新候选目录保留。正在核真实Nginx master身份和重载原因，禁止盲目重跑创建或重启容器。

GREEN: experience-preflight -> PASS，适用本机18081 Spug静态UI版本切换。已读实际nginx -T include/alias，以当前活动UI SHA764022…68dac和18文件/权限/容器ID/config固定pin生成新版本pipeline-6010429f；候选UI SHA cffa291be45ba3bc6b107d27aaae9945781b1df7a537b149b882df69417d1cfe，本任务Git差分正反向一致、原UI全部测试及新增6断言PASS。只新建独占目录，保留全部旧文件；备份旧目录tar和nginx原件到private/…/active-ui，配置只替换1处include，新locations只替换alias。先nginx -t候选，再原子替换并reload，不重启容器、不改bridge或正式/测试业务服务器；失败按实际配置精确pin恢复原include及HTTP。完整预检active-ui-plan.json。

GREEN: stable executor installation -> PASS。9项本地源码安装完成，原PID69876退出、新PID66224/createTime1796635286.079358从C:/SpugHandoff/release/source稳定路径按原命令/环境启动，身份接口200，622任务/73包历史完整指纹保持、配置原字节保持、其余550文件范围的无关源码pin保持。完整回执installation-result.json；备份在C:/SpugHandoff/release/private/release-pipeline-20261207，不入库。

BLOCKER: 安装态UI HTTP核验 -> 实际18081返回app.js SHA764022920321f928ea8b90ad39d5420483e5df1f3f2fb6c3392b94c0bbf68dac，不等source工件9f015。进一步只读nginx -T证实当前include=/var/lib/intruoyi-spug/releases/dbabf7e/locations.conf，实际alias指向该目录ui；bind源仅为源码包，不是实际静态入口。未把该次失败报告成功。下一步按实际原UI及完整目录pin创建本任务新版本目录，仅应用本任务Git差分、保留旧版本与其它界面内容，再以nginx配置检查和reload生效；不重启Spug或其它服务。

GREEN: experience-preflight -> PASS，适用空闲本机执行器安装。实现提交6010429f且融合结果177项PASS；dryrun已核622任务/73包、0active/0pending、PID69876/createTime1796616290.325044及稳定source路径，配置与历史摘要固定。8个Python候选严格取Git字节；UI仅取本次已提交差分合成，原件a43869…b5c→候选9f01579a54444c10dd3aaf377166ee89e2f18af85e00d13d6997a04ba3077a38，正反向字节一致、原测试及新增6断言PASS。安装脚本仍须停前完成真实ACL/原子替换探针，备份原源码/SQLite/配置与进程环境至受保护private目录，二次核空闲与身份后停本任务执行器；不停止8081或其它任务，按原命令/环境从稳定目录恢复。用户已授权优化，本地安装属于落实范围。

清理前只读发现5个本worktree测试派生pyc。初次默认marshal v4逐字节比较拒绝（对象引用编码不同），进一步核所有co_*字段及code对象完全相等，固定marshal v2无引用编码的完整编译结果逐字节一致。未执行任何缓存，尚未删除；仍要求精确ignored清单、magic/flags/源时间/大小/无尾随/无链接及消费者核验，原字节另存后才允许逐文件删除。

GREEN: 合并结果验证 -> PASS。6010429f718dd8f3757e4e4de1b74f1cbd4a07ac已fast-forward至int_main；同一提交干净隔离目录运行run-regression.py --label merged：release-center167项+portable10项，均0error/0fail/0skip，详见merged-regression.json。原失败运行日志保留。

BLOCKER: installation preflight -> 本机稳定UI原件不等于主仓基线，规范化SHA256=a43869e0347f3826c49f5140a58c604f1407cca8fabb30a8d1ec279bb51f6b5c；其他8项运行Python文件的原版本检查通过，尚未停止/修改执行器。只读查本机Docker挂载证实18081的Spug读取C:/SpugHandoff/release/source/ops/spug，不能当作无用副本覆盖。保留原界面其它差异，仅构造绑定原件摘要和Git已提交UI差分的升级工件，要求正向/反向校验、原UI回归+本任务新增断言、安装后实际HTTP字节核验；不升级其它未同步界面功能或桥接器。这是保留部署差异的受控安装方法，不放宽产品行为或缺失基线检查。

REGRESSION: 主任务组合运行167项，其中165项业务/清理/构建/续办通过，2项因将portable模块放错运行目录而ImportError（原失败日志保留，不能算全套通过）。更正runner按release-center及portable分别运行；在正确ops/spug/portable目录独立运行test_portable test_state_handoff -> 10 PASS/0skip。SCM最后失败观察保护新增3项 -> PASS/0skip；Node test_ui_remote.cjs及git diff --check -> PASS。将融合后在同一提交隔离目录运行修正后的完整组合。

GREEN: experience-preflight -> PASS，适用实现提交与int_main融合。主仓int_main仍0e93744d42b017572a989c2f629fbbb11ea08ce9，暂存为空，全部参与实现/门禁文件在主仓无差异；仅显式暂存本worktree实现和测试/相关门禁文档。未涉及主程序构建或远端操作。未确认的主区历史改动保持。

独立审查：发现jobId-only/resolve-task续办候选门禁、blocked清理worker归属与服务停止、observer退出竞态和finally释放四类问题，交实现代理补失败测试和修正。当前固定Python与实际console执行器均无win32api，test_manage_executor_service导入失败；未跳过或宣称SCM验证通过。不扩范围安装pywin32/注册服务，验证可移植停止判定及现有console真实安装路径，并记录SCM集成验证限制。

GREEN: test_cleanup_scan_budget + test_build_worktree_cleanup -> PASS，12项/0skip，含真实Git工作区、Windows junction、长路径、未知文件和残留恢复。2,000真实临时文件交替三轮扫描基准：旧中位0.1668秒、新0.1040秒；首次旧读7.57秒受冷缓存影响，不能据此宣称70倍或整次发布提速。基准只证明暖缓存小文件场景，真实25,731源码及依赖场景仍需下次发布计时。

隔离worktree创建完成且初始干净，HEAD0e93744d42b017572a989c2f629fbbb11ea08ce9。稳定执行器无活动job；4个关键模块与主仓原始字节差异仅CRLF/LF，规范化后源码一致。未改运行源码。
BDD: 保持完整清理核验并消除重复元数据读取 -> Given 200个真实受控文件，When扫描已提供文件属性，Then逐文件内容仍校验但不再额外lstat每个路径；篡改、未知文件、嵌入Git和生成目录中受控内容仍阻断。
RED: python -X utf8 -B -m unittest test_cleanup_scan_budget -v -> FAIL，200文件产生201次额外lstat，预算<=4；另外2项保护场景通过。改为使用scandir返回的文件属性，不省略内容哈希或未知文件检查。

用户批准进行后续优化。先检查本机发布执行器生命周期与依赖安装；本轮不重新部署业务版本或调整备份频率。前序建议与发布任务均completed。
GREEN: experience-preflight -> PASS，适用本次维护仓独立重构worktree创建。主分支int_main，基线0e93744d42b017572a989c2f629fbbb11ea08ce9，ops/spug/release-center无tracked差异、暂存为空；主区既有大量其他任务改动保持。新目录C:/SpugHandoff/release/pipeline-20261207、分支codex/release-pipeline-20261207仅用于本任务，创建前检查不存在。原生worktree沿用本仓正式清理器与外置证明管理，当前无可复用聊天附件。
BDD: 封存包与清理分离 -> Given 固定提交来源已校验且原包完整封存，When 本地工作区清理仍pending，Then 允许符合条件的后续部署继续但任务仍待收尾，未知清理身份/文件/失败必须明确暴露并阻止错误完成。
BDD: 缓存与并发隔离 -> Given 依赖锁文件/工具链/平台固定且独立本次工作区，When 使用已验证缓存或并行构建，Then 产物合同与来源一致，输入变化不能复用不匹配结果，任一失败不能封包。
