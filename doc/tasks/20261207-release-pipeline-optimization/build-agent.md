# 构建子任务

目标：独立Docker角色上下文，避免两个镜像都传输jar和前端；持久化编译/依赖/上下文/每镜像步骤耗时。本轮不并行编译：现executor.run超时不保证后代结束，step写currentStep不完整持锁，需要独立受控进程方案及内存准入。

隔离目录C:/SpugHandoff/release/pipeline-20261207，固定基线0e93744d42b017572a989c2f629fbbb11ea08ce9；只修改该区实现/测试，不运行业务构建、不安装或操作远端。

BDD: 角色上下文 -> Given jar/前端/nginx与版本信息，When准备后端和前端Docker上下文，Then每个上下文仅含该角色必要文件，来源字节完整，两个Docker构建命令指向独立目录。
BDD: 持久计时 -> Given发布job及可持久保存的执行器，When某子步骤完成或抛异常，Then持久记录起止和单调耗时，失败仍抛出，不将重叠步骤简单相加，错误原文不写计时字段。

RED: python -X utf8 -B -m unittest test_build_stages -> FAIL，新增模块build_stages不存在，真实exit1，未运行外部构建。
GREEN实现：新增build_stages.py，仅使用本次产物构造backend/frontend独立上下文；每个Docker build只接收自身目录，后端artifact guard指向其app.jar。编译、依赖安装、上下文准备和各镜像构建独立记录buildTimings；状态变更与save位于同一executor.lock，不保存异常原文；原异常向上传播，持久化失败不得继续。
首次组合回归失败：test_build_recurrence_guards的SimpleNamespace缺真实执行器lock，更新fixture使用RLock并适配新上下文路径；同时补实际build调用选择独立context的断言，未放松产物合同检查。
GREEN/REGRESSION: python -X utf8 -B -m unittest test_build_stages test_intruoyi_build test_build_recurrence_guards -> 37项PASS，0失败/0跳过，约6.2秒。验证包括真实临时文件上下文、持久JSON起止状态、失败传播、重复步骤历史及初始/末端保存失败拒绝。

只读统计上一轮真实build-context：jar510515791字节、前端38516577、nginx3295、版本1216。两次旧共享上下文载荷逻辑合计1098073758字节，独立上下文合计549036879字节，约减半。此为文件载荷统计，不代表Docker实际网络传输或构建耗时减半；未重建业务镜像。

现有install_frontend已是同卷hardlink+冻结锁+integrity缓存，每次builder只执行一次；第二次安装来自独立源码验证工作区。没有复用跨任务可变node_modules。并行编译需要进程树取消、资源准入和单一状态协调，未在本轮冒险加入。实现尚未由本子任务提交/安装，交由主代理集成。

安装辅助准备（未执行）：主任务目录新增install-pipeline.py和verify-installed.py。显式--commit必须等于主仓HEAD，从Git对象读取9个运行文件白名单，包括新增build_stages.py/build_cleanup_state.py和UI app.js；Python用compile，JS用node --check标准输入。固定原执行器PID69876/create1796616290.325044，规范化比较已核基线0e93744d42b017572a989c2f629fbbb11ea08ce9。原件/私密配置/SQLite快照及进程环境只保存在受保护private目录，不打印环境。
安装路径保留停进程前ACL与原子替换探针、活动任务/待清理拒绝、停止前再核源码/历史、逐文件原件和安装字节、配置原字节不变、无关源码pin保持、稳定目录启动与监听归属验证。无SQLite迁移，无配置修改，无备份预算/频率改变。--apply才会创建安装备份并执行停机安装，当前未调用任何模式。
安装态验证器从指定提交提取测试fixture到临时目录，以实际安装路径优先导入模块，验证目标文件精确字节及四组相关回归。导入验证器不应当执行，须在主代理安装后运行明确--commit。
Portable核查：export_local.py第49行左右copytree(root/source,out/source)仅排除pycache/pyc，新运行模块会随已安装source自动包含，无固定Python文件白名单。隔离区python -X utf8 -B -m unittest test_portable test_state_handoff实际10项PASS，0失败/0跳过；这是打包合同回归，不是实际含秘密的导出操作。
