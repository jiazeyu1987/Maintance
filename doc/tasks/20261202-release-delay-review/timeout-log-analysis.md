# 两次离线校验超时的日志分析

## 结论
Docker 宿主日志仍然存在，已关联到两次失败的原探针容器。先前“原现场没有分段证据”的判断仅适用于发布器自己的证据目录，不能扩展为宿主日志也不存在。

两次启动请求均在45秒总截止前返回。第一次启动耗时较长，第二次启动约5.4秒完成后，又等待约39.3秒才取消退出等待。现有证据不支持把两次失败统一归因于“Docker启动超过45秒”。准确范围是启动加执行/退出等待整体超时；Java当时的具体执行位置和退出码仍缺原始证据。

## 原容器时间线
下表使用相对耗时；原始UTC时间保存在JSON证据中。

| 原job | 容器ID前缀 | start请求到返回 | start返回到wait连接取消 | 后续 |
|---|---|---:|---:|---|
| JOB-69d4039fda | c4c02c691b57 | 24.742秒 | 19.787秒 | 发起force删除，之后shim断开 |
| JOB-cbaf2b6a32 | 2dee7cd7d6bb | 5.385秒 | 39.335秒 | shim在取消前约69毫秒断开，随后force删除 |

第二次shim断开与45秒截止几乎重合，缺少退出码与Java输出，不能把它确定为正常完成、崩溃、被信号终止或退出通知竞态。

## 可用日志和关联方法
- `C:/SpugHandoff/release/state/state.sqlite3`：mode=ro读取原job的步骤时间与超时摘要。
- `C:/Users/D01021/AppData/Local/Docker/log/host/com.docker.backend.exe.log`：原job的technical-evidence挂载目录与容器ID相邻出现，建立job到容器的绑定。
- `C:/Users/D01021/AppData/Local/Docker/log/vm/init.log`：原容器start、attach、wait、context canceled、force delete及containerd shim事件。
- `C:/Users/D01021/AppData/Local/Docker/log/host/monitor.log.20261202-174530.427`：另一侧API时序和挂载告警，与VM时间线交叉核对。
- `docker-timeout-evidence.json`：保存上述三类日志中绑定两只原容器的132条日志片段，包含原路径和行号，避免轮转后失去证据；未收集凭据或配置全文。

## 不能当作根因的线索
- `hostPathOfVolume ... failed, skipping bind`：失败窗口有此告警，但后续5.547秒成功诊断及新探针成功诊断也有相同告警，因此不能单凭该文字判定本次挂载失败。
- 内核中发现3条超过120秒阻塞记录，按当前uptime估算均属于2026-11-23，不能归因于本次2026-12-02失败。扫描未找到与本次对应的OOM/磁盘I/O错误记录；这不等同排除所有资源问题。
- 有界`docker events`查询两段原失败UTC窗口均返回0条；不能以无返回证明当时没有容器事件。
- 两个原technical-evidence目录只剩source-configuration，探针目录、原report及原Java stdout/stderr没有保留。后来诊断的stdout/stderr属于新运行，不能冒充原失败现场。

## 修复和剩余取证边界
已安装修复分离start120秒与wait45秒，并在删除前记录状态与时序。它改善预算和可观测性，但原始Java线程卡点仍不能从现存日志恢复。若后续再现，需在删除原探针前保留受保护的stdout/stderr、退出状态，以及条件允许时的Java线程信息，才能继续定位执行或退出等待的根因。本核查没有修改探针、重跑构建或重启Docker。
