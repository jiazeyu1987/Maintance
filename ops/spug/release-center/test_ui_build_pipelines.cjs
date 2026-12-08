'use strict';
// Rendering unit contracts; no browser E2E, server or release actions.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const storage={getItem:()=>null,setItem(){}};
const context={URLSearchParams,location:{search:'?app=intruoyi'},history:{replaceState(){}},localStorage:storage,sessionStorage:storage,document:{getElementById:()=>({innerHTML:''}),addEventListener(){},querySelector:()=>null},fetch:()=>new Promise(()=>{}),setInterval(){}};
vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'ui/app.js'),'utf8'),context);
const run=s=>vm.runInContext(s,context);
assert.equal(run('buildPipelineResult({})'),'');
context.job={id:'job-1',action:'build-release',status:'running',testPreparation:{status:'prepared'},buildPipelines:{backend:{status:'running',stage:'docker-build-backend',waitingFor:'image-slot',startedAt:'2026-12-08T01:00:00Z'},frontend:{status:'passed',stage:'docker-build-frontend',startedAt:'2026-12-08T01:00:01Z',finishedAt:'2026-12-08T01:01:00Z'}}};
const html=run('buildPipelineResult(job)');
for(const text of ['后端构建','前端构建','运行中','分支完成','等待镜像构建名额','2026-12-08T01:00:00Z','2026-12-08T01:01:00Z','docker-build-backend']) assert(html.includes(text),text);
assert(!html.includes('发布成功'));
run("state={application:{id:'intruoyi',runtimeKind:'remote-intruoyi',capabilities:{}},jobs:[job],packages:[],environments:{}};applicationId='intruoyi';");
const combined=run('logs(true)');assert.match(combined,/后端构建/);assert.match(combined,/前端构建/);assert.match(combined,/备份完成，保持停写/);
for(const [status,label] of [['pending','等待开始'],['failed','失败'],['cancelled','已取消'],['unrecognized','状态未知，请核对']]){
 context.job.buildPipelines.backend={status,stage:'<unsafe-stage>',error:'<unsafe-error>'};
 const value=run('buildPipelineResult(job)');assert(value.includes(label));assert(!value.includes('<unsafe'));assert(value.includes('&lt;unsafe-stage&gt;'));assert(value.includes('&lt;unsafe-error&gt;'));
}
console.log('PASS: independent branch status, waiting, timestamps, logs integration, legacy absence and escaped diagnostics');
