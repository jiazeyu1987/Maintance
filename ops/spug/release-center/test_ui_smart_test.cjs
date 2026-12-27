'use strict';
// Pure renderer and command contract tests. No login, deployment or HTTP fixtures.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { render, command } = require('./ui/smart-test.js');
const entry = fs.readFileSync(__dirname + '/ui/smart-test.html','utf8');
assert.match(entry,/smart-test\.js/);
assert.match(entry,/style\.css/);
assert.doesNotMatch(entry,/src="(?:app|backend-patch|frontend-patch)\.js"/);
const plan = { id:'plan-one', mode:'joint', releaseTag:'baseline', gitCommit:'a'.repeat(40),
  baseGitCommit:'b'.repeat(40), changedFiles:['<img onerror=x>'], modules:['mes'], reasons:[] };
const pack = { releaseTag:'candidate', baseReleaseTag:'baseline', gitCommit:plan.gitCommit,
  mode:'joint', stage:'built', deployments:{}, accepted:{} };
const state = { application:{capabilities:{smartTest:true}, targets:{test:{url:'javascript:alert(1)'}}},
  smartPlans:[plan], smartPatches:[pack], jobs:[] };
const html = () => render(state,{tag:pack.releaseTag});
const enabled = action => new RegExp('<button[^>]*data-smart="'+action+'"(?![^>]*disabled)[^>]*>').test(html());
assert.throws(()=>render({}),/未启用/);
state.jobs=[{action:'smart-test-build',status:'succeeded',releaseTag:pack.releaseTag,
  frontendDelta:{changed:5,reused:2800,removed:8},smartMaven:{rebuilt:['b'],reused:['a','c']}}];
assert.match(html(),/前端更新 5 个文件，复用 2800 个，移除 8 个/);
assert.match(html(),/后端重编 1 个模块，复用 2 个/);
state.jobs=[];
assert.match(html(),/前后端联合/);
assert.match(html(),/旧页面/);
assert.match(html(),/不执行数据库迁移/);
assert.match(html(),/&lt;img/);
assert.doesNotMatch(html(),/<img|javascript:|PROD/);
assert(enabled('analyze') && enabled('build') && enabled('deploy'));
assert(!enabled('accept') && !enabled('restore'));
state.jobs=[{action:'smart-test-analyze',status:'failed',error:'commit drift'}];
assert(!enabled('build'));
assert.match(html(),/重新分析/);
state.jobs=[{action:'smart-test-analyze',status:'succeeded'}];
assert(enabled('build'));
state.jobs=[{action:'smart-test-deploy',status:'failed',target:'test',releaseTag:'older-tag',effectsStarted:true}];
assert(!enabled('deploy') && !enabled('restore'));
state.jobs=[];
for (const mode of ['full','none','unknown']) {
  plan.mode=mode;
  assert(!enabled('build'));
  if (mode==='full') assert.match(html(),/完整发布/);
}
plan.mode='backend';
assert(enabled('build'));
state.jobs=[{action:'build-release',status:'running'}];
assert(!enabled('analyze') && !enabled('build') && !enabled('deploy'));
const job = {id:'JOB-aaaa123456',action:'smart-test-deploy',target:'test',releaseTag:pack.releaseTag,
  effectsStarted:true,status:'failed',error:'<failed>'};
state.jobs=[job];
assert(enabled('restore') && !enabled('deploy'));
assert.match(html(),/&lt;failed&gt;/);
job.smartRestoredBy='JOB-bbbb123456';
assert(!enabled('restore'));
delete job.smartRestoredBy;
job.status='succeeded';
pack.stage='test-deployed';
pack.deployments.test={status:'succeeded',jobId:job.id};
assert(enabled('accept') && enabled('restore') && !enabled('deploy'));
pack.stage='tested';
assert(!enabled('accept'));
const sealed={action:'smart-test-build',id:'JOB-cccc123456',status:'failed',smartSealed:true};
state.jobs=[sealed];
assert(enabled('retry-upload'));
sealed.smartRetryBy='JOB-dddd123456';
assert(!enabled('retry-upload'));
const args = {tag:pack.releaseTag, plan, original:job.id, note:'真实兼容性评审说明', confirmation:'TEST'};
for (const action of ['analyze','build','deploy','restore','accept','retry-upload']) {
  const p=command(action,args,'request-1');
  assert.equal(p.applicationId,'intruoyi');
  assert.equal(p.target,'test');
  assert.equal(p.requestId,'request-1');
  if(action==='build') {
    assert.equal(p.planId,plan.id);
    assert.equal(p.commit,plan.gitCommit);
  }
  if(['deploy','restore','accept'].includes(action)) assert.equal(p.releaseTag,pack.releaseTag);
  if(['deploy','restore'].includes(action)) {
    assert.equal(p.confirmation,'TEST');
    assert.throws(()=>command(action,{...args,confirmation:'PROD'},'request-1'),/TEST/);
  }
  if(['restore','retry-upload'].includes(action)) assert.equal(p.originalJobId,job.id);
  if(action!=='analyze') assert.throws(()=>command(action,{...args,note:'     '},'request-1'),/5/);
}
assert.throws(()=>command('promote-prod',args,'request-1'));
console.log('PASS smart test scope, compatibility review, visibility, escaping, retry and recovery');
