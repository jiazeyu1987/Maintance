'use strict';
// Pure rendering contract checks. Fixture snapshots do not execute HTTP or releases.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'ui/app.js'),'utf8');
function harness(){
 const elements=new Map(),stored=new Map(),listeners=new Map();
 const element=id=>{if(!elements.has(id))elements.set(id,{innerHTML:'',textContent:'',disabled:false});return elements.get(id);};
 const storage={getItem:key=>stored.has(key)?stored.get(key):null,setItem:(key,value)=>stored.set(key,value)};
 const context={URLSearchParams,location:{search:'?app=intruoyi'},history:{replaceState:()=>{}},localStorage:storage,sessionStorage:storage,document:{getElementById:element,addEventListener:(name,callback,capture)=>listeners.set(name,{callback,capture}),querySelector:()=>null},fetch:()=>new Promise(()=>{}),setInterval:()=>{},crypto:{randomUUID:()=>''}};
 vm.createContext(context);vm.runInContext(source,context);
 return {dispatch:(name,target)=>listeners.get(name).callback({target}),listener:name=>listeners.get(name),set:snapshot=>{context.inputSnapshot=snapshot;vm.runInContext("state=inputSnapshot;applicationId=state.application.id;applications=[{id:applicationId,name:state.application.name,status:'ready',scope:'scope fixture'}];selected=state.packages[0]?.releaseTag||'';",context);},render:page=>{vm.runInContext(`page=${page};render();`,context);return element('app').innerHTML;},evaluate:expression=>vm.runInContext(expression,context)};
}
const candidate={releaseTag:'candidate',gitCommit:'a'.repeat(40),packageSha256:'package-hash',manifestSha256:'manifest-hash',stage:'function-passed',baseline:false,rehearsals:[]};
const recoveryProof=(tag=candidate.releaseTag,packageSha256=candidate.packageSha256,manifestSha256=candidate.manifestSha256)=>({
 version:'ProductionRecoveryProof/v1',status:'PASSED',releaseTag:tag,packageSha256,manifestSha256,
 sourceFingerprint:'source-fingerprint',targetFingerprint:'isolated-target-fingerprint',targetConfigRef:'isolated-target',
 backup:{state:'SUCCEEDED',backupKind:'FULL',recoveryPointRef:'point-123',chainDigest:'chain-digest',
  archiveReadback:{status:'PASSED',allMembersVerified:true}},
 cleanup:{confirmed:true,planDigest:'cleanup-digest',confirmedDigest:'cleanup-digest'},
 restore:{state:'SUCCEEDED',recoveryPointRef:'point-123',targetFingerprint:'isolated-target-fingerprint'},
 checks:{database:'PASSED',objects:'PASSED',versionConfig:'PASSED',backendHealth:'UP',frontendHttpStatus:200,keyBusinessPages:'PASSED'},
 expiresAt:'2099-12-16T08:00:00Z'
});
const remote={deploymentBlocks:{candidate:{}},application:{id:'intruoyi',name:'IntRuoyi',runtimeKind:'remote-intruoyi',repo:'E:/IntRuoyi',targets:{test:{label:'实际测试服 .58',url:'http://test.example.invalid'},prod:{label:'实际正式服 .57',url:'http://prod.example.invalid',acceptanceUrl:'http://accept.example.invalid/private'},backup:{label:'实际备用服 .59',url:'http://backup.example.invalid'},rehearsal:{label:'独立验证机',url:'http://verify.example.invalid'}},capabilities:{initializeBaseline:false,auditBaseline:false,registerTargets:true,buildRelease:true,prepareRehearsal:false},capabilityReasons:{prepareRehearsal:'尚未配置真实隔离目标'},packageStoragePath:'E:/ReleasePackages',nasPath:'//nas/releases'},packages:[candidate],jobs:[],environments:{test:{releaseTag:'baseline-test',baselineStatus:'registered',maintenance:false,observedAt:'2026-10-21T20:00:00+08:00',backendHealth:'UP',frontendHttpStatus:200,migrationCount:3,imageIds:{backend:'sha256:backend',frontend:'sha256:frontend'},schemaSha256:'schema-hash',fingerprint:'fingerprint'},prod:{releaseTag:'baseline-prod',baselineStatus:'registered',maintenance:true},backup:{error:'SSH read refused',maintenanceUnknown:true}}};
const h=harness();h.set(remote);
assert.match(h.evaluate(`buildCloseout({buildWorktreeCleanup:{status:'pending'}})`),/清理中/);
assert.match(h.evaluate(`buildCloseout({buildWorktreeCleanup:{status:'blocked',reason:'unknown-source'}})`),/unknown-source/);
assert.match(h.evaluate(`buildCloseout({buildWorktreeCleanup:{status:'passed'}})`),/清理完成/);
assert.match(h.evaluate(`buildJobBadge({status:'succeeded',sealedPackage:{},buildWorktreeCleanup:{status:'pending'}})`),/待收尾/);
assert.match(h.evaluate(`buildJobBadge({status:'failed',sealedPackage:{},buildWorktreeCleanup:{status:'pending'}})`),/执行失败/);
assert.match(h.evaluate(`buildJobBadge({status:'succeeded',sealedPackage:{},buildWorktreeCleanup:{status:'blocked'}})`),/收尾受阻/);
const resourceReport=h.evaluate(`cleanupResult({id:'JOB-0123456789',action:'accept-backup',status:'succeeded',postReleaseCleanup:{status:'failed',environments:{test:{status:'failed',removed:[{kind:'container'}],retained:[{reason:'恢复点引用'}],bytes:1024,error:'clean failed'}}}})`);
assert.match(resourceReport,/恢复点引用/);assert.match(resourceReport,/clean failed/);
assert.match(resourceReport,/retry-release-cleanup/);assert.match(resourceReport,/容器/);
const direct=harness();direct.set(JSON.parse(JSON.stringify({...remote,application:{...remote.application,
 releaseWorkflow:{version:'direct-three-server-v1',productionRecovery:'external'}},packages:[{...candidate,stage:'tested'}]})));
assert(/data-action="promote-prod" disabled/.test(direct.render(5)),'Production promotion stays blocked until the bound recovery proof exists');
assert(direct.render(5).includes('晋级前正式服保护点与隔离恢复演练'));
assert(!direct.render(5).includes('data-action="production-recovery"'),'No working recovery controls without a configured backend');
direct.evaluate(`state.environments.prod.fingerprint='source';state.environments.prod.maintenance=false;
 state.environments.test.releaseTag=selected;
 state.application.productionRecoverySelection={mode:'skip-validation',releaseTag:selected,packageSha256:pkg().packageSha256,
 manifestSha256:pkg().manifestSha256,sourceFingerprint:'source',sourceReleaseTag:'baseline-prod',normalBackupRef:'backup-12345'}`);
assert(!/data-action="promote-prod" disabled/.test(direct.render(5)), 'Bound optional checks permit promotion');
assert.match(direct.render(5),/本次不执行备份完整性验证和隔离恢复演练/);
assert.match(direct.render(5),/backup-12345/);
direct.evaluate("state.environments.prod.fingerprint='changed'");
assert(/data-action="promote-prod" disabled/.test(direct.render(5)));
direct.evaluate("delete state.application.productionRecoverySelection;state.environments.prod={releaseTag:'baseline-prod',baselineStatus:'registered',maintenance:true};state.environments.test.releaseTag='baseline-test'");
const protection=harness();
protection.set(JSON.parse(JSON.stringify({...remote,application:{...remote.application,capabilities:{productionRecovery:true},
 releaseWorkflow:{version:'direct-three-server-v1',productionRecovery:'external'}},packages:[{...candidate,stage:'tested'}]})));
assert(protection.render(5).includes('data-backup-kind="FULL"'));
assert(protection.render(5).includes('data-backup-kind="INCREMENTAL"'));
assert(!protection.render(4).includes('data-action="production-recovery"'));
protection.evaluate("state.deploymentBlocks.candidate={'promote-prod':'STALE_RELEASE：候选包已落后'}");
assert(!protection.render(5).includes('data-step="start"'),'Do not create a production backup for a stale release');
protection.evaluate("state.deploymentBlocks.candidate={'promote-prod':'PRODUCTION_RECOVERY_REQUIRED：缺少保护点'}");
assert(protection.render(5).includes('data-step="start"'),'A missing proof is the reason for starting this workflow');
protection.evaluate("pkg().stage='test-deployed'");
assert(!protection.render(5).includes('data-step="start"'),'An untested candidate cannot start a backup');
const preview={planDigest:'a'.repeat(64),objects:[{kind:'volume',name:'test-vol',bytes:42},{kind:'container',name:'<wo&rk>'}],
 retained:['指纹归档','<NAS>'],expiresAt:'2099-01-01T00:00:00Z'};
const workflow={workflowId:'workflow123',releaseTag:'candidate',packageSha256:candidate.packageSha256,manifestSha256:candidate.manifestSha256,
 sourceConfigRef:'prod1',targetConfigRef:'target1',state:'AWAITING_CONFIRMATION',backupKind:'FULL',backupOperationId:'backup1',preview};
protection.evaluate(`pkg().stage='tested';pkg().productionRecoveryWorkflow=${JSON.stringify(workflow)}`);
const awaiting=protection.render(5);
for(const expected of ['workflow123','prod1','target1','backup1','test-vol','42','&lt;wo&amp;rk&gt;','指纹归档','&lt;NAS&gt;',preview.planDigest,preview.expiresAt,'data-step="confirm"','data-step="refresh"'])
 assert(awaiting.includes(expected),`Missing protection field ${expected}`);
assert(!awaiting.includes('data-step="start"')&&!awaiting.includes('<wo&rk>'));
protection.evaluate("state.jobs.push({id:'JOB-lost',releaseTag:'candidate',action:'production-recovery',workflowId:'workflow123',status:'interrupted'})");
assert(protection.render(5).includes('data-step="refresh"'),'An interrupted workflow must remain queryable');
assert(!protection.render(5).includes('data-step="confirm"'));
protection.evaluate("state.jobs.at(-1).workflowId='other'");
assert(!protection.render(5).includes('data-step="refresh"'));
protection.evaluate("state.jobs.pop()");
protection.evaluate("state.deploymentBlocks.candidate={'promote-prod':'RELEASE_ALREADY_DEPLOYED：已上线'}");
assert(!protection.render(5).includes('data-step="confirm"'),'A deployed version cannot dispatch new cleanup');
assert(protection.render(5).includes('data-step="refresh"'));
protection.evaluate("state.deploymentBlocks.candidate={}");
protection.evaluate("pkg().productionRecoveryWorkflow.preview.objects=[]");
assert(protection.render(5).includes('目标为空')&&protection.render(5).includes('data-step="confirm"'));
for(const change of ['preview.expiresAt="2000-01-01T00:00:00Z"','preview.objects=[{}]','preview.retained=[]','preview.planDigest="short"','targetConfigRef=""','state="UNKNOWN"','state="FAILED"','state="BACKUP_RUNNING"','state="OTHER"','manifestSha256="other"']){
 protection.evaluate(`pkg().productionRecoveryWorkflow=${JSON.stringify(workflow)};pkg().productionRecoveryWorkflow.${change}`);
 assert(!protection.render(5).includes('data-step="confirm"'),change);
 assert(!protection.render(5).includes('data-step="start"'),change);
}
protection.evaluate(`pkg().productionRecoveryWorkflow=${JSON.stringify(workflow)};pkg().productionRecovery=${JSON.stringify(recoveryProof())}`);
assert(/data-action="promote-prod" disabled/.test(protection.render(5)),'Active recovery invalidates older proof');
protection.evaluate("pkg().productionRecoveryWorkflow.state='PASSED';delete pkg().productionRecovery");
assert(/data-action="promote-prod" disabled/.test(protection.render(5)),'PASSED state cannot replace the proof');
assert(!protection.render(5).includes('data-step="refresh"'),'A passed workflow has no refresh command');
protection.evaluate(`pkg().productionRecovery=${JSON.stringify(recoveryProof())};pkg().productionRecovery.expiresAt='2000-01-01T00:00:00Z'`);
assert(/data-action="promote-prod" disabled/.test(protection.render(5)),'Expired proof cannot open promotion');
assert(protection.render(5).includes('data-step="start"'),'A new backup can replace an expired proof');
protection.evaluate("pkg().productionRecoveryWorkflow.state='UNKNOWN';pkg().productionRecoveryWorkflow.errorCode='<untrusted>'");
protection.evaluate("delete pkg().productionRecovery;pkg().productionRecoveryWorkflow.admissionRejected=true");
assert(!protection.render(5).includes('data-step="start"'));
protection.evaluate("pkg().productionRecoveryWorkflow.state='FAILED'");
assert(protection.render(5).includes('data-step="start"'));
protection.evaluate("pkg().productionRecoveryWorkflow.state='UNKNOWN'");
assert(protection.render(5).includes('&lt;untrusted&gt;'));
assert(protection.render(5).includes('data-step="refresh"'));
protection.evaluate("delete pkg().productionRecoveryWorkflow;state.packages.push({...pkg(),releaseTag:'other',productionRecoveryWorkflow:{state:'VERIFYING'}})");
assert(!protection.render(5).includes('data-step="start"'),'Only one package owns the recovery lease at a time');
assert(protection.render(5).includes('other'));
protection.evaluate("state.packages.pop();state.application.capabilities.productionRecovery=false;state.application.capabilityReasons={productionRecovery:'missing <configuration>'}");
assert(protection.render(5).includes('missing &lt;configuration&gt;'));
assert(!protection.render(5).includes('data-action="production-recovery"'));
console.log('Recovery actions require a tested package, configured service and current isolated target preview');
assert(!direct.evaluate('flow(3)').includes('隔离升级验证'),'Direct workflow has four main steps');
assert(direct.render(3).includes('进入正式服发布'),'Test page leads directly to production');
assert(direct.render(5).includes('正式服保护点与隔离恢复演练'),'Promotion order names the independent recovery rehearsal first');
assert(!direct.evaluate('technicalResults(pkg())').includes('独立验证机'),'Optional rehearsal is not a mandatory target result');
assert(direct.render(4).includes('可选'),'Retained rehearsal management is explicitly optional');
direct.evaluate("state.packages[0].stage='rehearsal-passed'");
assert(/data-action="promote-prod" disabled/.test(direct.render(5)),'A retained optional upgrade rehearsal cannot replace the recovery proof');
direct.evaluate(`state.packages[0].productionRecovery=${JSON.stringify(recoveryProof())}`);
assert(/data-action="promote-prod" disabled/.test(direct.render(5)),'A standalone proof cannot bypass the workflow');
function closeWorkflow(page) {
 page.evaluate(`pkg().productionRecoveryWorkflow={...${JSON.stringify(workflow)},state:'PASSED'};pkg().productionRecovery.workflowId=pkg().productionRecoveryWorkflow.workflowId`);
}
closeWorkflow(direct);
assert(!/data-action="promote-prod" disabled/.test(direct.render(5)),'A bound server proof and clear server ordering decision enable promotion');
assert(direct.render(5).includes('NAS 清单 / 独立读回'));
assert(direct.render(5).includes('数据库'));
assert(direct.render(5).includes('正式来源指纹'));
assert(direct.render(5).includes('恢复链摘要'));
direct.evaluate("state.packages[0].productionRecovery.cleanup.planDigest='<img src=x onerror=alert(1)>'");
const unsafeProof=direct.render(5);
assert(unsafeProof.includes('&lt;img src=x onerror=alert(1)&gt;'));
assert(!unsafeProof.includes('<img src=x onerror=alert(1)>'));
direct.evaluate("state.application.capabilities.releaseRecovery=true;state.jobs=[{id:'external-prod',action:'promote-prod',target:'prod',releaseTag:'candidate',status:'failed',effectsStarted:true,workflowPolicy:{recoveryMode:'external'},originState:{releaseTag:'old'}}];state.packages[0].outcomes={prod:{deployment:{jobId:'external-prod',status:'failed'}}}");
const externalRecovery=direct.evaluate('recoveryPanel()');
assert(externalRecovery.includes('独立备份与恢复'));
assert(!externalRecovery.includes('data-action="recover-release"'),'External production recovery cannot expose a fabricated Spug restore');
for(let page=0;page<9;page++){
 const html=h.render(page);
 assert(!html.includes('演示'),`Remote page ${page} contains demo copy`);
 assert(!html.includes('127.0.0.1:'),`Remote page ${page} contains demo endpoint`);
 assert(!html.includes('initialize-baseline'),`Remote page ${page} exposes initialization`);
 assert(!html.includes(':undefined'),`Remote page ${page} assumes ports`);
}
const baseline=h.render(8);
for(const text of ['核对并登记三服基线','baseline-test','SSH read refused','sha256:backend','schema-hash','E:/ReleasePackages','//nas/releases','2026-10-21T20:00:00+08:00'])assert(baseline.includes(text),`Missing real snapshot field ${text}`);
assert(!baseline.includes('data-action="audit-baseline"'));
assert(!/data-action="register-targets" disabled/.test(baseline));
assert(h.evaluate("envlink('prod')").includes('http://accept.example.invalid/private'));
assert(!h.evaluate("envlink('prod')").includes('http://prod.example.invalid'));
assert(h.evaluate("envlink('backup')").includes('维护状态待核对'));
h.evaluate("appSession.setItem(sourceKey(),'prod')");
const rehearsal=h.render(4);
assert(rehearsal.includes('尚未配置真实隔离目标'));
assert(/data-action="prepare-rehearsal" disabled/.test(rehearsal));
assert.equal(h.evaluate("capabilityAllowed('upgrade-rehearsal')"),false);
h.evaluate("state.application.capabilities.prepareRehearsal=true;state.environments.rehearsal={releaseTag:'old'}");
const occupied=h.render(4);
assert(/data-action="prepare-rehearsal" disabled/.test(occupied),'Clear the old isolated environment explicitly before preparing another origin');
assert(!/data-action="reset-rehearsal" disabled/.test(occupied),'Remote workflow needs a real explicit reset entry');
h.evaluate("delete state.environments.rehearsal");
h.evaluate("state.application.capabilities.buildRelease=false");
assert.equal(h.evaluate("capabilityAllowed('build-release')"),false);
h.evaluate("state.environments.prod.maintenance=false");
assert(h.evaluate("envlink('prod')").includes('http://prod.example.invalid'));
h.evaluate("state.environments.prod.maintenance=true;delete state.application.targets.prod.acceptanceUrl");
assert(!h.evaluate("envlink('prod')").includes('href='),'No public URL substitute when maintenance acceptance URL is absent');
h.evaluate("selected='';state.packages=[]");
assert(!/data-action="register-targets" disabled/.test(h.render(8)),'Registration must not depend on candidate selection');
h.evaluate("state.jobs=[{id:'running',action:'register-targets',status:'running',logs:[]}]");
assert(/data-action="register-targets" disabled/.test(h.render(8)),'Running task must block registration');
const demo={deploymentBlocks:{candidate:{}},application:{id:'release-inventory',name:'物品台账',repo:'repo',ports:{test:18201,prod:18202,backup:18203,rehearsal:18204}},packages:[candidate],jobs:[],environments:{test:{releaseTag:'baseline',maintenance:false}}};
h.set(demo);
for(let page=0;page<9;page++)h.render(page);
assert(h.render(0).includes('127.0.0.1:18201'));
assert(h.render(0).includes('演示正式服'));
assert(h.render(8).includes('data-action="initialize-baseline"'));
console.log('PASS: remote 9-page target/capability/baseline/storage/maintenance contracts and local demo regression. No HTTP or release actions executed.');

// A restore changes the actual version without changing deployment history.
const live=harness();live.set(JSON.parse(JSON.stringify(remote)));
live.evaluate("state.application.capabilities.currentVersions=true;liveVersions={applicationId:'intruoyi',targets:{test:{status:'ok',version:{releaseTag:'restored-version'},matchesRecorded:false,observedAt:'2026-11-01T00:00:00Z',components:{}},prod:{status:'error',version:null,error:'SSH timed out',observedAt:'2026-11-01T00:00:00Z'}}}");
const actual=live.render(0);
for(const text of ['读取三服实际版本','restored-version','baseline-test','与登记版本不同','SSH timed out','无法确认','最近登记版本','当前候选发布包'])assert(actual.includes(text),'Missing live version UI: '+text);
assert.equal(live.evaluate('state.environments.test.releaseTag'),'baseline-test','Live results must not rewrite recorded baselines');
live.evaluate("versionsLoading=true;liveVersions=null");
const loading=live.render(0);
assert(loading.includes('正在读取三服…'));
assert(!loading.includes('restored-version'),'Previous observation cannot appear as a fresh live result');
console.log('Live version cards distinguish restore drift, connection failure, loading and immutable release history');
const db=harness();db.set(JSON.parse(JSON.stringify(remote)));
db.evaluate("state.application.capabilities.currentVersions=true;state.application.capabilities.databaseVersions=true;databaseVersions={applicationId:'intruoyi',status:'different',algorithm:'mysql-structure-v1',observedAt:'now',targets:{test:{status:'ok',database:'db',mysqlVersion:'8.0.39',observedAt:'now',schema:{counts:{tables:885,columns:15594},sha256:'abcdef0123456789'},migrations:{count:760,healthy:true}},prod:{status:'error',error:'SSH timed out'}},comparisons:[{left:'test',right:'backup',status:'different',schemaEqual:false,migrationsEqual:false,structureDifferenceCount:1,migrationDifferenceCount:1,detailsLimit:50,structureDifferences:[{section:'tables',name:'<unsafe>',kind:'onlyLeft'}],migrationDifferences:[{migrationId:'M1',left:{status:'SUCCESS',sha256:'abc'},right:null}]}]}");
for(const p of [0,8]){
 const html=db.render(p);
 for(const text of ['三服数据库一致性','三服数据库存在差异','885 / 15594','760','SSH timed out','结构','迁移','无记录','&lt;unsafe&gt;'])assert(html.includes(text),'Missing database UI '+text);
 assert(!html.includes('<unsafe>'));
}
assert(db.render(0).includes('刷新三服版本与数据库'));
db.evaluate('databaseLoading=true;databaseVersions=null');
assert(db.render(0).includes('正在读取三服数据库'));
db.evaluate("databaseLoading=false;databaseError='read failed'");
assert(db.render(0).includes('read failed'));
console.log('Database comparison: structure/ledger separation, unknown reads, escaped differences, loading and unified refresh passed');

// Test deploys directly; only production has an isolation entry and separate acceptance.
const gate=harness();gate.set(JSON.parse(JSON.stringify({...remote,jobs:[],packages:[{...candidate,stage:'built',rehearsals:[]}]})));
gate.evaluate("state.application.capabilities.prepareRehearsal=true;appSession.setItem(sourceKey(),'test')");
assert(!/data-action="publish-test" disabled/.test(gate.render(3)));
assert(!gate.render(4).includes('id="rehearsal-source"'),'Remote users cannot select test/backup rehearsals');
assert.equal(gate.evaluate('rehearsalSource()'),'prod','Stale stored source cannot affect remote action');
assert(/data-action="prepare-rehearsal" disabled/.test(gate.render(4)));
assert(/data-action="promote-prod" disabled/.test(gate.render(5)));
gate.evaluate("state.packages[0].stage='test-deployed'");
assert(!/data-action="mark-tested" disabled/.test(gate.render(3)));
assert(!gate.render(3).includes('data-action="function-passed"'));
gate.evaluate("state.packages[0].stage='tested'");
assert(!/data-action="prepare-rehearsal" disabled/.test(gate.render(4)));
assert(/data-action="promote-prod" disabled/.test(gate.render(5)));
gate.evaluate("state.packages[0].activeRehearsal='prod-check';state.packages[0].rehearsals=[{id:'prod-check',source:'prod',status:'upgraded',packageSha256:'package-hash',originFingerprint:'fingerprint'}]");
assert(!/data-action="accept-rehearsal" disabled/.test(gate.render(4)));
assert(!gate.render(4).includes('data-action="mark-tested"'));
gate.evaluate("state.packages[0].stage='rehearsal-passed'");
assert(/data-action="promote-prod" disabled/.test(gate.render(5)));
gate.evaluate(`state.packages[0].productionRecovery=${JSON.stringify(recoveryProof())}`);
closeWorkflow(gate);
assert(!/data-action="promote-prod" disabled/.test(gate.render(5)));
assert(/data-action="promote-backup" disabled/.test(gate.render(6)));
gate.evaluate("state.packages[0].stage='prod-accepted'");
assert(!/data-action="promote-backup" disabled/.test(gate.render(6)));
console.log('Direct test, actual test acceptance, production-only rehearsal and direct backup rendering checks passed');

// The transport result and the remote stage must remain separate in the UI.
const progress=harness();progress.set(JSON.parse(JSON.stringify(remote)));
progress.evaluate("state.jobs=[{id:'JOB-0123456789',action:'prepare-rehearsal',status:'interrupted',effectsStarted:true,releaseTag:'candidate',remoteStatusRequired:true,remoteProgress:{status:'running',phase:'restore-starting',observedAt:'2026-10-22'},payload:{},logs:[]}]");
assert(progress.render(7).includes('远端仍在执行'));
assert(/data-job-id="JOB-0123456789"[^>]*disabled/.test(progress.render(7)));
progress.evaluate("state.jobs[0].remoteProgress.status='failed'");
assert(progress.render(7).includes('远端阶段失败'));
progress.evaluate("state.jobs[0].remoteStatusError='ConnectionError'");
assert(progress.render(7).includes('查询失败，结果待核实'));
console.log('Remote task progress is visible without declaring overall preparation success');

// A preparation prerequisite failure owns no remote isolation cleanup.
const preEffect=harness();preEffect.set(JSON.parse(JSON.stringify(remote)));
preEffect.evaluate("state.jobs=[{id:'JOB-precheck',action:'prepare-rehearsal',status:'failed',releaseTag:'candidate',payload:{},logs:[]}]");
assert(preEffect.render(7).includes('核对前置失败并结束本次任务，保留失败记录'));
assert(!preEffect.render(7).includes('清除本次隔离环境并保留失败记录'));
for(const flags of [{effectsStarted:true},{remoteStatusRequired:true},{effectsStarted:true,remoteStatusRequired:true}]){
 preEffect.evaluate(`state.jobs[0].effectsStarted=${!!flags.effectsStarted};state.jobs[0].remoteStatusRequired=${!!flags.remoteStatusRequired}`);
 assert(preEffect.render(7).includes('核对源服与远端停止证据，清除本次隔离环境并保留失败记录'));
 assert(!preEffect.render(7).includes('核对前置失败并结束本次任务，保留失败记录'));
}
console.log('Pre-effect preparation failure copy excludes cleanup only when both remote effect markers are absent');

// Retained production-origin copies have one explicit startup-tail retry, not a new restore.
const preparation=harness();preparation.set(JSON.parse(JSON.stringify({...remote,packages:[{...candidate,stage:'tested'}]})));
preparation.evaluate("state.jobs=[{id:'JOB-prepare',action:'prepare-rehearsal',target:'rehearsal',sourceEnv:'prod',status:'failed',effectsStarted:true,remoteStatusRequired:true,remotePhase:'restore-starting',remoteProgress:{jobId:'JOB-prepare',status:'failed',phase:'failed'},releaseTag:'candidate',payload:{},logs:[]}]");
assert(preparation.render(7).includes('核对恢复进度并继续原副本'));
assert(preparation.render(7).includes('禁止重复导入'));
assert(preparation.render(7).includes('资源尚未创建则继续原副本首次恢复'));
assert(preparation.render(7).includes('成功后仅登记隔离基线，候选升级仍需单独执行'));
assert(!/data-job-id="JOB-prepare"[^>]*disabled/.test(preparation.render(7)));
for(const status of ['running','unknown']){
 preparation.evaluate(`state.jobs[0].remoteProgress.status='${status}'`);
 assert(!preparation.render(7).includes('<option value="retry"'),'Unconfirmed original remote outcome must not expose startup-tail retry');
}
preparation.evaluate("state.jobs[0].remoteProgress.status='failed';state.jobs[0].remotePhase='capture-complete'");
assert(!preparation.render(7).includes('<option value="retry"'),'Capture/transfer failure is not a retained startup tail');
preparation.evaluate("state.jobs[0].remotePhase='restore-starting';state.jobs[0].sourceEnv='backup'");
assert(!preparation.render(7).includes('<option value="retry"'),'Only production-origin isolation is eligible');
preparation.evaluate("state.jobs[0].sourceEnv='prod';state.jobs.push({id:'JOB-preparation-retry',action:'resolve-task',target:'rehearsal',sourceEnv:'prod',originalPreparationJobId:'JOB-prepare',releaseTag:'candidate',status:'interrupted',effectsStarted:true,payload:{decision:'retry'},logs:[]})");
assert.equal(preparation.evaluate('preparationTailRoot(state.jobs[1]).id'),'JOB-prepare');
assert(!/data-job-id="JOB-preparation-retry"[^>]*disabled/.test(preparation.render(7)),'Lost retry response can be explicitly reconciled against remote worker/receipt evidence');
preparation.evaluate("state.jobs[1].releaseTag='another'");
assert.equal(preparation.evaluate('preparationTailRoot(state.jobs[1])'),null);
preparation.evaluate("state.jobs[1].releaseTag='candidate';state.jobs[0].remoteProgress.jobId='another'");
assert.equal(preparation.evaluate('preparationTailRoot(state.jobs[1])'),null);
console.log('Preparation tail entry binds failed original job/source/package and keeps interrupted retry children recoverable');

// Persisted scope exclusions must be visible without exposing arbitrary SQL fields.
const plans=harness();plans.set(JSON.parse(JSON.stringify(remote)));
plans.evaluate(`state.jobs=[{id:'JOB-plan',action:'publish-test',status:'succeeded',releaseTag:'candidate',payload:{},logs:[],migrationPlan:{targetEnvironment:'test',publishScope:'app-release',items:[
 {migrationId:'cleaning-process',action:'SKIP_SCOPE_EXCLUDED',reason:'app-release is not allowed: fixed site data <sensitive-tag>',allowedPublishScopes:['with-data'],sql:'DO NOT DISPLAY SQL'},
 {migrationId:'schema-change',action:'APPLY',reason:'Missing migration',allowedPublishScopes:[]}
]}}]`);
const planHtml=plans.render(7);
assert(planHtml.includes('<details class="migration-plan" data-plan-key="releaseCenter:intruoyi:migrationPlan:JOB-plan"><summary>迁移计划：2 项 · 发布范围排除 1 项'));
for(const text of ['迁移编号','计划动作','原因','适用发布范围','cleaning-process','发布范围排除','执行迁移','with-data','app-release is not allowed: fixed site data &lt;sensitive-tag&gt;'])assert(planHtml.includes(text),`Missing migration plan field ${text}`);
assert(!planHtml.includes('<sensitive-tag>'));
assert(!planHtml.includes('DO NOT DISPLAY SQL'));
assert(!plans.evaluate('migrationPlan({})').includes('<details'),'Old jobs without plans do not invent migration evidence');
console.log('Migration plans expose escaped scope reasons and Chinese actions in collapsed task details');

// Native toggle does not bubble; capture retains each application's per-job expansion.
assert.equal(plans.listener('toggle').capture,true);
const planToggle={tagName:'DETAILS',isConnected:true,dataset:{planKey:'releaseCenter:intruoyi:migrationPlan:JOB-plan'},open:true};
plans.dispatch('toggle',planToggle);
assert(plans.render(7).includes('data-plan-key="releaseCenter:intruoyi:migrationPlan:JOB-plan" open>'));
assert(plans.render(7).includes('data-plan-key="releaseCenter:intruoyi:migrationPlan:JOB-plan" open>'),'Repeated refresh retains expansion');
plans.evaluate("applicationId='another-app';state.application.id='another-app'");
assert(!plans.render(7).includes('data-plan-key="releaseCenter:another-app:migrationPlan:JOB-plan" open>'),'Same job ID in another application remains collapsed');
plans.dispatch('toggle',{...planToggle,isConnected:false,open:false});
plans.evaluate("applicationId='intruoyi';state.application.id='intruoyi'");
assert(plans.render(7).includes('data-plan-key="releaseCenter:intruoyi:migrationPlan:JOB-plan" open>'),'Detached old DOM toggle cannot erase saved state');
plans.dispatch('toggle',{...planToggle,open:false});
assert(!plans.render(7).includes('data-plan-key="releaseCenter:intruoyi:migrationPlan:JOB-plan" open>'),'Explicit collapse persists too');
console.log('Migration plan expansion survives refresh and stays isolated by application and job');

// Same-package continuation is an explicit test-only technical action, never acceptance.
const tail=harness();tail.set(JSON.parse(JSON.stringify({...remote,packages:[{...candidate,stage:'built'}]})));
tail.evaluate("state.jobs=[{id:'JOB-original',action:'publish-test',target:'test',status:'failed',effectsStarted:true,releaseTag:'candidate',error:'acceptance port unavailable',payload:{},logs:[]}]");
let tailHtml=tail.render(7);
assert(tailHtml.includes('继续同包测试部署收尾'));
assert(tailHtml.includes('不重跑 SQL、不重新备份，发布成功以三项技术检查为准'));
assert(tailHtml.includes('开放阶段失败须先核对实际启动结果；只有原候选健康且身份一致才可继续，其他情况停止处理。'));
assert(!tailHtml.includes('已进入开放阶段的失败须先技术恢复'));
assert(!/data-job-id="JOB-original"[^>]*disabled/.test(tailHtml));
assert(/data-action="mark-tested" disabled/.test(tail.render(3)),'Tail action must not grant functional acceptance');
tail.evaluate("state.jobs.push({id:'JOB-retry',action:'resolve-task',target:'test',status:'interrupted',effectsStarted:true,originalDeploymentJobId:'JOB-original',releaseTag:'candidate',payload:{decision:'retry'},logs:[]})");
tailHtml=tail.render(7);
assert(!/data-job-id="JOB-retry"[^>]*disabled/.test(tailHtml),'Failed linked continuation remains actionable');
assert.equal(tail.evaluate("testTailRoot(state.jobs[1]).id"),'JOB-original');
tail.evaluate("state.jobs[1].releaseTag='different'");
assert.equal(tail.evaluate('testTailRoot(state.jobs[1])'),null,'Other package cannot inherit continuation');
tail.evaluate("state.jobs=[{id:'JOB-prod',action:'promote-prod',target:'prod',status:'failed',effectsStarted:true,releaseTag:'candidate',payload:{},logs:[]}]");
assert(!tail.render(7).includes('<option value="retry"'),'No production continuation option');
tail.evaluate("state.jobs[0].action='promote-backup';state.jobs[0].target='backup'");
assert(!tail.render(7).includes('<option value="retry"'),'No backup continuation option');
console.log('Test-only same-package tail continuation and failed-child recovery remain separate from functional acceptance');

// Formal technical checks remain separate from explicit business acceptance.
const externalLogin=harness();
externalLogin.set(JSON.parse(JSON.stringify({...remote,jobs:[],packages:[{...candidate,stage:'test-deployed'}]})));
externalLogin.evaluate(`
 const ext={id:'JOB-1234567890',target:'test',action:'publish-test',status:'failed',releaseTag:pkg().releaseTag,
  payload:{},logs:[],currentStep:'technical-login',externalPackageBinding:{packageSha256:pkg().packageSha256,manifestSha256:pkg().manifestSha256,releaseTag:pkg().releaseTag},
  technicalVerification:{env:'test',jobId:'JOB-1234567890',status:'failed',packageSha256:pkg().packageSha256,releaseTag:pkg().releaseTag}};
 state.jobs=[ext];pkg().outcomes={test:{deployment:{status:'succeeded',jobId:ext.id}}};
`);
assert(externalLogin.render(3).includes('data-action="verify-test"'),'An external login failure requires a non-promoting recheck');
assert(!externalLogin.render(3).includes('data-action="mark-tested"'));
externalLogin.evaluate("state.jobs[0].externalPackageBinding.manifestSha256='different'");
assert(/data-action="verify-test" disabled/.test(externalLogin.render(3)),'Stale binding must remain blocked');

const technical=harness();technical.set(JSON.parse(JSON.stringify({...remote,jobs:[],packages:[{...candidate,stage:'test-deployed'}]})));
for(const page of [3,4,5,6]){
 const html=technical.render(page);
 assert(html.includes('重新执行三项技术检查'));
 assert.equal(html.includes('id="accept-note"'),[5,6].includes(page),'Formal targets require a business acceptance note');
 assert.equal(html.includes('data-action="reject-acceptance"'),[5,6].includes(page),'Formal targets support rejecting business acceptance');
 assert(html.includes('Playwright 真实认证登录并进入页面'));
}
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').status"),'pending');
technical.evaluate(`state.jobs=[{id:'JOB-check',target:'test',action:'mark-tested',status:'running',releaseTag:'candidate',payload:{},logs:[]}];state.packages[0].outcomes={test:{deployment:{status:'succeeded'},technical:{env:'test',jobId:'JOB-check',releaseTag:'candidate',packageSha256:'package-hash',status:'running',checks:{version:{status:'passed'},upgrade:{status:'running'},login:{status:'pending'}}}}}`);
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').checks.map(x=>x.status).join(',')"),'passed,running,pending');
assert(technical.render(3).includes('进行中'));
technical.evaluate("state.packages[0].outcomes.test.technical.status='passed'");
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').status"),'pending','Overall success cannot substitute for missing check evidence');
technical.evaluate("state.jobs[0].status='succeeded';state.packages[0].outcomes.test.technical.checks.upgrade.status='passed';state.packages[0].outcomes.test.technical.checks.login.status='passed'");
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').status"),'passed');
technical.evaluate("state.jobs[0].target='prod'");
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').checks.map(x=>x.status).join(',')"),'pending,pending,pending','Evidence owner must belong to this environment');
technical.evaluate("state.jobs[0].target='test';state.packages[0].stage='tested'");
assert(!/data-action="mark-tested" disabled/.test(technical.render(3)),'An already promoted technical stage can be rechecked explicitly');
technical.evaluate("state.packages[0].stage='test-deployed'");
for(const field of ['releaseTag','packageSha256','env','jobId']){
 technical.evaluate(`state.packages[0].outcomes.test.technical.${field}=${field==='jobId'?"''":"'wrong'"}`);
 assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').checks.map(x=>x.status).join(',')"),'pending,pending,pending',field+' must bind evidence');
 technical.evaluate(`state.packages[0].outcomes.test.technical.${field}=${JSON.stringify({releaseTag:'candidate',packageSha256:'package-hash',env:'test',jobId:'JOB-check'}[field])}`);
}
technical.evaluate("state.packages[0].outcomes.test.technical.status='failed';state.packages[0].outcomes.test.technical.phase='opening';state.packages[0].outcomes.test.technical.opening={status:'failed',error:'port <unavailable>'}");
assert(technical.render(3).includes('入口开放失败：port &lt;unavailable&gt;'));
assert.equal(technical.evaluate("technicalEvidence(pkg(),'test').status"),'failed','Passed three checks do not hide failed opening');

// Old business failure stays visible and permits only the matching technical recheck.
technical.evaluate(`state.jobs=[{id:'JOB-reject',action:'reject-acceptance',target:'test',status:'failed',releaseTag:'candidate',error:'old business problem',payload:{note:'preserved business note'},logs:[]}];state.packages[0].acceptances=[{action:'reject-acceptance',jobId:'JOB-reject',env:'test',note:'preserved business note'}]`);
assert(!/data-action="mark-tested" disabled/.test(technical.render(3)));
technical.evaluate("state.packages[0].acceptances[0].env='prod'");
assert(/data-action="mark-tested" disabled/.test(technical.render(3)),'An unbound old rejection is not presumed to be a test business failure');
technical.evaluate("state.packages[0].acceptances[0].env='test'");
assert(technical.render(3).includes('历史业务记录（不属于当前发布成功判据）'));
assert(technical.render(3).includes('old business problem'));
assert(technical.render(3).includes('preserved business note'));
assert(technical.evaluate("action('next','promote-prod',true)").includes('disabled'),'Unreconciled failure cannot authorize next environment');
assert(technical.evaluate("action('wrong environment','accept-prod',true)").includes('disabled'));
technical.evaluate("state.jobs.push({id:'JOB-sql',action:'publish-test',target:'test',status:'failed',releaseTag:'candidate',effectsStarted:true,payload:{},logs:[]})");
assert(/data-action="mark-tested" disabled/.test(technical.render(3)),'Unrelated migration/deployment failure remains blocked');
technical.evaluate("state.jobs.pop();state.jobs.push({id:'JOB-check',action:'mark-tested',target:'test',status:'failed',releaseTag:'candidate',technicalVerification:JSON.parse(JSON.stringify(state.packages[0].outcomes.test.technical)),payload:{},logs:[]})");
assert(!/data-action="mark-tested" disabled/.test(technical.render(3)),'Bound technical failure permits fresh checks');
technical.evaluate("state.packages[0].outcomes.test.deployment.status='failed'");
assert(/data-action="mark-tested" disabled/.test(technical.render(3)),'A failed deployment cannot be bypassed by a technical proof marker');
technical.evaluate("state.packages[0].outcomes.test.deployment.status='succeeded'");
technical.evaluate("state.packages[0].technicalHistory=[JSON.parse(JSON.stringify(state.packages[0].outcomes.test.technical))];state.jobs.push({id:'JOB-check-2',action:'mark-tested',target:'test',status:'failed',releaseTag:'candidate',payload:{},logs:[]});state.packages[0].outcomes.test.technical.jobId='JOB-check-2';state.jobs[2].technicalVerification=JSON.parse(JSON.stringify(state.packages[0].outcomes.test.technical))");
assert(!/data-action="mark-tested" disabled/.test(technical.render(3)),'Earlier failed checks must not permanently block a second retry');
technical.evaluate("state.jobs[2].status='interrupted'");
assert(/data-action="mark-tested" disabled/.test(technical.render(3)),'Unknown/interrupted effects require technical handling');

// A bare reconciliation marker is insufficient; preserve the failed history after proof.
technical.evaluate("state.jobs=[state.jobs[0],{id:'JOB-verified',action:'mark-tested',target:'test',status:'succeeded',releaseTag:'candidate',payload:{},logs:[]}];state.jobs[0].reconciledBy='JOB-verified'");
assert.equal(technical.evaluate('unresolved(state.jobs[0])'),true);
technical.evaluate("state.packages[0].outcomes.test.technical.jobId='JOB-verified';state.packages[0].outcomes.test.technical.status='passed';delete state.packages[0].outcomes.test.technical.opening;delete state.packages[0].outcomes.test.technical.phase");
assert.equal(technical.evaluate('unresolved(state.jobs[0])'),false);
assert.equal(technical.evaluate('state.jobs[0].status'),'failed');
assert(technical.render(7).includes('后续真实技术检查已通过：JOB-verified；本条原失败记录保留。'));
assert(technical.render(7).includes('old business problem'));
technical.evaluate("state.packages[0].outcomes.test.technical.checks.login.status='pending'");
assert.equal(technical.evaluate('unresolved(state.jobs[0])'),true,'Missing real login must not clear historical blocking state');

const unchanged=harness();unchanged.set(JSON.parse(JSON.stringify({...demo,packages:[{...candidate,stage:'test-deployed'}]})));
assert(unchanged.render(3).includes('id="accept-note"'));
assert(unchanged.render(3).includes('data-action="reject-acceptance"'));
assert(!unchanged.render(3).includes('重新执行三项技术检查'));
console.log('Remote three-check evidence, exact failure retry scope, immutable business history and demo isolation passed');

// Exercise the existing click handler without a note textarea or network requests.
(async()=>{
 const click=harness();
 click.set(JSON.parse(JSON.stringify({...remote,jobs:[],application:{...remote.application,capabilities:{productionRecovery:true},
  releaseWorkflow:{version:'direct-three-server-v1'}},packages:[{...candidate,stage:'tested'}]})));
 click.render(5);
 click.evaluate("globalThis.sent=[];globalThis.prompts=[];globalThis.approve=true;globalThis.confirm=message=>{prompts.push(message);return approve;};api=async(path,payload)=>{sent.push({path,payload});return {}};refresh=async()=>{};");
 const send=async fields=>{
  const button={disabled:false,dataset:{action:'production-recovery',releaseTag:'candidate',...fields}};
  await click.listener('click').callback({target:{closest:()=>button}});
 };
 const expected=payload=>({path:'actions/production-recovery',payload:{applicationId:'intruoyi',requestId:'',releaseTag:'candidate',...payload}});
 const sent=()=>JSON.parse(click.evaluate("JSON.stringify(sent)"));
 await send({step:'start',backupKind:'other'});
 await send({step:'start',backupKind:'INCREMENTAL'});
 await send({step:'start',backupKind:'FULL'});
 assert.deepEqual(sent(),[expected({step:'start',backupKind:'INCREMENTAL'}),expected({step:'start',backupKind:'FULL'})]);
 click.evaluate(`pkg().productionRecoveryWorkflow=${JSON.stringify(workflow)};approve=false`);
 const confirmation={step:'confirm',workflowId:workflow.workflowId,planDigest:preview.planDigest};
 await send(confirmation);
 assert.equal(sent().length,2,'Cancellation never submits the destructive step');
 const prompt=click.evaluate('prompts.at(-1)');
 for(const value of [preview.planDigest,workflow.targetConfigRef,'test-vol','<wo&rk>'])assert(prompt.includes(value));
 click.evaluate('approve=true');
 await send({...confirmation,planDigest:'b'.repeat(64)});
 await send({...confirmation,workflowId:'other'});
 await send({...confirmation,releaseTag:'other'});
 await send({step:'start',backupKind:'FULL'});
 click.evaluate("confirm=()=>{pkg().productionRecoveryWorkflow.preview.expiresAt='2000-01-01T00:00:00Z';return true}");
 await send(confirmation);
 click.evaluate(`pkg().productionRecoveryWorkflow=${JSON.stringify(workflow)};confirm=()=>true`);
 assert.equal(sent().length,2,'Reject stale confirmation and duplicate start');
 await send({step:'refresh',workflowId:workflow.workflowId});
 await send(confirmation);
 assert.deepEqual(sent().slice(2),[expected({step:'refresh',workflowId:workflow.workflowId}),expected(confirmation)]);
 console.log('Production recovery actions use exact payloads and require explicit current-plan confirmation');
})().catch(exc=>{console.error(exc);process.exitCode=1;});
(async()=>{
 const click=harness();click.set(JSON.parse(JSON.stringify({...remote,jobs:[],packages:[{...candidate,stage:'test-deployed'}]})));
 click.evaluate("globalThis.sent=[];api=async(path,payload)=>{sent.push({path,payload});return {}};refresh=async()=>{};");
 const button={disabled:false,dataset:{action:'mark-tested'}};
 await click.listener('click').callback({target:{closest:()=>button}});
 assert.equal(click.evaluate('sent.length'),1);
 assert.equal(click.evaluate('sent[0].path'),'actions/mark-tested');
 assert.equal(click.evaluate('sent[0].payload.releaseTag'),'candidate');
 assert.equal(click.evaluate('sent[0].payload.note'),'执行三项技术检查：版本镜像、迁移启动、真实登录进入页面');
 console.log('Remote technical action submits without reading a manual acceptance note');

// Failed formal release exposes bound recovery; only a restored old version
// exposes the explicit reopen action, and only while admission remains closed.
const recovery=harness();recovery.set(JSON.parse(JSON.stringify({...remote,
 application:{...remote.application,capabilities:{...remote.application.capabilities,releaseRecovery:true,businessAcceptance:true}},
 packages:[{...candidate,stage:'prod-deployed',outcomes:{prod:{deployment:{status:'failed',jobId:'JOB-prod-release'},
 recovery:{status:'pending-acceptance',originalJobId:'JOB-prod-release'}}}}],
 jobs:[{id:'JOB-prod-release',action:'promote-prod',target:'prod',status:'failed',effectsStarted:true,releaseTag:'candidate',
 originState:{releaseTag:'baseline-prod'},migrationExecution:{migrations:[{migrationId:'M001',status:'failed-or-unknown'}]},error:'Migration stopped after partial DDL',logs:[]}],
 environments:{...remote.environments,prod:{...remote.environments.prod,maintenance:true,recoveryPending:true}}})));
const recoveryHtml=recovery.render(5);
for(const text of ['迁移失败与验收失败恢复','M001','失败或结果未知，可能部分生效','恢复本次升级前版本及数据','JOB-prod-release'])
 assert(recoveryHtml.includes(text),`Missing bound recovery entry ${text}`);
assert(/data-action="recover-release"[^>]*disabled/.test(recoveryHtml),'Do not repeat a completed recovery');
assert(!/data-action="accept-recovery"[^>]*disabled/.test(recoveryHtml),'Restored old release needs explicit acceptance/open action');
recovery.evaluate("state.environments.prod.maintenance=false;state.environments.prod.recoveryPending=false");
assert(recovery.render(5).includes('已开放业务的版本不允许直接恢复升级前数据'));
assert(!recovery.render(5).includes('data-action="recover-release"'),'Open business must not show a data-destructive restore action');
console.log('Formal partial-migration recovery actions require pending maintenance and separate old-release acceptance');
})().catch(error=>{console.error(error);process.exitCode=1;});

const restoredAttempt=harness();restoredAttempt.set(JSON.parse(JSON.stringify(remote)));
restoredAttempt.evaluate('state.application.capabilities.interruptionReconciliation=true');
restoredAttempt.evaluate("state.jobs=[{id:'restored-attempt',action:'backend-patch-restore',status:'interrupted',releaseTag:'candidate',interruptionInspection:{disposition:'verify-backend-restoration',detail:'原程序恢复已核验'}}]");
const restoredPanel=restoredAttempt.evaluate('interruptionPanel()');
assert(restoredPanel.includes('data-action="reconcile-interruption" >'),'Verified later backend restoration enables explicit closure');
restoredAttempt.evaluate("state.jobs[0].interruptionInspection.disposition='unknown'");
assert(restoredAttempt.evaluate('interruptionPanel()').includes('data-action="reconcile-interruption" disabled'),'Unknown original remains blocked without verified restoration');
console.log('Interrupted backend restoration requires verified later restoration before explicit closure');

const captureResume=harness();captureResume.set(JSON.parse(JSON.stringify({...remote,packages:[candidate],jobs:[{id:'JOB-capture',action:'prepare-rehearsal',target:'rehearsal',sourceEnv:'prod',releaseTag:candidate.releaseTag,status:'failed',effectsStarted:true,remoteStatusRequired:true,remotePhase:'capture-complete',remoteProgress:{jobId:'JOB-capture',status:'succeeded',phase:'capture-complete'},logs:[],payload:{}}]})));
assert(captureResume.render(7).includes('继续已捕获副本的传输与恢复'));
assert(captureResume.render(7).includes('不再次停正式服采集'));
captureResume.evaluate("state.jobs[0].remoteProgress.status='running'");
assert(!captureResume.render(7).includes('<option value="retry"'));
captureResume.evaluate("state.jobs[0].remoteProgress.status='succeeded';state.jobs[0].remoteProgress.jobId='other'");
assert(!captureResume.render(7).includes('<option value="retry"'));
console.log('Captured-transfer continuation requires completed matching source worker');

// The UI consumes the executor's decision; it never derives order from rows or commits.
const stale=harness();stale.set(JSON.parse(JSON.stringify({...remote,jobs:[],packages:[{...candidate,stage:'rehearsal-passed'}],deploymentBlocks:{candidate:{'promote-prod':'STALE_RELEASE: current production is newer'}}})));
assert(/data-action="promote-prod" disabled/.test(stale.render(5)));
assert(stale.render(5).includes('STALE_RELEASE: current production is newer'));
stale.evaluate("state.deploymentBlocks.candidate={'promote-prod':'PRODUCTION_RECOVERY_REQUIRED: NAS archive and bound restore proof are required'}");
assert(/data-action="promote-prod" disabled/.test(stale.render(5)),'Production promotion requires recovery evidence from the server');
assert(stale.render(5).includes('PRODUCTION_RECOVERY_REQUIRED: NAS archive and bound restore proof are required'));
stale.evaluate("state.deploymentBlocks.candidate={}");
assert(/data-action="promote-prod" disabled/.test(stale.render(5)),'An empty server block map cannot replace the bound package proof');
stale.evaluate(`state.packages[0].productionRecovery=${JSON.stringify(recoveryProof())}`);
closeWorkflow(stale);
assert(!/data-action="promote-prod" disabled/.test(stale.render(5)));
stale.evaluate("state.packages[0].productionRecovery.releaseTag='other'");
assert(/data-action="promote-prod" disabled/.test(stale.render(5)),'A proof for another release tag cannot authorize this package');
stale.evaluate("delete state.deploymentBlocks");
assert(/data-action="promote-prod" disabled/.test(stale.render(5)),'Missing ordering decision must block normal publish');
console.log('Stale candidate buttons disabled with server-provided reasons; unknown ordering blocks');

const prerequisite=harness();prerequisite.set(JSON.parse(JSON.stringify({...remote,
 application:{...remote.application,capabilities:{...remote.application.capabilities,releasePrecheck:true}},
 packages:[{...candidate,stage:'built'}],jobs:[{id:'JOB-check',action:'check-prerequisites',releaseTag:'candidate',status:'failed',
 payload:{operation:'publish-test',releaseTag:'candidate'},logs:[],result:{status:'failed',checks:[{label:'NAS',status:'failed',detail:'<script>unsafe</script>'}],limits:'No deployment'}}]})));
assert(prerequisite.render(3).includes('data-precheck-result="JOB-check"'));
assert(prerequisite.render(3).includes('&lt;script&gt;unsafe&lt;/script&gt;'));
assert(!/data-action="publish-test" disabled/.test(prerequisite.render(3)),'Diagnostic failure must not become an unresolved deployment');
prerequisite.render(5);
assert(!prerequisite.evaluate('precheckPanel()').includes('data-precheck-result="JOB-check"'),'Test check is not production evidence');
assert(!prerequisite.render(7).includes('data-interruption="JOB-check"'));
prerequisite.evaluate("state.jobs[0].status='running'");
assert(/data-action="check-prerequisites" disabled/.test(prerequisite.render(3)));
prerequisite.set(demo);assert(!prerequisite.render(3).includes('data-action="check-prerequisites"'));
(async()=>{
 const click=harness();click.set(JSON.parse(JSON.stringify({...remote,packages:[candidate],backupRetries:{candidate:'JOB-original'}})));
 click.render(6);click.evaluate("globalThis.sent=[];api=async(path,payload)=>{sent.push({path,payload});return {}};refresh=async()=>{};");
 await click.listener('click').callback({target:{closest:()=>({disabled:false,dataset:{action:'check-prerequisites'}})}});
 assert.equal(click.evaluate('sent[0].payload.operation'),'promote-backup');
 assert.equal(click.evaluate('sent[0].payload.retryOf'),'JOB-original');
 assert.equal(click.evaluate('sent[0].payload.releaseTag'),'candidate');
 assert.equal(click.evaluate('sent[0].path'),'actions/check-prerequisites');
 console.log('Prerequisite result scope, escaping, retry binding, task exclusion and demo isolation passed');
})().catch(error=>{console.error(error);process.exitCode=1;});

// Production acceptance must not hide recovery for a later partial backup failure.
const backup=harness();backup.set(JSON.parse(JSON.stringify({...remote,
 application:{...remote.application,capabilities:{...remote.application.capabilities,releaseRecovery:true,independentBackupRetry:true,interruptionReconciliation:true}},
 packages:[{...candidate,stage:'prod-accepted',outcomes:{prod:{acceptance:{status:'passed'}},backup:{deployment:{status:'failed',jobId:'JOB-backup'}}}}],
 jobs:[{id:'JOB-backup',action:'promote-backup',target:'backup',releaseTag:'candidate',status:'failed',effectsStarted:true,logs:[],payload:{}}],
 environments:{prod:{releaseTag:'candidate',maintenance:false},backup:{releaseTag:'old',maintenanceUnknown:true}},
 backupRetries:{candidate:null}
})));
assert(backup.render(6).includes('data-recovery="JOB-backup"'),'Partial backup migration must expose its own recovery despite prod-accepted stage');
assert(!/data-action="recover-release"[^>]*disabled/.test(backup.render(6)));
assert(!backup.render(6).includes('data-retry-of='),'Unrestored partial migration cannot offer a retry');
backup.evaluate("state.packages[0].stage='backup-restored';state.jobs[0].resolution={decision:'restored'};state.environments.backup={releaseTag:'old',maintenance:false};state.backupRetries.candidate='JOB-backup'");
assert(/data-action="promote-backup" data-retry-of="JOB-backup"/.test(backup.render(6)));
assert(!/data-action="promote-backup" data-retry-of="JOB-backup" disabled/.test(backup.render(6)));
backup.evaluate("state.packages[0].stage='completed';state.packages[0].outcomes.backup.acceptance={status:'passed'};state.backupRetries.candidate=null");
assert(!backup.render(6).includes('data-recovery="JOB-backup"'));
assert(!backup.render(6).includes('data-retry-of='));

(async()=>{
 const click=harness();click.set(JSON.parse(JSON.stringify({...remote,packages:[candidate]})));
 click.evaluate("globalThis.sent=[];api=async(path,payload)=>{sent.push({path,payload});return {}};refresh=async()=>{};");
 const button={disabled:false,dataset:{action:'promote-backup',retryOf:'JOB-backup-original'}};
 await click.listener('click').callback({target:{closest:()=>button}});
 assert.equal(click.evaluate('sent.length'),1);
 assert.equal(click.evaluate('sent[0].path'),'actions/promote-backup');
 assert.equal(click.evaluate('sent[0].payload.retryOf'),'JOB-backup-original');
 assert.equal(click.evaluate('sent[0].payload.releaseTag'),'candidate');
 assert.equal(click.evaluate('sent[0].payload.applicationId'),'intruoyi');
 console.log('Partial backup recovery visible; independent retry binds original task, selected package and application');
})().catch(error=>{console.error(error);process.exitCode=1;});

// Artifact cleanup groups select only unprotected members and bind the original scan.
const artifacts=harness();artifacts.set(JSON.parse(JSON.stringify({...remote,
 application:{...remote.application,capabilities:{...remote.application.capabilities,artifactRetention:true}},
 jobs:[{id:'JOB-scan',action:'scan-artifacts',status:'succeeded',payload:{keepLatest:3},logs:[],result:{complete:true,keepLatest:3,errors:[],items:[
 {id:'file1',location:'nas',releaseTag:'old',kind:'file',root:'root',file:{relative:'release.tar'},bytes:1073741824,reasons:[]},
 {id:'file2',location:'nas',releaseTag:'old',kind:'file',root:'root',file:{relative:'release.tar'},bytes:1073741824,reasons:['protected']},
 {id:'file3',location:'prod',releaseTag:'current',kind:'image',reference:'current:tag',bytes:null,reasons:['current runtime']}]}}]})));
let artifactHtml=artifacts.render(9);
assert(artifactHtml.includes('2.00 GiB'));
assert(artifactHtml.includes('1 可清理 / 1 保护'));
assert(/data-action="clean-artifacts" disabled/.test(artifactHtml));
artifacts.dispatch('change',{dataset:{artifactGroup:'nas:old'},checked:true});
assert.equal(artifacts.evaluate('artifactSelection(artifactScan()).join()'),'file1');
assert(!/data-action="clean-artifacts" disabled/.test(artifacts.render(9)));
artifacts.evaluate("state.jobs.unshift({id:'JOB-clean',action:'clean-artifacts',status:'failed',payload:{scanJobId:'JOB-scan'},result:{removed:['file1']},logs:[]})");
assert(/data-action="clean-artifacts" disabled/.test(artifacts.render(9)),'A consumed scan cannot be replayed');
assert.equal(artifacts.evaluate('unresolved(state.jobs[0])'),false);
artifacts.set(demo);assert(!artifacts.render(9).includes('data-action="scan-artifacts"'));
console.log('Artifact grouping, protected member exclusion, persisted selections and single-use cleanup passed');

// A failed sealed build can be republished even before any candidate was registered.
const nasRetry=harness();nasRetry.set(JSON.parse(JSON.stringify(remote)));
nasRetry.evaluate("state.application.capabilities.nasPackageRetry=true;state.packages=[];state.jobs=[{id:'build-failed',action:'build-release',status:'failed',releaseTag:'2026-10-29-13-43-28',currentStep:'publish-original-package-to-nas',payload:{},logs:[]}]");
assert(nasRetry.render(7).includes('校验原包并重新上传 NAS'));
assert(!/data-job-id="build-failed"[^>]*disabled/.test(nasRetry.render(7)));
nasRetry.evaluate("state.jobs[0].currentStep='compile-backend'");
assert(!nasRetry.render(7).includes('校验原包并重新上传 NAS'));
console.log('Sealed-build NAS retry entry: available without registered package, excluded before sealing');

const drill=harness();drill.set(JSON.parse(JSON.stringify(remote)));
drill.evaluate("selected='candidate';state.application.capabilities.independentRestoreDrill=true;state.application.capabilities.prepareRehearsal=true;state.packages=[{releaseTag:'candidate',stage:'completed',rehearsals:[],outcomes:{prod:{acceptance:{status:'passed'}}}}];state.environments.prod={releaseTag:'candidate',maintenance:false};delete state.environments.rehearsal;state.jobs=[]");
assert(drill.render(4).includes('执行独立备份恢复演练'));
assert(!/data-purpose="restore-drill"[^>]*disabled/.test(drill.render(4)));
drill.evaluate("state.environments.rehearsal={releaseTag:'old'}");
assert(/data-purpose="restore-drill"[^>]*disabled/.test(drill.render(4)));
drill.evaluate("delete state.environments.rehearsal;state.environments.prod.releaseTag='other'");
assert(/data-purpose="restore-drill"[^>]*disabled/.test(drill.render(4)));
(async()=>{
 const click=harness();click.set(JSON.parse(JSON.stringify(remote)));
 click.evaluate("globalThis.sent=[];api=async(path,payload)=>{sent.push({path,payload});return {}};refresh=async()=>{};");
 await click.listener('click').callback({target:{closest:()=>({disabled:false,dataset:{action:'prepare-rehearsal',purpose:'restore-drill'}})}});
 assert.equal(click.evaluate('sent[0].payload.purpose'),'restore-drill');
 assert.equal(click.evaluate('sent[0].payload.source'),'prod');
 console.log('Independent restore drill UI: completed production binding, occupied isolation exclusion and explicit purpose passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
