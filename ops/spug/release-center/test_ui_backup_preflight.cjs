const assert = require('node:assert/strict')
const {render} = require('./ui/blue-green.js')
const releaseTag = '2026-12-24-16-42-43'
const state = {application:{capabilities:{blueGreen:true,backupPreflight:true}},
  environments:{test:{releaseTag,baselineStatus:'registered',maintenance:false}},jobs:[]}
assert.match(render(state), /检查备份条件/)
const job = {action:'backup-preflight',releaseTag,id:'JOB-1234567890',status:'running'}
state.jobs.push(job)
assert.match(render(state), /id="backup-check"[^>]*disabled/)
job.status='succeeded'
job.result={status:'BLOCKED',recoveryPointIssued:false,blockers:['COMMON_SNAPSHOT_UNPROVEN','<script>'],
  source:{releaseTag,tables:936,references:{paths:5146,missing:0,unmatchedSizes:3}},
  destination:{freeBytes:2**30}}
const html=render(state)
assert.match(html,/未生成恢复点/)
assert.match(html,/5146/)
assert.match(html,/同一时点/)
assert.doesNotMatch(html,/<script>/)
Object.assign(job.result.source,{
  documents:{batch:{total:12,verified:9,missingRegistration:3},copies:{total:9,verified:9,missingRegistration:0}},
  protected:{versions:894,held:6,unprotected:0}})
job.result.blockers.push('BATCH_ARCHIVE','SIGNATURE_RECOVERY_UNPROVEN')
Object.assign(job.result.source.references,{differentRows:629,unmatchedRows:9,conflictingSizes:454})
job.result.archiveReadback={checked:894,jobId:'JOB-1111111111'}
const evidence=render(state)
assert.match(evidence,/894 个版本与当前源一致/)
assert.match(evidence,/629 条/)
assert.match(evidence,/法律保留 6 个/)
assert.match(evidence,/9 \/ 12/)
assert.match(evidence,/缺少文件登记 3/)
assert.match(evidence,/894 个版本/)
assert.match(evidence,/验签/)
assert.doesNotMatch(evidence,/BATCH_ARCHIVE|SIGNATURE_RECOVERY_UNPROVEN/)
state.application.capabilities.onlineAcquisition=true
assert.match(render(state),/采集全量数据到 .59/)
state.jobs.unshift({id:'JOB-0000000002',action:'online-acquire',status:'succeeded',releaseTag,
 result:{state:'UNSEALED',verifiedFiles:42,recoveryPointIssued:false}})
assert.doesNotMatch(render(state),/采集全量数据到 .59/)
assert.match(render(state),/42 个文件已核对，未封存/)
assert.doesNotMatch(render(state),/id="data-preview"/)
state.application.capabilities.onlineData=true
assert.match(render(state),/id="data-preview"/)
assert.doesNotMatch(render(state),/id="data-restore"/)
const preview={id:'JOB-0abcdef123',action:'data-preview',status:'succeeded',releaseTag,
 payload:{captureJobId:state.jobs[0].id},result:{manifest:{scope:'TEST58_DATA_ONLY',
 captureJobId:state.jobs[0].id,candidateId:'a'.repeat(64),expiresAt:Math.floor(Date.now()/1000)+500,
 tables:936,keys:60,versions:6077,freeBytes:210*2**30,requiredBytes:150*2**30}}}
state.jobs.unshift(preview)
assert.match(render(state),/id="data-restore"/)
assert.match(render(state),/936 张表/)
preview.result.manifest.expiresAt=0
assert.doesNotMatch(render(state),/id="data-restore"/)
preview.result.manifest.expiresAt=Date.now()
state.jobs.unshift({...preview,action:'data-restore',status:'running'})
assert.doesNotMatch(render(state),/id="data-restore"/)
state.jobs[0]={...state.jobs[0],status:'succeeded',id:'JOB-0011223344',result:{
  job:'JOB-0011223344',state:'DATA_VERIFIED',isolated:true,scope:'TEST58_DATA_ONLY',recoveryPointIssued:false}}
state.application.capabilities.isolatedApp=true
assert.match(render(state),/id="app-preview"/)
assert.doesNotMatch(render(state),/id="app-copy"/)
state.jobs.unshift({...preview,action:'app-preview',payload:{restoreJobId:'JOB-0011223344'},
  result:{manifest:{...preview.result.manifest,scope:'TEST58_APP_COPY',restoreJobId:'JOB-0011223344'}}})
assert.match(render(state),/id="app-copy"/)
state.jobs[0].action='app-copy'
state.jobs[0].result={scope:'TEST58_APP_COPY',isolated:true,state:'DATA_VERIFIED',job:preview.id,
  tables:936,rows:39819768,versions:6077}
assert.match(render(state),/id="app-start"/)
state.jobs[0].action='app-start'
state.jobs[0].result={state:'APP_READY',isolated:true}
assert.match(render(state),/仅本机隧道访问/)
state.jobs[0].status='failed'
state.jobs[0].error='APP_BACKEND_EXIT'
assert.match(render(state),/id="app-rebuild"/)
state.jobs[0].error='OTHER'
assert.doesNotMatch(render(state),/id="app-rebuild"/)
state.jobs[0].action='app-rebuild'
state.jobs[0].error='REPLICA_DISK'
assert.match(render(state),/id="app-resume"/)
state.jobs[0].action='app-resume'
state.jobs[0].error='APP_BACKEND_EXIT'
assert.match(render(state),/id="app-retry"/)
assert.doesNotMatch(render(state),/id="app-start"/)
state.jobs.shift()
state.jobs[0].result.isolated=false
assert.doesNotMatch(render(state),/id="app-preview"/)
state.jobs.splice(0,2)
state.application.capabilities.onlineReview=true
assert.match(render(state),/核对封存与恢复材料/)
const latest={id:'JOB-abcdef1234',action:'online-review',releaseTag,status:'succeeded',
 payload:{captureJobId:state.jobs[0].id},result:{state:'BLOCKED',recoveryPointIssued:false,
 captureJobId:state.jobs[0].id,signatureCount:9,versionCount:1,attestation:{state:'ABSENT'},
 missing:[{archiveId:15,state:'MISSING',matches:0}],waveIssues:[{fileIds:[1,2],bytes:99,status:'CONSISTENT'}],
 elapsedMs:1234,bindingSha256:'0'.repeat(64)}}
state.jobs.unshift(latest)
assert.doesNotMatch(render(state),/采集内 WAV 结构/)
latest.result.waveInventory={total:1703,invalid:1702,headerLonger:1702,consistent:1,notWave:0,registeredInvalid:1691,unregistered:12}
latest.result.signatureFiles={signatures:9,source:9,image:9,copy:8,complete:8}
assert.match(render(state),/采集内 WAV 结构/)
assert.match(render(state),/1703 个对象/)
assert.match(render(state),/结构异常 1702/)
assert.match(render(state),/受控副本 8/)
assert.match(render(state),/三项齐全 8 \/ 9/)
assert.match(render(state),/仍需独立验签/)
assert.doesNotMatch(render(state), /已登记待审核/)
const rows=[{archiveId:15,caseId:'EDHR-20260528-015',status:'PENDING',binding:{source:'TEST58'}},
 {archiveId:21,status:'BUSINESS'},{archiveId:22,status:'CHANGED'}, {archiveId:23,status:'INVALID'},
 {archiveId:24,status:'REJECTED'},{archiveId:25,status:'HISTORICAL_TEST',ticket:'<img>'}]
for (const item of [latest,job]) {
  item.result.archiveReview=rows
  const view=render(state)
  assert.match(view,/已登记待审核/)
  assert.match(view,/EDHR-20260528-015/)
  assert.match(view,/缺件原因未查明/)
  assert.match(view,/按业务风险处理/)
  assert.match(view,/已审核确认/)
  assert.match(view,/事实变化/)
  assert.match(view,/审核材料无效/)
  assert.match(view,/审核驳回/)
  assert.match(view,/下载归档异常审核清单/)
  assert.match(view,/封存批记录的文件核对未通过/)
  assert.doesNotMatch(view,/<img>/)
  delete item.result.archiveReview
}
assert.match(render(state),/缺少独立托管/)
assert.match(render(state),/档案 15/)
assert.match(render(state),/1.234 秒/)
assert.doesNotMatch(render(state),/actions\/restore/)
latest.result.captureJobId='JOB-0000000003'
assert.doesNotMatch(render(state),/档案 15/)
state.jobs.shift()
state.jobs.shift()
job.releaseTag='2026-12-23-22-03-26'
assert.doesNotMatch(render(state),/5146/)
assert.doesNotMatch(render(state),/id="archive-replica"/)
state.application.capabilities.archiveReplica=true
state.jobs.unshift({action:'archive-replica',releaseTag,status:'failed',id:'JOB-abcdef0123',canResumeArchive:true})
assert.match(render(state),/续传原归档副本/)
state.jobs[0].canResumeArchive=false
assert.doesNotMatch(render(state),/续传原归档副本/)
state.jobs.shift()
assert.match(render(state),/id="archive-replica"/)
state.jobs.unshift({action:'archive-replica',releaseTag,status:'succeeded',id:'JOB-abc1234567',
  result:{versions:894,checked:894,elapsedMs:23456,recoveryPointIssued:false}})
assert.match(render(state),/894 个版本已逐一回读/)
assert.doesNotMatch(render(state),/id="archive-replica"/)
console.log('backup preflight UI PASS')
