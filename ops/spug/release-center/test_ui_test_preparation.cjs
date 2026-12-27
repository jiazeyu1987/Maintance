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
const preparationChecked=()=>/id="prepare-test"[^>]*\bchecked\b/.test(run('testPreparationOption()'));
assert(preparationChecked(),'Test preparation must default on for the supported release page');
assert.match(field,/默认勾选/);
assert.match(field,/取消勾选/);
assert.match(field,/构建时提前检查正式服起点/);
assert.match(field,/只读差异预警/);
assert(!/id="early-prod-origin-check" checked/.test(field),'Origin check must default off');
function choosePreparation(checked){
 const box=element('prepare-test');
 Object.assign(box,{id:'prepare-test',checked,dataset:{}});
 listeners.get('change')({target:box});
}
listeners.get('change')({target:{id:'commit',value:'a'.repeat(40),dataset:{}}});
assert(preparationChecked(),'Selecting a commit retains the default');
choosePreparation(false);
listeners.get('change')({target:{id:'early-prod-origin-check',checked:true,dataset:{}}});
assert(!preparationChecked(),'Polling must preserve the opt-out');
assert.match(run('testPreparationOption()'),/id="early-prod-origin-check" checked/);
listeners.get('change')({target:{id:'commit',value:'b'.repeat(40),dataset:{}}});
assert(!preparationChecked()&&!element('prepare-test').checked,'Changing source must not undo an opt-out');
assert.doesNotMatch(run('testPreparationOption()'),/id="early-prod-origin-check" checked/);
choosePreparation(true);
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
async function click(action,checked=preparationChecked(),originCheck=false){
 element('commit').value='a'.repeat(40);element('prepare-test').checked=checked;element('early-prod-origin-check').checked=originCheck;
 context.sent=[];run('api=async (url,payload)=>sent.push({url,payload});refresh=async()=>{};');
 const button={disabled:false,dataset:{action,jobId:'JOB-0123456789'},closest:()=>({querySelector:()=>({value:'用户核对后取消准备'})})};
 run("state.jobs=[{id:'JOB-0123456789',action:'build-release',releaseTag:'tag',status:'succeeded',testPreparation:{status:'prepared'}}]");
 await listeners.get('click')({target:{closest:s=>s==='[data-action]'?button:null}});
 return context.sent;
}
(async()=>{
 let sent=await click('build-release');assert.equal(sent[0].payload.prepareTest,true);
 assert(!('earlyProdOriginCheck' in sent[0].payload));
 choosePreparation(false);
 sent=await click('build-release');assert(!('prepareTest' in sent[0].payload));
 assert(preparationChecked(),'After submission the next build must default to parallel preparation');
 run('state.application.capabilities.parallelTestPreparation=false');
 sent=await click('build-release',true);assert(!('prepareTest' in sent[0].payload));
 run("state.application.capabilities.parallelTestPreparation=true;state.application.runtimeKind='demo'");
 assert.equal(run('testPreparationOption()'),'');
 sent=await click('build-release',true);assert(!('prepareTest' in sent[0].payload));
 run("state.application.runtimeKind='remote-intruoyi'");
 sent=await click('build-release',false,true);assert.equal(sent[0].payload.earlyProdOriginCheck,true);assert(!('prepareTest' in sent[0].payload));
 sent=await click('build-release',true,true);assert.equal(sent[0].payload.prepareTest,true);assert.equal(sent[0].payload.earlyProdOriginCheck,true);
 sent=await click('abort-test-preparation');assert.equal(sent[0].payload.jobId,'JOB-0123456789');assert.equal(sent[0].payload.releaseTag,'tag');assert.equal(sent[0].payload.note,'用户核对后取消准备');
 choosePreparation(false);
 run("applications=[{id:'intruoyi',status:'ready'}];const previous=state;render=()=>{};selectApplication('intruoyi');state=previous");
 assert(preparationChecked(),'New application selection must reset the preparation choice');
 console.log('PASS: default parallel preparation, opt-out, isolated capabilities, status and bound cancellation');
})().catch(e=>{console.error(e);process.exitCode=1;});
