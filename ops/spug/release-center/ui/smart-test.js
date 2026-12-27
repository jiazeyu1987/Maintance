'use strict';

const modes = {
  joint: '前后端联合更新', frontend: '仅更新前端', backend: '仅更新后端',
  full: '需要完整发布', none: '没有变更'
};
const steps = {
  analyze: '分析变更', build: '构建增量包', deploy: '发布到测试服',
  accept: '登记验收结果', restore: '恢复发布前的程序', 'retry-upload': '校验原包并重传 NAS'
};
const statuses = {
  running: '执行中', succeeded: '成功', failed: '失败', interrupted: '已中断',
  built: '已构建', 'test-deployed': '已发布，待验收', tested: '已验收', 'test-restored': '已恢复'
};
const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const badge = (text, color='') => `<span class="badge ${color}">${esc(text)}</span>`;
const row = (label, value) => `<div class="kv"><span>${label}</span><b class="mono">${esc(value || '—')}</b></div>`;
const card = (title, body, extra='') => `<section class="card">
  <div class="cardhead"><h2>${title}</h2>${extra}</div><div class="pad">${body}</div></section>`;
const field = (id, label, value, hint) => `<div class="field"><label for="${id}">${label}</label>
  <textarea class="input" id="${id}" rows="2" placeholder="${hint}">${esc(value)}</textarea></div>`;
const errorBox = text => `<div role="alert" class="errorbox">${esc(text)}</div>`;
const buildable = plan => ['joint','frontend','backend'].includes(plan?.mode);

function command(action, args, requestId) {
  if (!Object.hasOwn(steps, action)) throw Error('不支持的发布操作');
  const payload = {applicationId:'intruoyi', target:'test', requestId};
  if (action === 'analyze') return payload;
  payload.note = (args.note || '').trim();
  if ([...payload.note].length < 5) throw Error('请填写至少 5 个字的评审、操作依据或验收结果');
  if (action === 'build') {
    if (!buildable(args.plan)) throw Error('当前分析结果不能构建增量包');
    payload.planId = args.plan.id;
    payload.commit = args.plan.gitCommit;
  }
  if (['deploy','restore','accept'].includes(action)) {
    if (!args.tag) throw Error('请先选择增量包');
    payload.releaseTag = args.tag;
  }
  if (['retry-upload','restore'].includes(action)) {
    if (!args.original) throw Error('缺少原任务编号');
    payload.originalJobId = args.original;
  }
  if (['deploy','restore'].includes(action)) {
    if (args.confirmation !== 'TEST') throw Error('未确认 TEST，未执行');
    payload.confirmation = 'TEST';
  }
  return payload;
}

function impact(mode) {
  if (mode === 'frontend') return '更新发生变化的静态资源，切换前端时访问会短暂中断。后端保持运行。';
  if (mode === 'joint') return '先切换后端，再切换前端。请确认旧页面兼容新接口，且恢复旧版时两端仍可配合。后端更新期间会暂停访问和写入，重启整个后端。';
  return '发布时会暂停访问和写入，重启整个后端。请确认当前页面兼容新接口。';
}

function analysis(plan, button, review) {
  if (!plan) return card('1　分析变更', '点击“分析变更”，读取测试服正在使用的版本并比较远端 int_main。分析不会发布程序。');
  const list = plan.changedFiles || [];
  const warnings = (plan.reasons || []).map(r => `<div class="notice warn">${esc(r)}</div>`).join('');
  const details = `<details class="migration-plan"><summary>查看 ${list.length} 个变更文件</summary>
    <pre>${esc(list.join('\n'))}</pre></details>`;
  const build = buildable(plan)
    ? `<div class="notice">${impact(plan.mode)} 不执行数据库迁移。</div>
       ${field('review','兼容性评审',review,'说明接口兼容性、业务影响及恢复条件')}
       ${button('build',true)}`
    : plan.mode === 'full'
      ? '<a class="button" href="./?app=intruoyi&amp;page=0">前往完整发布</a>'
      : plan.mode === 'none' ? '没有需要发布的文件。' : errorBox('无法识别分析结果，请重新分析。');
  return card('1　分析与构建',
    row('分析时间', plan.createdAt) + row('测试服主版本', plan.releaseTag) +
    row('起点提交',plan.baseGitCommit) + row('目标提交',plan.gitCommit) +
    row('受影响模块',(plan.modules || []).join('、')) + details + warnings + build,
    badge(modes[plan.mode] || '未知', plan.mode === 'full' ? 'orange' : ''));
}

function packages(state, view, button, jobs) {
  const items = state.smartPatches || [];
  const pack = items.find(p => p.releaseTag === view.tag);
  const choices = items.map(p => `<option value="${esc(p.releaseTag)}" ${p === pack ? 'selected' : ''}>
      ${esc(p.releaseTag)} · ${esc(statuses[p.stage] || p.stage)}</option>`).join('');
  const selector = `<div class="field"><label for="package">增量包</label>
    <select class="input" id="package"><option value="">请选择增量包</option>${choices}</select></div>`;
  if (!pack) return card('2　发布与验收', items.length ? selector : '暂无增量包。构建成功后，请核对版本再发布。');
  const deploy = jobs.find(j => j.action === 'smart-test-deploy' && j.releaseTag === pack.releaseTag &&
    j.target === 'test' && j.effectsStarted && !j.smartRestoredBy);
  const recovery = deploy && pack.stage !== 'test-restored';
  const canAccept = pack.stage === 'test-deployed' && pack.deployments?.test?.status === 'succeeded';
  const url = state.application.targets?.test?.url;
  const link = /^https?:\/\//i.test(url || '') ?
    `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">打开测试服</a>` : '';
  const actions = pack.stage === 'test-restored' ? '' : `
    <div class="notice warn">${impact(pack.mode)} 不执行数据库迁移。恢复仅切回本次发布前的程序，不回退业务数据。</div>
    ${field('note','操作依据或实际验收结果',view.note,'验收前请登录测试服，核对版本并验证变更功能')}
    <div class="actions">${button('deploy',pack.stage === 'built' && !deploy)}
      ${button('accept',canAccept)} ${link}</div>
    ${recovery ? `<p>原发布任务　${esc(deploy.id)}</p>${button('restore',true,deploy.id)}` : ''}`;
  return card('2　发布与验收', selector + row('主版本', pack.baseReleaseTag) +
    row('更新范围',modes[pack.mode]) + row('目标提交', pack.gitCommit) + actions,
    badge(statuses[pack.stage] || pack.stage, pack.stage === 'tested' ? 'green' : ''));
}

function historyTable(jobs, button) {
  if (!jobs.length) return '';
  const rows = jobs.map(j => {
    const action = j.action.slice('smart-test-'.length);
    const failed = ['failed','interrupted'].includes(j.status);
    const retry = action === 'build' && j.status === 'failed' && j.smartSealed && !j.smartRetryBy;
    const delta = j.frontendDelta;
    const maven = j.smartMaven;
    const counts = [
      delta && `前端更新 ${delta.changed} 个文件，复用 ${delta.reused} 个，移除 ${delta.removed} 个`,
      maven && `后端重编 ${maven.rebuilt.length} 个模块，复用 ${maven.reused.length} 个`
    ].filter(Boolean).map(text => `<div>${esc(text)}</div>`).join('');
    const logs = (j.logs || []).map(l => [l.time,l.message].join(' ')).join('\n');
    return `<tr><td>${esc(steps[action] || j.action)}<div class="mono">${esc(j.id)}</div></td>
      <td class="mono">${esc(j.releaseTag || '—')}</td>
      <td>${badge(statuses[j.status] || j.status,failed ? 'red' : j.status === 'succeeded' ? 'green' : '')}</td>
      <td>${esc(j.currentStep || '—')}${counts}${j.error ? errorBox(j.error) : ''}
      ${logs ? `<details><summary>查看日志</summary><pre>${esc(logs)}</pre></details>` : ''}
      ${retry ? button('retry-upload',true,j.id) : ''}</td></tr>`;
  }).join('');
  return card('任务记录', `<div class="database-scroll"><table>
    <thead><tr><th>操作 / 任务编号</th><th>增量包</th><th>状态</th><th>执行情况</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`);
}

function render(state, view={}) {
  if (!state.application?.capabilities?.smartTest) throw Error('当前执行器尚未启用智能增量发布');
  const running = state.jobs.find(j => j.status === 'running');
  const jobs = state.jobs.filter(j => j.action.startsWith('smart-test-'));
  const unresolved = state.jobs.find(j => j.status === 'interrupted' && !j.resolution);
  const latest = jobs.find(j => j.action === 'smart-test-analyze');
  const stale = latest && ['failed','interrupted'].includes(latest.status);
  const failedDeploy = jobs.find(j => j.action === 'smart-test-deploy' && j.target === 'test' && j.effectsStarted &&
    ['failed','interrupted'].includes(j.status) && !j.smartRestoredBy && !j.resolution);
  const button = (action, enabled, original='') => {
    if (stale && action === 'build') enabled = false;
    if (failedDeploy && ['deploy','accept'].includes(action)) enabled = false;
    const active = enabled && !view.submitting && !running && (!unresolved || action === 'restore');
    const css = action === 'restore' ? 'danger' : action === 'accept' ? '' : 'primary';
    return `<button class="${css}" data-smart="${action}" data-original="${esc(original)}"
      ${active ? '' : 'disabled'}>${steps[action]}</button>`;
  };
  const current = running || unresolved;
  return `<div class="heading"><div><h1>智能增量发布</h1>
    <div class="sub">测试服运行版本 → 远端 int_main</div></div>
    <div class="actions"><button id="refresh">刷新状态</button>${button('analyze',true)}</div></div>
    ${view.error ? errorBox(view.error) : ''}
    ${view.message ? `<div class="notice" role="status">${esc(view.message)}</div>` : ''}
    ${current ? `<div class="notice warn">${running ? '任务执行中' : '中断任务待核实'}　${esc(current.id)}　${esc(current.currentStep)}</div>` : ''}
    ${stale ? errorBox('最近一次分析未完成。请查看任务记录并重新分析，之前的方案不能继续构建。') : ''}
    ${failedDeploy ? errorBox('测试服发布未完成，请核实原任务 ' + failedDeploy.id + '，选择增量包 ' + failedDeploy.releaseTag + ' 查看恢复操作。') : ''}
    <div class="grid two">${analysis(state.smartPlans?.[0],button,view.review)}${packages(state,view,button,jobs)}</div>
    ${historyTable(jobs,button)}`;
}

async function api(path, payload) {
  const token = localStorage.getItem('token');
  if (!token) throw Error('请先在 Spug 首页登录');
  const response = await fetch('/release-center/api/applications/intruoyi/' + path, {
    method:payload ? 'POST' : 'GET', cache:'no-store',
    headers:{'Content-Type':'application/json','X-Token':token},
    ...(payload ? {body:JSON.stringify(payload)} : {})
  });
  const result = await response.json();
  if (!response.ok || result.error) throw Error(result.error || '请求失败 ' + response.status);
  return result;
}

function start() {
  const app = document.getElementById('app');
  const view = {};
  let state, reading = false;
  const draw = () => {
    app.innerHTML = state ? render(state,view) :
      errorBox(view.error) + '<div class="actions"><button id="refresh">刷新状态</button><a href="/home">返回 Spug 登录</a></div>';
  };
  async function refresh() {
    if (reading || view.submitting) return;
    reading = true;
    try {
      const next = await api('ui-state');
      if (next.smartPlans?.[0]?.id !== state?.smartPlans?.[0]?.id) view.review = '';
      if (next.smartPatches?.[0]?.releaseTag !== state?.smartPatches?.[0]?.releaseTag) {
        view.tag = next.smartPatches?.[0]?.releaseTag;
        view.note = '';
      }
      state = next;
      draw();
    } catch (e) {
      state = null;
      view.error = e.message;
      draw();
    } finally {
      reading = false;
    }
  }
  app.addEventListener('input', event => {
    if (['review','note'].includes(event.target.id)) view[event.target.id] = event.target.value;
  });
  app.addEventListener('change', event => {
    if (event.target.id !== 'package') return;
    view.tag = event.target.value;
    view.note = '';
    view.error = view.message = '';
    draw();
  });
  app.addEventListener('click', async event => {
    const button = event.target.closest('button');
    if (!button || button.disabled || reading || view.submitting) return;
    view.error = view.message = '';
    if (button.id === 'refresh') return refresh();
    const action = button.dataset.smart;
    const args = {tag:view.tag, original:button.dataset.original, plan:state.smartPlans?.[0],
      note:action === 'build' ? view.review : view.note};
    if (action === 'retry-upload') args.note = window.prompt('请填写重传原包的原因。此次不会重新编译。');
    if (['deploy','restore'].includes(action)) {
      args.confirmation = window.prompt(`${steps[action]}　${view.tag}\n确认操作测试服，请输入 TEST`);
    }
    let payload;
    try {
      const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2,'0')).join('');
      payload = command(action,args,id);
    } catch (e) {
      view.error = e.message;
      draw();
      return;
    }
    view.submitting = true;
    draw();
    try {
      const result = await api('actions/smart-test-' + action,payload);
      view.message = '已提交' + steps[action] + '任务 ' + result.id + '，请查看任务记录。';
      view.note = '';
      if (action === 'build') view.review = '';
    } catch (e) {
      view.error = e.message + '。请先核对任务记录再操作。请求编号 ' + payload.requestId;
    } finally {
      view.submitting = false;
    }
    await refresh();
  });
  refresh();
  setInterval(() => {
    if (state?.jobs.some(j => j.status === 'running') && !app.querySelector('textarea:focus,select:focus,details[open]')) refresh();
  },3000);
}

if (typeof module === 'object' && module.exports) module.exports = {render, command};
else start();
