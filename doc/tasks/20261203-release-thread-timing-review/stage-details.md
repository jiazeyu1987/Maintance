# 最新发布包阶段明细

版本 2026-12-02-22-39-51。时间均为 UTC+8。

按 job createdAt 至 finishedAt 计算，步骤按相邻 Step 日志分段；包含等待、日志和检查开销，不是纯 CPU 时间。步骤前的调度开销单列；页面验证可能与 job 重叠，不能额外相加。

## build-release / JOB-0737a74061

2026-12-02-22-35-36 → 2026-12-03-00-19-28；总计 103分52秒；状态 failed。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 67秒 |
| check-committed-release-contract | 0分32秒 |
| capture-saved-gxp-mode | 1分52秒 |
| check-local-build-storage | 0分28秒 |
| authenticate-package-storage | 0分32秒 |
| freeze-source | 8分20秒 |
| migration-policy-and-history | 1分45秒 |
| compile-backend | 14分4秒 |
| install-frontend-dependencies | 5分17秒 |
| compile-frontend | 14分51秒 |
| build-complete-images | 18分17秒 |
| verify-image-release-identity | 0分41秒 |
| verify-packaged-backend-contract | 2分18秒 |
| export-original-package | 6分22秒 |
| publish-original-package-to-nas | 27分26秒 |

## resolve-task / JOB-895ad6b3f6

2026-12-03-00-27-04 → 2026-12-03-00-30-56；总计 3分52秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 77秒 |
| verify-original-sealed-package | 1分7秒 |
| republish-original-package-to-nas | 1分28秒 |

## check-prerequisites / JOB-c3c88a210c

2026-12-03-00-33-08 → 2026-12-03-00-39-16；总计 6分8秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 71秒 |
| 发布包原件及全部摘要 | 0分35秒 |
| NAS 发布目录认证及读写 | 0分38秒 |
| 所选操作的流程前置条件 | 0分36秒 |
| SSH、SCP 工具及连接配置 | 0分31秒 |
| 测试服：SSH、程序版本与数据库状态读取 | 0分38秒 |
| 测试服：前后端健康与维护状态 | 0分32秒 |
| 测试服：发布空间与资源前置条件 | 0分58秒 |
| 目标起点、迁移计划与已验证升级路径 | 0分29秒 |

## publish-test / JOB-95ecb3f957

2026-12-03-00-45-33 → 2026-12-03-01-27-31；总计 41分58秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 77秒 |
| verify-package | 0分26秒 |
| check-target-origin | 1分59秒 |
| check-migration-plan | 1分8秒 |
| prepare-original-package | 1分36秒 |
| check-executor-acceptance-ingress | 1分31秒 |
| remote-deploy-starting-side-effects | 29分26秒 |
| technical-version | 0分40秒 |
| technical-upgrade | 1分17秒 |
| technical-login | 2分38秒 |

## check-prerequisites / JOB-d46f726d3a

2026-12-03-08-14-13 → 2026-12-03-08-24-48；总计 10分35秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 193秒 |
| 发布包原件及全部摘要 | 2分44秒 |
| NAS 发布目录认证及读写 | 0分52秒 |
| 所选操作的流程前置条件 | 0分32秒 |
| SSH、SCP 工具及连接配置 | 0分32秒 |
| 正式服：SSH、程序版本与数据库状态读取 | 0分45秒 |
| 正式服：前后端健康与维护状态 | 0分30秒 |
| 正式服：发布空间与资源前置条件 | 0分55秒 |
| 目标起点、迁移计划与已验证升级路径 | 0分32秒 |

## promote-prod / JOB-d518e78825

2026-12-03-08-27-26 → 2026-12-03-08-42-08；总计 14分42秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 60秒 |
| verify-package | 0分41秒 |
| check-target-origin | 1分42秒 |
| check-migration-plan | 0分44秒 |
| prepare-original-package | 1分22秒 |
| check-executor-acceptance-ingress | 1分33秒 |
| remote-deploy-starting-side-effects | 4分23秒 |
| technical-version | 0分50秒 |
| technical-upgrade | 1分5秒 |
| technical-login | 1分22秒 |

## accept-prod / JOB-f914e35d37

2026-12-03-08-42-33 → 2026-12-03-08-52-11；总计 9分38秒；状态 succeeded。

| 步骤 | 耗时 |
|---|---:|
| 首个步骤前调度与准备 | 79秒 |
| verify-package | 0分27秒 |
| technical-version | 0分48秒 |
| technical-upgrade | 1分18秒 |
| technical-login | 1分8秒 |
| open-business | 4分38秒 |
