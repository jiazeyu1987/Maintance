# 构建进程与失败收口审阅

- 范围：本机辅助进程生命周期、依赖安装异常、测试服准备线程的 join 合同；没有执行真实应用构建、服务器命令或发布。
- 工作区：`C:/SpugHandoff/release/dev-parallel-build-1208`。
- 基线：`0593bf992aafd99aa1d3f739339bfab38b583efc`。本子任务未提交，由主任务统一验证、集成和收口。

## BDD 与 TDD 证据

- BDD: 受管构建命令 -> Given 真实命令创建持续写入的孙进程；When 命令超时或调用方日志持久化异常；Then 返回前所有所属后代进程结束，心跳文件停止变化。
- BDD: Windows 服务解释器 -> Given 执行器以 pythonservice.exe 运行且已登记 pythonExecutable；When 启动构建 supervisor；Then 使用已登记 python.exe，不能误启动服务宿主。
- BDD: 准备线程收口 -> Given 测试服准备线程尚未结束；When 本地构建状态持久化失败或发生 BaseException；Then 先 join 已启动准备线程，再把异常传给调用方。
- RED: `python -X utf8 -B -m unittest test_build_processes` -> FAIL，3 个新 helper 尚不存在的错误和 1 个 finish 在持久化失败后提前返回的断言失败。
- GREEN: 初始 4 个测试通过，实际 Windows 子进程覆盖 stdin、环境变量、返回值、脱敏、超时和异常后的后代回收。
- RED: `test_base_exception_still_finishes_test_preparation` -> FAIL，SystemExit 跳过 finish；改为捕获 BaseException 后通过。
- RED: `test_service_uses_registered_python_not_service_host` -> FAIL，错误启动 pythonservice.exe 导致 WinError 2；共用已有 build_python 门禁后通过。
- 新增 install_frontend 集成测试首次被并发开发中尚未落盘的 build_resources import 阻塞。资源模块落盘后实际执行通过：Windows .cmd 启动实际子孙进程，读取 env，并在日志写失败后回收后代。此项不宣称具有独立有效 RED。
- REGRESSION: `python -X utf8 -B -m unittest test_build_processes test_parallel_test_build test_intruoyi_build test_build_stages test_build_pipelines` -> PASS，52 tests / 3.858s。
- 最终 REGRESSION（含新增嵌套 Job 用例与资源门禁）：`python -X utf8 -B -m unittest test_build_processes test_parallel_test_build test_intruoyi_build test_build_stages test_build_pipelines test_build_resources` -> PASS，63 tests / 4.042s；`git diff --check` -> PASS。
- Python 固定为 `C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14/python.exe`。

## 实现与审阅结论

- 新增 build_processes：Windows 专属 Job Object 先绑定 Python supervisor，再通过 stdin 发送执行指令，避免 cmd.exe 在绑定前创建后代的竞态；所有正常或异常退出均终止 Job 并等待活动进程归零。Job 设置 KILL_ON_JOB_CLOSE，嵌套 Job 由真实 Windows 测试覆盖。
- 非 Windows 使用独立 session/process group，发送 SIGKILL 后等待进程组消失，15 秒无法确认则明确失败；本次真实验证环境为 Windows，未宣称 Linux 平台验收。Docker CLI 的后代回收不等同于 Docker daemon 内部构建任务终止验收，本次没有真实应用镜像构建超时演练。
- install_frontend 使用相同受管生命周期并接收 env，日志或 reader 异常不能留下 pnpm/Node；原有完整私密诊断及只输出进度计数的合同不变。
- parallel_test_build.finish 将 join 放到 finally，持久化失败不再遗留准备线程；外层 BaseException 也进入 finish。
- 保持全局 executor.run 行为不变，只有构建动作接入新 helper。
- 已向主任务指出 Runtime.call 和主流程 job/state 修改需同锁保护；该修复由主任务负责。
- 已审阅 build_pipelines 的取消、镜像槽及 join 路径；两支全部 join 后才可进入镜像验证/封包，失败不会进入后续封包和清理路径。

## 子进程 Python 缓存修复

- 根因：嵌套 Job 集成测试启动的 Python 缺少 `-B`，导入本任务新模块时生成了单一 ignored 文件 `ops/spug/release-center/__pycache__/build_processes.cpython-312.pyc`。所有本测试文件启动的子 Python 已补 `-B`，不修改正式清理器。
- REGRESSION: `python -X utf8 -B -m unittest test_build_processes` -> PASS，8 tests / 3.134s。
- 已阅读 `docs/worktree-memory.md` 的 Python 缓存门禁，按精确文件核验 magic、flags=0、源时间/大小、路径及各级祖先无链接、marshal 无尾随数据，并递归比较重编译后全部非 callable 的 `co_*` 字段及嵌套常量类型和值，结果一致。直接 `marshal.dumps` 字节不相同（引用/驻留编码差异），已保留此事实，未以部分字段比对冒充完整来源证明。
- 外部原字节备份与证据：`C:/SpugHandoff/release/parallel-build-pipelines-1208-evidence/build_processes.cpython-312.pyc`、同目录 `generated-cache-proof.json`。
- 源 SHA256：`10860baec2542d4c4a046a66b13116322e7cece1d29449f86f02efccf2cc517d`；缓存 SHA256：`a9327b0073727572eb41173ab8e6b136431c11683f1ab4eccd4a2d64906f8814`。
- BLOCKER: experience-preflight -> 当前源文件尚未提交/未融合，缓存门禁明确要求此时保留；因此尚未 unlink 缓存。主任务实现提交并融合后，复核 Git 来源、无消费者及字节身份，再精确 unlink 单一缓存并更新外部回执。
