# 接管正式服页面验收

- 范围：真实登录、用户管理既有数据（20 行/总数 2117）、版本浮层和变更说明；不包含工作台业务回归。
- 绑定：JOB-06e392005d；2026-12-13-20-12-11；源码 aaea81e9a9a3de668905aaf977656e6ffa181a75；包 SHA256 277b80d2c69ad4663151491d402d26e8ff4159e11b95882ec57b66ea5d6bfd2e；manifest SHA256 784ef19874c007f34851f9c66fc0c7d0859515e0af8477bf01a1b10fe37146cf。
- 首次检查因旧验证脚本只接受日期而失败。核固定提交 ReleaseInfoDock.vue，正式文案为“版本 YYYY-MM-DD”。修正验证器而非产品；首次原始证据保持，第二次真实重跑全部必要检查通过，版本/sourceCommit 与绑定相符。
- 第二次原件：C:/SpugHandoff/release/private/latest-followup-1213/prod-2026-12-13-20-12-11-v2/menu-page.private.json 和 PNG，观察窗口起止时间在原件中。

## 全部异常评估

1. 百度 hm.js 连接关闭及对应 console，共 2 条。源码 plugins/tongji/index.ts 证明是路由访问统计；本轮登录、用户页数据、版本说明均成功，无必要请求依赖它。非阻断，产品统计资源连接问题保留。
2. 外部旧头像图片被 ORB 拒绝，1 条。资源为 user/avatar 图片；本轮用户数据表呈现和身份确认成功，图片不参与身份/权限与版本判断。非阻断，头像资源问题保留。
3. workbench/context POST 被事前只读保护阻断，加对应 requestfailed/console，共 3 条。profileWorkbenchTodo/index.ts 表明请求建立工作台查询上下文；本轮不验证工作台，未将其结果列入通过项。用户管理 GET、登录和版本数据完整成功，未执行此 POST。非阻断，限制归属当前验证器，工作台保持未验。

评估：Codex；PASS_WITH_OBSERVATIONS，6 条原始异常全部保留并归因。该结果仅支持本次旧包正式开放，不代替最新 838df3c8 发布验收。
