'use strict';
// Rendering and event contracts only: no server or release actions are executed.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const elements=new Map(),listeners=new Map(),stored=new Map();
const element=id=>{if(!elements.has(id))elements.set(id,{innerHTML:'',value:'',checked:false});return elements.get(id);};
const storage={getItem:k=>stored.get(k)||null,setItem:(k,v)=>stored.set(k,v)};
const context={URLSearchParams,location:{search:'?app=intruoyi'},history:{replaceState(){}},localStorage:storage,sessionStorage:storage,document:{getElementById:element,addEventListener:(n,f)=>listeners.set(n,f),querySelector:()=>null},fetch:()=>new Promise(()=>{}),setInterval(){},crypto:{randomUUID:()=> 'request-ui-123'}};
vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'ui/app.js'),'utf8'),context);
const run=s=>vm.runInContext(s,context);
run("state={application:{id:'intruoyi',runtimeKind:'remote-intruoyi',capabilities:{parallelTestPreparation:true,earlyProdOriginCheck:true,buildRelease:true}},jobs:[],packages:[],environments:{}};applicationId='intruoyi';");
const field=run('testPreparationOption()');
assert.match(field,/构建时提前停写并备份测试服/);
assert.match(field,/保持停写/);
assert(!/\bchecked\b/.test(field),'Early stop must require an explicit selection');
assert.match(field,/构建时提前检查正式服起点/);
assert.match(field,/只读差异预警/);
assert(!/id="early-prod-origin-check" checked/.test(field),'Origin check must default off');
listeners.get('change')({target:{id:'prepare-test',checked:true,dataset:{}}});
listeners.get('change')({target:{id:'early-prod-origin-check',checked:true,dataset:{}}});
assert.match(run('testPreparationOption()'),/\bchecked\b/,'Polling must preserve the current explicit selection');
listeners.get('change')({target:{id:'commit',value:'b'.repeat(40),dataset:{}}});
assert(!/\bchecked\b/.test(run('testPreparationOption()')),'A new source must require a new explicit selection');
listeners.get('change')({target:{id:'early-prod-origin-check',checked:true,dataset:{}}});
run('state.application.capabilities.parallelTestPreparation=false');
assert.doesNotMatch(run('testPreparationOption()'),/id="prepare-test"/);
run('state.application.capabilities.earlyProdOriginCheck=false');
assert.equal(run('testPreparationOption()'),'');
 run('state.application.capabilities.earlyProdOriginCheck=true');
run('state.application.capabilities.parallelTestPreparation=true');
for(const status of ['preparing','prepared','aborted','recovery-required','deployed']){
 context.job={id:'JOB-0123456789',action:'build-release',status:'succeeded',testPreparation:{status,error:'<unsafe>'}};
 const html=run('testPreparationResult(job)');
 assert.match(html,/本地构建/);assert.match(html,/测试服准备/);
 assert(!html.includes('<unsafe>'));
 assert.equal(html.includes('data-action="abort-test-preparation"'),['prepared','recovery-required'].includes(status));
}
context.job={id:'JOB-0123456789',action:'build-release',status:'running',testPreparation:{status:'prepared'}};
assert(!run('testPreparationResult(job)').includes('data-action="abort-test-preparation"'));
context.job.status='interrupted';context.job.testPreparation.status='recovery-required';
assert.match(run('testPreparationResult(job)'),/核对后取消准备/);
context.job={id:'JOB-0123456789',action:'build-release',status:'failed',testPreparation:{status:'not-started',noTargetEffects:true}};
const notStarted=run('testPreparationResult(job)');
assert.match(notStarted,/准备未开始/);
assert.match(notStarted,/只读预检未通过/);
assert.match(notStarted,/未停止测试服，无需恢复/);
assert(!notStarted.includes('data-action="abort-test-preparation"'));
assert(!notStarted.includes('保持停写'));
async function click(action,checked=false,originCheck=false){
 element('commit').value='a'.repeat(40);element('prepare-test').checked=checked;element('early-prod-origin-check').checked=originCheck;
 context.sent=[];run('api=async (url,payload)=>sent.push({url,payload});refresh=async()=>{};');
 const button={disabled:false,dataset:{action,jobId:'JOB-0123456789'},closest:()=>({querySelector:()=>({value:'用户核对后取消准备'})})};
 run("state.jobs=[{id:'JOB-0123456789',action:'build-release',releaseTag:'tag',status:'succeeded',testPreparation:{status:'prepared'}}]");
 await listeners.get('click')({target:{closest:s=>s==='[data-action]'?button:null}});
 return context.sent;
}
(async()=>{
 let sent=await click('build-release');assert(!('prepareTest' in sent[0].payload));
 sent=await click('build-release',true);assert.equal(sent[0].payload.prepareTest,true);
 sent=await click('build-release',false,true);assert.equal(sent[0].payload.earlyProdOriginCheck,true);assert(!('prepareTest' in sent[0].payload));
 sent=await click('build-release',true,true);assert.equal(sent[0].payload.prepareTest,true);assert.equal(sent[0].payload.earlyProdOriginCheck,true);
 sent=await click('abort-test-preparation');assert.equal(sent[0].payload.jobId,'JOB-0123456789');assert.equal(sent[0].payload.releaseTag,'tag');assert.equal(sent[0].payload.note,'用户核对后取消准备');
 console.log('PASS: explicit opt-in, split status, escaped diagnostics and bound cancellation UI contracts');
})().catch(e=>{console.error(e);process.exitCode=1;});
