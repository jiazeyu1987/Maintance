# 执行器准备状态与准入记录

## BDD
- Given 一个已持久记录的测试服准备点，When 新构建、注册、无关发布或resolve-task请求到达，Then 拒绝，原记录保持。
- Given 同包构建和准备均成功，When 测试发布或测试发布预检请求到达，Then 绑定原build身份并实际核验停止态恢复点；不同包和未知准备状态拒绝。
- Given 构建失败且尚无部署副作用，When 显式取消准备，Then 只在远端原身份回执和实际UP/HTTP200/原写保护状态证明后释放本地预约，原失败历史保持。
- Given 测试服因准备而停止，When 预检运行，Then 展示prepared-stopped，不把原origin的历史健康伪装成当前健康。

## RED
命令：Python312 python.exe -X utf8 -B -m unittest test_executor_test_preparation。
首次8项测试失败（13个子断言错误）：尚无test_preparation_owner/check_test_preparation_admission/abort_test_preparation。
增加预检场景后9项中1项失败：尚无preparation_observation。

## GREEN / REGRESSION
同一命令9项通过。
python.exe -X utf8 -B -m unittest test_executor_test_preparation test_intruoyi_build test_release_precheck test_technical_verification：66项通过。
初次既有回归暴露仅含environments的历史测试构造缺packages；修正runtime_manifest可在没有候选集合时维持旧行为后通过。
增加test_release_recovery后：84项通过，0失败。tarfile既有DeprecationWarning保留。
git diff --check（本子任务3个代码/测试文件）通过。

## 边界
纯本地执行器/隔离单元测试，不是远端停写或恢复验收。未运行SSH、未操作服务器、未安装执行器、未提交或融合。远端准备/guard与父线程transport实现仍须联合回归。

## 未知结果续办与失败收尾补充
BDD：Given 原构建准备已持久化且远端操作已终态，When inspect-interruption读取原operationId/jobId，Then 仅返回取消准备准入证据，不把停写准备按close-build核销；未知回执保持unknown，不重放。
RED：新增停止态检查场景复现原逻辑disposition=close-build；GREEN：改为preparation-cancel-required。既有inspect-operation精确读取保留，新增核operation action与test目标。
BDD：Given 自动或显式取消回执，When 原服务健康但fingerprint不符，Then 拒绝释放本地预约；只有原状态完整恢复才追加resolution，原构建失败状态与error保持。
RED：缺validate_aborted_preparation helper导致导入失败；GREEN：统一helper要求原releaseTag/fingerprint/schema/ledger/images及实际健康/写保护状态一致，保存abortResult和resolution但不改失败历史。父线程自动取消复用此helper。
完整prepared预检场景实际调用release_precheck.execute，确认使用验证后的origin规划，显示prepared-stopped/currentHealth=not-claimed，未调用普通observe。
最终本子任务回归：python.exe -X utf8 -B -m unittest test_executor_test_preparation test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery -> 113项通过，0失败；其中新文件13项。

## 取消恢复与部署回执续办补充
BDD：Given 数据库解除停写或原容器启动已经实际完成但响应丢失，When 显式再次取消准备，Then 依据持久releasing/released、starting/restored意图和实际原容器身份续办，不重复启动；身份漂移或最终写围栏变化必须拒绝。
RED：三项故障注入均复现原实现永久拒绝（原容器StartedAt变化、已解除围栏）；额外prepare围栏回执丢失、停止态HTTP版本缺失、健康检查期间写围栏漂移均分别复现失败。
GREEN：abortProgress逐步保存意图与回执，准确读取原容器/数据库；已声明但未完成绑定交由远端rollback_incomplete_binding验证后逆向搬移，完整bound或SQL证据仍禁止取消；最终再核所有原服务身份、UP、HTTP200、写保护和原fingerprint/schema/ledger/版本。
BDD：Given 唯一绑定发布在迁移前失败，When 取消已实际恢复原件，Then 原publish及之前取消失败均追加preparation-aborted resolution，保留失败状态与error；内部原发布身份存job.preparationOriginalJobId，保持原请求payload不变以支持requestId幂等。
RED：原实现拒绝任何effectsStarted发布取消，且取消调用只传build身份；GREEN：选择唯一未核销failed/interrupted原publish，将其originalJobId传远端严格阶段校验，成功后才核销相关失败。
BDD：Given 远端部署成功而客户端断线，When 原publish显式reconcile，Then 核原operation回执、实际镜像/版本/迁移/写状态后释放准备，再执行技术验证；技术验证失败时原中断历史和总体失败仍保持。
RED：准入拒绝reconcile、原owner仍prepared；GREEN：exact binding准入且证据核实后owner转deployed，移除运行时准备绑定，技术检查不再错误核验已消费恢复点。
严格noTargetEffects终态not-started可解除本地预约，不能调用取消伪造恢复。
REGRESSION：Python312 -X utf8 -B -m unittest test_executor_test_preparation test_preparation_abort_resume test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery -> 142项PASS；新故障注入复用生命周期夹具，移除重复导入套件后计数减少。git diff --check本子任务文件PASS。纯本地临时文件和边界故障注入，不代表服务器验收；无SSH、无服务器写入。
最后准入审查补充：同包retry原仅认capture-not-sealed，现对preparation-aborted要求原publish/原build/包三方binding相同、同一已验证abort回执与resolver、实际UP/HTTP200/开放写状态；错误binding拒绝。发布未到remote claim时，通过额外originalBuildJobId精确授权原build取消，有deployment/cancelledDeployment owner时仍只认原publish。prepared_test_origin统一调用Runtime.prepared_origin完整回执检查，verify-test-preparation加入只读中断核对集合。三项新增场景先RED，再GREEN；最终同命令145项PASS，diff检查PASS。所有子任务代码稳定，可交父任务联合回归。
