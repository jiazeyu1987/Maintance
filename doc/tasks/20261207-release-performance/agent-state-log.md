# 状态存储子任务

## 当前范围
只修改隔离工作区的 state_store.py 与新增测试，不操作服务器、运行进程或真实状态。

## BDD
- Given 历史包含大文本、重复及无编号记录、未知根字段；When 保存并重启；Then 所有值原样往返。
- Given 已保存历史及共享技术证据对象；When 追加一个日志或深层修改证据；Then 只写变化分区，原对象关系保持。
- Given WAL 读事务、过时写者或中途 SQL 失败；When 保存；Then 读者一致、过时写者拒绝、失败事务回滚且基线不推进。
- Given 旧 SQLite 与执行器互斥锁；When 显式离线迁移；Then 原件保全、等值读回、原子切换，活动锁或失败时拒绝。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。旧格式只读支持明确，写入必须离线迁移。
- 是否从根因和长期维护角度解决：是。普通 dict/list 保持，按实体及日志比较并事务写入；仍有结构扫描成本。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：本地状态持久化重构和离线迁移。
- Preflight check：独立工作区与主任务已创建；真实 SQLite 测试先 RED；只用任务临时数据。
- Blocker：历史不等值、并发覆盖、事务失败或未知格式。
- Verification：RED → GREEN → REGRESSION；真实历史基准由主任务在受保护副本执行。
- Forbidden action：不触碰 live 状态、不自动迁移、不保留静默陈旧的旧表、不替换应用共享对象。
- Evidence：本日志及主任务 execution-log.md。

## 执行记录
- 隔离工作区：C:/SpugHandoff/release/performance-20261207；实现前测试准备中。
- RED: Python -X utf8 -B -m unittest discover -s ops/spug/release-center -p test_state_store_incremental.py -> FAIL；旧实现缺少只读/离线迁移 API、分区表，且过时写者覆盖没有被拒绝。先修正测试自身 SQLite 连接显式 close，避免 Windows 临时文件清理干扰。
- GREEN: Python -X utf8 -B -m unittest test_state_store_incremental -> PASS，11 项，16.45 秒。
- REGRESSION: Python -X utf8 -B -m unittest test_state_store_incremental test_state -> PASS，23 项，28.23 秒；含新增 WAL 一致快照、进程提交前崩溃、迁移 SQL 失败回滚及已有备份禁止覆盖。
- 实现：v2 实体分区、顺序表、独立逐项日志及 generation CAS；缓存只在事务提交后推进，原应用对象不替换。旧 SQLite 的读取保留，save 明确拒绝；显式迁移持 executor.lock、SQLite backup 原件、同事务等值读回并删除旧表，保留 state.pre-v2.sqlite3。
- 迁移命令：Python -X utf8 -B state_store.py --root <离线状态目录> --migrate-sqlite。不得对仍运行的状态目录直接执行；本子任务尚未执行真实迁移。
- 性能边界：save 仍遍历结构；变化 job/package 的非日志文档仍整体序列化。真实历史副本基准由主任务进行，结果决定是否继续分离大型文本。
- BDD: Given 旧格式库且构造异常 traceback 仍存活；When 执行器启动因未迁移失败；Then 进程锁立即释放，可显式离线迁移。
- RED: 两个 executor/fenbeitong_executor 旧库启动释放锁测试分别 FAIL；真实锁重新获取 PermissionError，确认构造失败后句柄泄漏，非 GC 时序推断。
- GREEN: 两个旧库构造失败释放锁测试 -> PASS（0.65 秒）。仅扩大构造初始化 try/except 的持锁保护范围，失败立即 close 后原异常继续抛出，无吞异常。
- REGRESSION: test_state_store_incremental + test_state + test_fenbeitong_release -> PASS，45 项，33.07 秒。
- RED → GREEN：补测环境非字符串键的旧 JSON 转换语义（含碰撞最后值），先 FAIL 后 PASS，消除首版不必要的新约束。
- RED → GREEN：加载后 schema 代次被更改，先 FAIL（旧缓存仍允许写）后 PASS；每次写事务同时核 schema 与 generation。
- 最终 REGRESSION: test_state_store_incremental + test_state + test_fenbeitong_release -> PASS，47 项，26.28 秒；4 个源码/测试文件 UTF-8 重读与 Python compile 检查 PASS，git diff --check PASS。
- 主任务真实副本基准摘要：613 jobs/72 packages，迁移 36.49 秒且等值；现有 job currentStep 更新加日志三次保存 0.905/0.877/0.925 秒，中位 0.905 秒；旧实现中位 21.18 秒。完整报告见 incremental-benchmark.json/legacy-benchmark.json。保留实体+logs 范围，本轮无需增加大文本抽取格式。
- 子任务实现与验证交付主任务，尚未提交、安装或触碰 live 数据；主任务负责全量回归、集成及收尾。
