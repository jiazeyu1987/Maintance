'use strict';
const names=['发布总览','构建版本','候选包详情','测试服发布','隔离升级验证','正式服发布','备用服发布','任务记录','环境与基线','产物清理'];
const icons=['▦','＋','▣','◈','◇','↗','⇄','≡','⚙','▤'];
let applications=[],applicationId=new URLSearchParams(location.search).get('app')||localStorage.getItem('releaseCenterApplication')||'',selectionEpoch=0,refreshingEpoch=null;
let liveVersions=null,versionsLoading=false,versionsError='',versionsAttempted=false;
let databaseVersions=null,databaseLoading=false,databaseError='';
const storageKey=key=>`releaseCenter:${applicationId}:${key}`;
const appLocal={getItem:key=>localStorage.getItem(storageKey(key)),setItem:(key,value)=>localStorage.setItem(storageKey(key),value)};
const appSession={getItem:key=>sessionStorage.getItem(storageKey(key)),setItem:(key,value)=>sessionStorage.setItem(storageKey(key),value)};
let page=Number(new URLSearchParams(location.search).get('page')||0), state=null, commits=[], error='', selected=appLocal.getItem('releaseCenterPackage')||'', busy=false;
let chosenCommit=appLocal.getItem('releaseCenterCommit')||'', packageChoiceMade=appLocal.getItem('releaseCenterPackage')!==null;
let connectionError='';
if(!Number.isInteger(page)||page<0||page>9)page=0;
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const card=(title,body,right='')=>`<section class="card"><div class="cardhead"><h2>${title}</h2>${right}</div>${body}</section>`;
const badge=(text,kind='')=>`<span class="badge ${kind}"><i class="dot"></i>${esc(text)}</span>`;
const kv=(name,value)=>`<div class="kv"><span>${name}</span><b>${value}</b></div>`;
const table=(headers,rows)=>`<table><thead><tr>${headers.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const head=(title,desc,actions='')=>`<div class="heading"><div><div class="eyebrow">RELEASE / RELEASE CENTER</div><h1>${title}</h1><div class="sub">${desc}</div></div><div class="actions">${actions}</div></div>`;
const appUrl=p=>'?'+new URLSearchParams({app:applicationId,page:String(p)});
const link=(label,p)=>`<a class="button" href="${esc(appUrl(p))}">${label}</a>`;
const notice=text=>`<div class="notice">${text}</div>`;
const unresolved=j=>!['check-prerequisites','scan-artifacts','clean-artifacts'].includes(j.action)&&['failed','interrupted'].includes(j.status)&&!j.resolution&&!technicallyReconciled(j);
const remoteApplication=()=>state?.application.runtimeKind==='remote-intruoyi';
const directWorkflow=()=>remoteApplication()&&state?.application.releaseWorkflow?.version==='direct-three-server-v1';
const technicalRecords=p=>[...Object.values(p?.outcomes||{}).map(outcome=>outcome.technical),...(p?.technicalHistory||[])];
const technicallyReconciled=j=>{
 if(!remoteApplication()||!j.reconciledBy)return false;
 const p=state.packages.find(candidate=>candidate.releaseTag===j.releaseTag),success=state.jobs.find(job=>job.id===j.reconciledBy);
 if(!p||success?.status!=='succeeded'||success.releaseTag!==j.releaseTag||success.target!==j.target)return false;
 return technicalRecords(p).some(record=>record?.jobId===j.reconciledBy&&record.env===(j.target||j.env||j.payload?.target)&&record.releaseTag===p.releaseTag&&record.packageSha256===p.packageSha256&&record.status==='passed'&&['version','upgrade','login'].every(key=>record.checks?.[key]?.status==='passed'));
};
const historicalBusinessFailure=j=>remoteApplication()&&j.action==='reject-acceptance'&&j.status==='failed'&&!j.effectsStarted&&!['prod','backup'].includes(j.target);
const technicalAction=id=>remoteApplication()&&['mark-tested','verify-test','accept-rehearsal','verify-prod','verify-backup'].includes(id);
const technicalRecheckAllowed=(j,id)=>{
 if(!technicalAction(id)||j.status!=='failed')return false;
 const env=targetForAction(id),p=pkg(),proof=j.technicalVerification;
 if(historicalBusinessFailure(j)){const records=(p?.acceptances||[]).filter(record=>record.jobId===j.id);return records.length===1&&records[0].env===env&&j.target===env;}
 return proof?.status==='failed'&&proof.env===env&&proof.jobId===j.id&&proof.releaseTag===p?.releaseTag&&proof.packageSha256===p?.packageSha256&&p?.outcomes?.[env]?.deployment?.status==='succeeded';
};
const blockingFailure=(j,id)=>unresolved(j)&&!technicalRecheckAllowed(j,id);
const capability=key=>state?.application.capabilities?.[key];
const actionCapabilities={'verify-restore-drill':'independentRestoreDrill','initialize-baseline':'initializeBaseline','audit-baseline':'auditBaseline','register-targets':'registerTargets','restore-metadata':'restoreMetadata','build-release':'buildRelease','prepare-rehearsal':'prepareRehearsal','upgrade-rehearsal':'prepareRehearsal','accept-rehearsal':'prepareRehearsal'};
actionCapabilities['production-recovery']='productionRecovery';
const capabilityAllowed=id=>{const key=actionCapabilities[id];return !key||(!remoteApplication()?capability(key)!==false:capability(key)===true);};
const deploymentBlock=id=>{
 if(id==='verify-test'){
  const p=pkg(),j=pendingTestLogin(),binding=j?.externalPackageBinding;
  if(!j||p.stage!=='test-deployed'||j.currentStep!=='technical-login'||!technicalRecheckAllowed(j,id)||
    !binding.packageSha256||!binding.manifestSha256||binding.packageSha256!==p.packageSha256||
    binding.manifestSha256!==p.manifestSha256||binding.releaseTag!==p.releaseTag)
   return '原发布任务或包摘要不匹配，不能复核。';
 }
 if(!['publish-test','promote-prod','promote-backup'].includes(id)||!pkg())return null;
 const blocks=state.deploymentBlocks?.[selected];
 if(blocks===undefined)return '发布顺序信息尚未读取，暂不能发布。';
 if(blocks[id])return blocks[id];
 if(id==='promote-prod'&&remoteApplication()&&!optionalRecovery()&&!productionRecoveryMatches())return 'PRODUCTION_RECOVERY_REQUIRED：恢复演练未通过，或当前包的恢复证明缺失、过期或不匹配。';
 return null;
};
const action=(label,id,enabled=true)=>{const blocked=deploymentBlock(id);return `<button class="primary" data-action="${id}" ${!enabled||blocked||!capabilityAllowed(id)||busy||(state&&state.jobs.some(j=>blockingFailure(j,id)&&j.releaseTag===selected)&&!['build-release','reset-rehearsal','audit-baseline','register-targets','restore-metadata'].includes(id))?'disabled':''}>${label}</button>${blocked?`<div class="notice warn" data-deployment-block="${id}">${esc(blocked)}</div>`:''}`;};
const pkg=()=>state.packages.find(x=>x.releaseTag===selected);
const recoveryText=value=>typeof value==='string'&&!!value.trim();
const recoveryBound=(p,item)=>['releaseTag','packageSha256','manifestSha256'].every(key=>recoveryText(p?.[key])&&p[key]===item?.[key]);
function optionalRecovery(){
 const choice=state.application.productionRecoverySelection,prod=state.environments?.prod,p=pkg();
 return directWorkflow()&&state.application.releaseWorkflow.productionRecovery==='external'&&choice?.mode==='skip-validation'&&
  recoveryBound(p,choice)&&p.stage==='tested'&&!p.productionRecoveryWorkflow&&!p.productionRecovery&&
  state.environments?.test?.releaseTag===p.releaseTag&&prod?.maintenance===false&&!prod.maintenanceUnknown&&
  choice.sourceFingerprint===prod.fingerprint&&choice.sourceReleaseTag===prod.releaseTag&&recoveryText(choice.normalBackupRef);
}
const productionRecoveryMatches=()=>{
 const p=pkg(),proof=p?.productionRecovery,w=p?.productionRecoveryWorkflow;
 return proof?.version==='ProductionRecoveryProof/v1'&&proof.status==='PASSED'&&recoveryBound(p,proof)&&Date.parse(proof.expiresAt)>Date.now()&&
  recoveryBound(p,w)&&w.state==='PASSED'&&recoveryText(w.workflowId)&&proof.workflowId===w.workflowId;
};
const recoveryStates={
 STARTING:'正在创建工作流',BACKUP_RUNNING:'正在备份正式服',READBACK_RUNNING:'正在从 NAS 读回完整备份链',
 PREVIEWING:'正在核对隔离目标',CONFIRMING:'正在复核已确认的清理清单',CLOSING:'正在复核原始操作记录',
 AWAITING_CONFIRMATION:'请核对清理清单',CLEANUP_RUNNING:'正在准备隔离目标',RESTORE_RUNNING:'正在隔离恢复',
 VERIFYING:'正在核验数据与业务页面',PASSED:'演练已通过',FAILED:'演练失败',UNKNOWN:'结果未知，请核查原任务'
};
let recoverySubmitting=false;
const rejectedBeforeReservation=w=>w?.state==='FAILED'&&w.admissionRejected===true;
function recoveryControls(p){
 const w=p.productionRecoveryWorkflow,preview=w?.preview;
 const tested=!p.baseline&&!p.portableLocalOmission&&!p.artifactsPruned&&!p.abandoned&&['rehearsal-passed','tested'].includes(p.stage);
 const holder=state.packages.find(other=>other!==p&&other.productionRecoveryWorkflow&&other.productionRecoveryWorkflow.state!=='PASSED'&&!rejectedBeforeReservation(other.productionRecoveryWorkflow));
 const bound=recoveryBound(p,w)&&recoveryText(w.workflowId);
 const freshPreview=preview&&/^[a-f0-9]{64}$/.test(preview.planDigest)&&Date.parse(preview.expiresAt)>Date.now()&&
  Array.isArray(preview.objects)&&preview.objects.every(o=>recoveryText(o?.kind)&&recoveryText(o.name)&&
   (o.bytes==null||(Number.isSafeInteger(o.bytes)&&o.bytes>=0)))&&
  Array.isArray(preview.retained)&&preview.retained.length>0&&preview.retained.every(recoveryText);
 const order=state.deploymentBlocks?.[p.releaseTag],block=order?.['promote-prod'];
 const eligible=order&&(!block||/^PRODUCTION_RECOVERY_REQUIRED[：:]/.test(block));
 const ready=tested&&eligible&&!holder&&!busy&&!recoverySubmitting&&
  !state.jobs.some(j=>j.releaseTag===selected&&blockingFailure(j,'production-recovery'));
 const expired=Date.parse(p.productionRecovery?.expiresAt)<=Date.now();
 const syncBlocked=state.jobs.some(j=>j.status==='running'||(j.status==='interrupted'&&unresolved(j)&&
  !(j.action==='production-recovery'&&j.workflowId===w?.workflowId&&j.releaseTag===p.releaseTag)));
 return {
  start:ready&&(!w||(bound&&(rejectedBeforeReservation(w)||(w.state==='PASSED'&&expired))))&&(!p.productionRecovery||expired),
  refresh:bound&&w.state!=='PASSED'&&!rejectedBeforeReservation(w)&&!syncBlocked&&!recoverySubmitting,
  confirm:ready&&bound&&w.state==='AWAITING_CONFIRMATION'&&recoveryText(w.sourceConfigRef)&&
   recoveryText(w.targetConfigRef)&&w.sourceConfigRef!==w.targetConfigRef&&freshPreview,
  bound,tested,holder
 };
}
function recoveryWorkflow(p){
 const w=p.productionRecoveryWorkflow,allowed=recoveryControls(p);
 const button=(step,text,fields='',style='')=>`<button class="${style}" data-action="production-recovery" data-step="${step}" data-release-tag="${esc(p.releaseTag)}" ${fields}>${text}</button>`;
 let html='';
 if(w){
  if(!allowed.bound)return '<div class="errorbox">工作流与当前版本、包或清单不符。请核对原始记录。</div>';
  const label=Object.hasOwn(recoveryStates,w.state)?recoveryStates[w.state]:'状态未识别，请核查原任务';
  html+=`<h3>${esc(label)}</h3>${kv('工作流',esc(w.workflowId))}${kv('正式来源 / 隔离目标',esc(w.sourceConfigRef)+' → '+esc(w.targetConfigRef))}${kv('备份类型 / 操作号',esc(w.backupKind)+' · '+esc(w.backupOperationId||'待分配'))}${kv('恢复操作号',esc(w.restoreOperationId||'待分配'))}`;
  if(w.errorCode)html+=`<div class="errorbox">${esc(w.errorCode)}</div>`;
 }
 if(!capabilityAllowed('production-recovery'))return html+notice(esc(state.application.capabilityReasons?.productionRecovery||'正式恢复工作流尚未配置，请核对服务端配置。'));
 if(recoverySubmitting)return html+notice('正在提交，请等待服务端响应。');
 if(allowed.holder)html+=notice(`版本 ${esc(allowed.holder.releaseTag)} 的恢复演练尚未通过。请切换到该版本核对工作流。`);
 if(allowed.start){
  html+=`<p>请选择本次保护点的类型。增量备份须有可用的全量基线和连续父链，服务端会在启动前检查。</p><div class="actions">${button('start','全量备份','data-backup-kind="FULL"')}${button('start','增量备份','data-backup-kind="INCREMENTAL"')}</div>`;
 }else if(!w&&!allowed.tested){
  html+=notice('请选择已完成测试、尚未晋级的候选包。');
 }
 if(allowed.refresh){
  const field=`data-workflow-id="${esc(w.workflowId)}"`;
  if(w.state==='AWAITING_CONFIRMATION'){
   if(allowed.confirm){
    const {planDigest,objects,retained,expiresAt}=w.preview;
    html+=`<div class="reviewbox"><h3>仅清理隔离目标 ${esc(w.targetConfigRef)}</h3>
     ${objects.length?table(['类型','清理对象','字节数'],objects.map(o=>[esc(o.kind),esc(o.name),esc(o.bytes??'未提供')])):'<p>目标为空，无需删除对象。</p>'}
     <h3>保留项</h3><ul>${retained.map(name=>`<li>${esc(name)}</li>`).join('')}</ul>
     ${kv('清理计划 SHA256',`<span class="mono">${esc(planDigest)}</span>`)}${kv('确认截止时间',esc(expiresAt))}
     <p>确认后将按清单准备目标并恢复本次备份。禁止清理 NAS、归档、共享挂载及归属不明的对象。</p>
     ${button('confirm','核对清单并确认恢复',field+` data-plan-digest="${esc(planDigest)}"`,'danger')}</div>`;
   }else html+=notice('清理预览已过期、信息不完整或当前有任务阻断。请刷新并核查原工作流。');
  }
  html+=`<p class="sub">刷新进度可读取原任务结果，清理预览过期后可重新获取清单。刷新不会批准清理或重派任务。</p>${button('refresh','刷新演练进度',field)}`;
 }
 return html;
}
function recoveryRequest(data){
 const p=pkg(),w=p?.productionRecoveryWorkflow,{step,backupKind,workflowId,planDigest}=data;
 if(page!==5||!remoteApplication()||!p||p.releaseTag!==data.releaseTag||!['start','refresh','confirm'].includes(step)||!recoveryControls(p)[step])
  throw Error('正式演练操作已失效，请刷新并核对版本与任务。');
 if(step==='start'){
  if(!['FULL','INCREMENTAL'].includes(backupKind))throw Error('请明确选择全量或增量备份。');
  return confirm(`为版本 ${p.releaseTag} 启动正式服${backupKind==='FULL'?'全量':'增量'}备份并校验 NAS？清理隔离目标前还需单独确认。`)?{step,backupKind}:null;
 }
 if(w.workflowId!==workflowId)throw Error('工作流已变化，请刷新后重新核对。');
 if(step==='refresh')return {step,workflowId};
 if(w.preview.planDigest!==planDigest)throw Error('清理计划已变化，请重新核对清单。');
 const objects=w.preview.objects.map(o=>o.kind+' · '+o.name).join('\n');
 if(!confirm(`版本 ${p.releaseTag}\n隔离目标 ${w.targetConfigRef}\n清理计划 SHA256 ${planDigest}\n清理对象共 ${w.preview.objects.length} 项\n${objects}\n确认只清理以上对象，并在该隔离目标恢复本次备份？`))return null;
 if(pkg()!==p||p.productionRecoveryWorkflow!==w||w.preview?.planDigest!==planDigest||!recoveryControls(p).confirm)
  throw Error('清理预览已过期或发生变化，请刷新后重新核对。');
 return {step,workflowId,planDigest};
}
function productionRecoveryPanel(){
 if(!remoteApplication()||!pkg())return '';
 if(optionalRecovery())return card('晋级前可选检查',notice('本次不执行备份完整性验证和隔离恢复演练。保留常规备份和上线验收。')+
  kv('常规备份记录',esc(state.application.productionRecoverySelection.normalBackupRef)));
 const p=pkg(),proof=p.productionRecovery,backup=proof?.backup||{},archive=backup.archiveReadback||{},cleanup=proof?.cleanup||{},restore=proof?.restore||{},checks=proof?.checks||{};
 const block=deploymentBlock('promote-prod'),bound=productionRecoveryMatches(),passed=bound&&!block;
 const result=value=>value===true||value==='PASSED'||value==='SUCCEEDED'?'通过':value==='FAILED'?'失败':'未记录';
 const hash=value=>typeof value==='string'?`<span class="mono" title="${esc(value)}">${esc(value.slice(0,16))}${value.length>16?'…':''}</span>`:'未记录';
 const rows=[
  ['发布包绑定',bound?'releaseTag / package / manifest 已匹配':'缺少或不匹配'],
  ['正式来源指纹',hash(proof?.sourceFingerprint)],
  ['正式服保护点',`${esc(backup.backupKind||'未记录')} · ${esc(backup.recoveryPointRef||'未记录')}`],
  ['FULL 基线 / 增量父链',`${esc(backup.baseFullRef||'未记录或本点为 FULL')} / ${esc(backup.parentChainRef||'无')}`],
  ['恢复链摘要',hash(proof?.chainDigest)],
  ['NAS 清单 / 独立读回',`${hash(backup.manifestDigest)} · ${esc(result(archive.status))} · 全链成员 ${esc(archive.allMembersVerified===true?'已核对':'未核对')} · ${esc(archive.checkedAt||'未记录')}`],
  ['隔离目标身份',`${esc(proof?.targetConfigRef||'未记录')} · ${hash(proof?.targetFingerprint)}`],
  ['隔离目标清理',`${esc(result(cleanup.confirmed===true&&cleanup.planDigest===cleanup.previewDigest&&cleanup.planDigest===cleanup.confirmedDigest?'PASSED':'UNKNOWN'))} · 摘要 ${hash(cleanup.planDigest)} · ${esc(cleanup.confirmedAt||'未确认时间')}`],
  ['隔离恢复',`${esc(result(restore.state))} · ${esc(restore.recoveryPointRef||'未记录')} · ${esc(restore.completedAt||'未记录')}`],
  ['数据库 / 对象 / 版本配置',`${esc(result(checks.database))} / ${esc(result(checks.objects))} / ${esc(result(checks.versionConfig))}`],
  ['健康 / 关键页面',`${esc(checks.backendHealth==='UP'?'UP':'未记录')} / ${esc(checks.frontendHttpStatus===200?'HTTP 200':'未记录')} / ${esc(result(checks.keyBusinessPages))}`],
  ['检查时间 / 有效期',`${esc(checks.checkedAt||'未记录')} / ${esc(proof?.expiresAt||'未记录')}`]
 ].map(([label,value])=>[esc(label),value]);
 return card('晋级前正式服保护点与隔离恢复演练',`<div class="pad">${notice(esc(block||'服务端已接受当前发布包绑定的恢复演练证明。'))}<p>当前操作包固定为 <span class="mono">${esc(p.releaseTag)}</span>。</p>${recoveryWorkflow(p)}${table(['证据项','服务端记录'],rows)}<div class="reviewbox">${passed?'服务端晋级门禁已放行当前包。':'演练完成后，仍须由服务端校验本次恢复证明。'}</div></div>`);
}
const testDeploymentAction=(stage,p)=>{const retry=remoteApplication()&&state.testRetries?.[selected];const button=action(retry?'按原包重试测试发布':'发布到测试服','publish-test',stage==='built'&&!p?.baseline);return retry?button.replace('data-action="publish-test"',`data-action="publish-test" data-retry-of="${esc(retry)}"`)+notice('已核对并恢复原起点；本次新尝试保留原任务 '+esc(retry)+' 的恢复资料和失败记录。'):button;};
const running=()=>state.jobs.some(j=>j.status==='running'||(j.status==='interrupted'&&unresolved(j)));
const pendingTestLogin=()=>{
 const original=pkg()?.outcomes?.test?.deployment?.jobId;
 return state.jobs.find(j=>j.id===original&&j.action==='publish-test'&&j.target==='test'&&
  j.releaseTag===selected&&j.externalPackageBinding&&j.status==='failed'&&!technicallyReconciled(j));
};
const testAcceptance=()=>remoteApplication()?(pendingTestLogin()?'verify-test':'mark-tested'):'function-passed';
const rehearsalAcceptance=()=>remoteApplication()?'accept-rehearsal':'mark-tested';
const activeRehearsal=()=>pkg()?.rehearsals?.find(r=>r.id===pkg().activeRehearsal);
const sourceKey=()=>`releaseCenterRehearsalSource:${selected}`;
const rehearsalSource=()=>remoteApplication()?'prod':appSession.getItem(sourceKey())||'';
const statusText=value=>({'restore-ready':'副本已恢复，待核对','restore-passed':'恢复验证通过',succeeded:'执行成功',failed:'执行失败',interrupted:'执行中断',running:'执行中',ready:'基线已准备',upgraded:remoteApplication()?'升级完成，待技术检查':'升级完成，待业务验收',passed:remoteApplication()?'原记录已通过':'业务验收通过'}[value]||value||'尚未执行');
const pretty=value=>typeof value==='string'?value:JSON.stringify(value,null,2);
const testTailRoot=j=>{if(!remoteApplication())return null;const root=j.action==='resolve-task'&&j.originalDeploymentJobId?state.jobs.find(x=>x.id===j.originalDeploymentJobId):j;return root&&unresolved(root)&&root.action==='publish-test'&&root.target==='test'&&root.effectsStarted&&root.releaseTag===j.releaseTag?root:null;};
const preparationPhase=j=>j.continuationRemotePhase||j.remotePhase;
const preparationTailRoot=j=>{if(!remoteApplication())return null;if(j.action==='resolve-task'&&(j.target!=='rehearsal'||j.sourceEnv!=='prod'||j.payload?.decision!=='retry'))return null;const root=j.action==='resolve-task'&&j.originalPreparationJobId?state.jobs.find(x=>x.id===j.originalPreparationJobId):j;return root&&unresolved(root)&&root.action==='prepare-rehearsal'&&root.target==='rehearsal'&&root.sourceEnv==='prod'&&root.effectsStarted&&root.remoteStatusRequired&&((preparationPhase(root)==='restore-starting'&&root.remoteProgress?.status==='failed')||(preparationPhase(root)==='capture-complete'&&root.remoteProgress?.status==='succeeded'&&root.remoteProgress?.phase==='capture-complete'))&&!root.remoteStatusError&&root.remoteProgress.jobId===root.id&&root.releaseTag===j.releaseTag?root:null;};
const restoredDeployment=j=>remoteApplication()&&j.effectsStarted&&['publish-test','upgrade-rehearsal','promote-prod','promote-backup'].includes(j.action);
const actionTarget={ 'publish-test':'test','function-passed':'test','prepare-rehearsal':'rehearsal','upgrade-rehearsal':'rehearsal','mark-tested':'test','accept-rehearsal':'rehearsal','promote-prod':'prod','accept-prod':'prod','promote-backup':'backup','accept-backup':'backup','verify-prod':'prod','verify-backup':'backup'};
actionTarget['verify-test']='test';
const targetForAction=id=>id==='mark-tested'&&!remoteApplication()?'rehearsal':actionTarget[id];
const targetName=env=>remoteApplication()?(state.application.targets?.[env]?.label||{test:'测试服',prod:'正式服',backup:'备用服',rehearsal:'隔离验证'}[env]||env||'未指定'):({test:'测试服',prod:'演示正式服',backup:'演示备用服',rehearsal:'隔离验证'}[env]||env||'未指定');
const targetAddress=env=>remoteApplication()?(state.application.targets?.[env]?.url||'未配置运行入口'):`127.0.0.1:${state.application.ports?.[env]}`;
const maintenanceText=env=>{const entry=state.environments[env];return entry?.maintenanceUnknown||entry?.maintenanceError?'维护状态无法确认 · 需技术核对':entry?.maintenance===true?'维护中 · 写入暂停':entry?.maintenance===false?'业务写入状态：开放':'维护状态尚未读取';};
const detail=()=>{let p=pkg();return p?`<div class="pad">${kv('固定发布版本',`<span class="mono">${esc(p.releaseTag)}</span>`)}${kv('Git 提交',`<span class="mono">${esc(p.gitCommit.slice(0,12))}</span>`)}${kv('包 SHA256',`<span class="mono" title="${esc(p.packageSha256)}">${esc(p.packageSha256.slice(0,24))}…</span>`)}${kv('当前阶段',badge(p.stage))}${p.portableLocalOmission?kv('本机资料','未携带此历史包，仅可查看记录；不能在本机重新发布或恢复。'):''}${kv('用途',p.baseline?(remoteApplication()?'只读登记基线':'已登记演示基线'):'候选完整发布包')}</div>`:'<div class="pad sub">尚无构建完成的发布包。</div>'};
const flow=n=>{const steps=['构建发布包',remoteApplication()?'测试服技术检查':'测试服验收',...(directWorkflow()?[]:['隔离升级验证']),'正式服发布','备用服发布'];const current=directWorkflow()&&n>2?n-1:n;return `<section class="card flow">${steps.map((x,i)=>`<div class="step ${i<current?'done':i===current?'current':''}"><div class="num">${i<current?'✓':i+1}</div><span>${x}</span></div>`).join('')}</section>`;};
function envlink(env,observation=state.environments[env]){
 if(!observation)return '';
 if(!remoteApplication())return `<a class="button envlink" target="_blank" rel="noopener" href="http://127.0.0.1:${state.application.ports[env]}">打开${{test:'测试',prod:'演示正式',backup:'演示备用',rehearsal:'隔离验证'}[env]}系统 ↗</a>`;
 const target=state.application.targets?.[env],entry=observation;
 if(entry.maintenanceUnknown||entry.maintenanceError)return '<div class="sidenote">维护状态待核对，暂不提供验收入口。</div>';
 const url=entry.maintenance===true?target?.acceptanceUrl:target?.url;
 if(!url)return `<div class="sidenote">${entry.maintenance===true?'维护验收入口尚未配置':'运行入口尚未配置'}</div>`;
 if(!/^https?:\/\//i.test(url))return '<div class="errorbox">运行入口必须配置为有效 HTTP(S) URL。</div>';
 return `<a class="button envlink" target="_blank" rel="noopener" href="${esc(url)}">打开${esc(targetName(env))}${entry.maintenance===true?'维护验收入口':'系统'} ↗</a>`;
}
async function api(path,body,identity=applicationId){const token=localStorage.getItem('token');if(!token)throw Error('请先登录 Spug，再进入发布中心。');const route=path==='applications'?path:'applications/'+encodeURIComponent(identity)+'/'+path;const response=await fetch('api/'+route,{method:body?'POST':'GET',headers:{'X-Token':token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,cache:'no-store'});const data=await response.json();if(!response.ok)throw Error(data.error||'请求失败');return data;}
function actualVersionCards(){
 const controls=`<div class="card pad"><button class="primary" data-read-versions ${versionsLoading||databaseLoading?'disabled':''}>${versionsLoading||databaseLoading?'正在读取三服…':capability('databaseVersions')===true?'刷新三服版本与数据库':'读取三服实际版本'}</button><p class="sub">直接读取三服实际版本${capability('databaseVersions')===true?'，同时对比数据库结构和迁移记录':''}。恢复备份后可能与发布记录不同；读取不会更新发布基线。</p>${versionsError?`<div class="errorbox">${esc(versionsError)}</div>`:''}</div>`;
 const cards=['test','prod','backup'].map(env=>{
  const value=liveVersions?.targets?.[env],version=value?.version,record=state.environments[env];
  const comparison=value?.matchesRecorded===true?badge('与登记版本一致','green'):value?.matchesRecorded===false?badge('与登记版本不同','orange'):badge('未完成版本比对','gray');
  const components=value?.components||{};
  return `<div class="card pad"><div class="envtop"><span class="envname">${esc(targetName(env))}</span>${badge(versionsLoading?'读取中':value?.status==='ok'?'已读取':value?'读取未完整':'尚未读取',value?.status==='ok'&&!versionsLoading?'green':'orange')}</div><div class="envhost">${esc(targetAddress(env))}</div><div class="sub">实际程序版本</div><div class="version">${versionsLoading?'正在读取…':esc(version?.releaseTag||'无法确认')}${!versionsLoading&&version?.frontendPatchTag?'<small>前端补丁 '+esc(version.frontendPatchTag)+'</small>':''}${!versionsLoading&&version?.backendPatchTag?'<small>后端补丁 '+esc(version.backendPatchTag)+' · JAR '+esc(version.backendJarSha256?.slice(0,12))+'</small>':''}</div>${!versionsLoading?comparison:''}${kv('最近登记版本',esc(record?.releaseTag||'尚未登记'))}${kv('实际读取时间',esc(value?.observedAt||'尚未读取'))}${!versionsLoading?Object.entries(components).map(([role,c])=>kv(role==='backend'?'后端容器':'前端容器',`${c.running?'运行中':'已停止'}<small class="mono">${esc(c.imageId)}</small>`)).join(''):''}${!versionsLoading&&(value?.error||value?.errors?.length)?`<div class="errorbox">${esc(value.error||(value.errors||[]).join('; '))}</div>`:''}${!versionsLoading&&value?.status==='ok'?envlink(env,{maintenance:value.maintenance}):''}</div>`;
 }).join('');
 const comparisons=!versionsLoading&&liveVersions?card('三服程序一致性',table(['对比','主版本及前后端补丁','前端镜像','后端镜像'],[['test','prod'],['test','backup'],['prod','backup']].map(([left,right])=>{
  const a=liveVersions.targets[left],b=liveVersions.targets[right],valid=a?.status==='ok'&&b?.status==='ok';
  const same=role=>valid&&a.components?.[role]?.imageId&&b.components?.[role]?.imageId?a.components[role].imageId===b.components[role].imageId:null;
  return [esc(targetName(left)+' ↔ '+targetName(right)),databaseMatch(valid?a.version.releaseTag===b.version.releaseTag&&(a.version.frontendPatchTag||null)===(b.version.frontendPatchTag||null)&&(a.version.backendPatchTag||null)===(b.version.backendPatchTag||null)&&(a.version.backendJarSha256||null)===(b.version.backendJarSha256||null):null),databaseMatch(same('frontend')),databaseMatch(same('backend'))];
 }))):'';
 return controls+'<div class="grid three">'+cards+'</div>'+comparisons;
}
async function readCurrentVersions(){
 const epoch=selectionEpoch,identity=applicationId;
 if(versionsLoading)return;
 versionsLoading=true;versionsAttempted=true;versionsError='';liveVersions=null;render();
 try{const result=await api('current-versions',undefined,identity);if(epoch!==selectionEpoch)return;if(result.applicationId!==identity)throw Error('实际版本响应的应用身份不符');liveVersions=result;}
 catch(exc){if(epoch===selectionEpoch){liveVersions=null;versionsError='读取实际版本失败：'+exc.message;}}
 finally{if(epoch===selectionEpoch){versionsLoading=false;render();}}
}
const databaseSections={tables:'表',columns:'字段',indexes:'索引组成列',constraints:'约束',foreignKeys:'外键组成列',foreignKeyRules:'外键规则',checks:'检查约束',views:'视图',triggers:'触发器',routines:'存储程序',parameters:'程序参数',events:'事件',databaseOptions:'数据库选项'};
const databaseMatch=value=>value===true?badge('一致','green'):value===false?badge('不一致','orange'):badge('无法确认','gray');
function databasePanel(){
 if(!remoteApplication()||capability('databaseVersions')!==true)return '';
 const result=databaseVersions;
 const button=`<button class="primary" data-read-databases ${databaseLoading?'disabled':''}>${databaseLoading?'正在读取三服数据库…':'读取并对比三服数据库'}</button>`;
 let body='<p class="sub">只读比较当前数据库结构和有效迁移记录，不比较业务数据，不更新发布基线。发布或恢复过程中结果可能变化，请在操作结束后重新读取。</p>';
 if(databaseError)body+=`<div class="errorbox">${esc(databaseError)}</div>`;
 if(databaseLoading)body+=notice('正在读取三服系统元数据及迁移记录，不导出完整数据库。');
 else if(result){
  body+=`<p>${badge(result.status==='identical'?'三服结构与迁移一致':result.status==='different'?'三服数据库存在差异':'三服一致性无法确认',result.status==='identical'?'green':result.status==='different'?'orange':'gray')} <span class="sub">结果时间：${esc(result.observedAt)} · ${esc(result.algorithm)}</span></p>`;
  body+='<div class="database-scroll">'+table(['环境','数据库 / MySQL','表 / 字段','有效迁移','结构摘要','采集时间'],['test','prod','backup'].map(env=>{
   const v=result.targets[env],valid=v?.status==='ok',m=v?.migrations,s=v?.schema;
   return [esc(targetName(env)),valid?`${esc(v.database)}<small>MySQL ${esc(v.mysqlVersion)}</small>`:badge('无法确认','gray'),valid?`${s.counts.tables} / ${s.counts.columns}`:'—',valid?`${m.count}${m.healthy?'':'<small class="dangertext">存在未成功记录或摘要冲突</small>'}`:'—',valid?`<span class="mono" title="${esc(s.sha256)}">${esc(s.sha256.slice(0,12))}…</span>`:'—',`${esc(v?.observedAt||'未取得')}<small>${esc(v?.error||'')}</small>`];
  }))+'</div>';
  for(const pair of result.comparisons){
   const title=esc(targetName(pair.left)+' ↔ '+targetName(pair.right));
   const planKey=`database-diff:${applicationId}:${pair.left}:${pair.right}`;
   body+=`<details class="migration-plan" data-plan-key="${esc(planKey)}" ${sessionStorage.getItem(planKey)==='open'?'open':''}><summary>${title}　结构 ${databaseMatch(pair.schemaEqual)}　迁移 ${databaseMatch(pair.migrationsEqual)}</summary>`;
   if(pair.status==='unknown')body+=notice('至少一侧读取未完成、采集期间发生变化，或迁移记录存在异常，无法确认一致。');
   if(pair.structureDifferenceCount!==undefined){
    body+=`<p class="sub">结构差异 ${pair.structureDifferenceCount} 项；迁移差异 ${pair.migrationDifferenceCount} 项。每类最多显示 ${pair.detailsLimit} 项。</p>`;
    const changes=pair.structureDifferences.map(d=>[esc(databaseSections[d.section]||d.section),esc(d.name),esc(d.kind==='onlyLeft'?'仅'+targetName(pair.left)+'存在':d.kind==='onlyRight'?'仅'+targetName(pair.right)+'存在':'定义不同')]);
    if(changes.length)body+='<div class="database-scroll">'+table(['类型','对象','差异'],changes)+'</div>';
    const migrationSide=v=>v?`${esc(v.status)}<small class="mono">${esc(v.sha256)}</small>`:'无记录';
    if(pair.migrationDifferences.length)body+='<div class="database-scroll">'+table(['迁移编号',esc(targetName(pair.left)),esc(targetName(pair.right))],pair.migrationDifferences.map(d=>[esc(d.migrationId),migrationSide(d.left),migrationSide(d.right)]))+'</div>';
   }
   body+='</details>';
  }
 }else body+=notice('尚未读取，点击右上方按钮获取三服当前数据库状态。');
 return card('三服数据库一致性',`<div class="pad">${body}</div>`,button);
}
async function readDatabaseVersions(){
 const epoch=selectionEpoch,identity=applicationId;
 if(databaseLoading)return;
 databaseLoading=true;databaseError='';databaseVersions=null;render();
 try{const result=await api('database-versions',undefined,identity);if(epoch!==selectionEpoch)return;if(result.applicationId!==identity)throw Error('数据库响应的应用身份不符');databaseVersions=result;}
 catch(exc){if(epoch===selectionEpoch){databaseVersions=null;databaseError='数据库对比失败：'+exc.message;}}
 finally{if(epoch===selectionEpoch){databaseLoading=false;render();}}
}
async function refreshActualEnvironments(){
 if(versionsLoading||databaseLoading)return;
 await Promise.all([readCurrentVersions(),...(capability('databaseVersions')===true?[readDatabaseVersions()]:[])]);
}
function remoteExecution(j){
 if(!j.remoteStatusRequired)return '';
 if(j.remoteStatusError)return kv('远端执行状态','查询失败，结果待核实：'+esc(j.remoteStatusError));
 const r=j.remoteProgress;
 if(!r)return kv('远端执行状态','尚未取得回执，不能重复启动');
 const text={running:'远端仍在执行',succeeded:'远端阶段已完成；整体准备结果以任务验收为准',failed:'远端阶段失败',unknown:'进程已退出，阶段结果不确定'}[r.status]||'结果待核实';
 return kv('远端执行状态',esc(text))+kv('远端阶段',esc(r.phase))+kv('阶段记录时间',esc(r.observedAt));
}
function migrationPlan(j){
 const plan=j.migrationPlan;
 if(plan?.detailsAvailable)return `<details data-job-evidence><summary>迁移计划：${esc(plan.itemCount)} 项 · 发布范围排除 ${esc(plan.excludedCount)} 项</summary><button data-job-plan="${esc(j.id)}">读取迁移明细</button><div data-plan-output></div></details>`;
 if(!Array.isArray(plan?.items))return '';
 const actions={APPLY:'执行迁移',SKIP_ALREADY_APPLIED:'已执行，保留历史',SKIP_ENV_NOT_ALLOWED:'目标环境不适用',SKIP_SCOPE_EXCLUDED:'发布范围排除',SKIP_IMMUTABLE:'由后继迁移替代',BLOCKED_LEDGER_STATE:'阻断：迁移台账异常',BLOCKED_CHECKSUM_MISMATCH:'阻断：校验和不符',BLOCKED_DEPENDENCY_MISSING:'阻断：缺少依赖',BLOCKED_PREREQUISITE_MISSING:'阻断：缺少前置条件',BLOCKED_SCOPE_DEPENDENCY:'阻断：依赖不在发布范围'};
 const excluded=plan.items.filter(item=>item.action==='SKIP_SCOPE_EXCLUDED').length;
 const planKey=storageKey('migrationPlan:'+j.id),expanded=sessionStorage.getItem(planKey)==='open';
 const rows=plan.items.map(item=>[esc(item.migrationId),esc(actions[item.action]||item.action),esc(item.reason||'未记录原因'),esc(item.allowedPublishScopes?.length?item.allowedPublishScopes.join('、'):'未限定')]);
 return `<details class="migration-plan" data-plan-key="${esc(planKey)}"${expanded?' open':''}><summary>迁移计划：${plan.items.length} 项${excluded?' · 发布范围排除 '+excluded+' 项':''}</summary><div class="sub">目标：${esc(targetName(plan.targetEnvironment))} · 本次发布范围：${esc(plan.publishScope||'未记录')}</div><div class="migration-plan-table">${table(['迁移编号','计划动作','原因','适用发布范围'],rows)}</div></details>`;
}
function jobDetail(j){return j.detailPath?`<details data-job-evidence><summary>完整任务证据</summary><button data-job-detail="${esc(j.id)}">读取完整记录</button><pre class="code"></pre></details>`:'';}
function jobResult(j){
 if(j.action==='check-prerequisites')return precheckResult(j)+jobDetail(j);
 if(!j.result)return jobDetail(j);
 if(j.resultDetailsAvailable)return notice(esc(j.result.detail||'核对结果已记录'))+jobDetail(j);
 if(['inspect-interruption','reconcile-interruption'].includes(j.action))return notice(esc(j.result.detail||'核对结果已记录'))+`<details><summary>查看中断核对证据</summary><pre class="code">${esc(pretty(j.result))}</pre></details>`;
 if(!['recover-release','accept-recovery'].includes(j.action))return kv('执行结果',esc(pretty(j.result)))+jobDetail(j);
 return kv('恢复后的程序版本',esc(j.result.releaseTag))+kv('业务访问',j.result.maintenance===true?'维护中，等待恢复验收':'旧版本已开放')+`<details><summary>查看恢复技术回执</summary><pre class="code">${esc(pretty(j.result.receipt))}</pre></details>`+jobDetail(j);
}
function cleanupResult(j){
 const report=j.postReleaseCleanup||j.result?.postReleaseCleanup;if(!report)return '';
 const rows=Object.entries(report.environments||{}).map(([env,r])=>{
  const removed=r.removed||[],count=kind=>removed.filter(x=>x.kind===kind).length;
  return [esc(targetName(env)),esc(r.status),`容器 ${count('container')} · 镜像 ${count('image')} · 文件 ${count('file')}`,esc(String(r.bytes||0)),esc(String(r.freeBytesDelta??'未测量')),esc((r.retained||[]).map(x=>x.reason).filter(Boolean).join('；')),esc(r.error||'')];
 });
 const original=j.cleanupOf||j.id,canRetry=!state.jobs.some(x=>x.status==='running');
 return `<details><summary>发布后资源清理：${esc(report.status)}</summary><p class="sub">文件字节为删除文件的合计；磁盘可用变化可能受并发业务影响，镜像共享层不重复计数。当前版本、最近恢复点和未核销现场保留。</p>${report.error?`<div class="errorbox">${esc(report.error)}</div>`:''}${table(['目标','状态','已删除','文件字节','磁盘可用变化','保留原因','错误'],rows)}<button data-action="retry-release-cleanup" data-job-id="${esc(original)}" ${canRetry?'':'disabled'}>重新检查并清理失效资源</button><details><summary>逐项计划和清理回执</summary><pre class="code">${esc(pretty(report))}</pre></details></details>`;
}
function completedRecoveries(p){
 return Object.entries(p.outcomes||{}).filter(([env,result])=>result.recovery?.status==='accepted').map(([env,result])=>{
  const job=state.jobs.find(j=>j.id===result.recovery.originalJobId);
  return `<div class="pad" data-recovery-completed>${notice(esc(targetName(env))+'：升级前版本已恢复并开放。')}${kv('已恢复版本',esc(job?.resolution?.restoredReleaseTag||job?.originState?.releaseTag||'未记录'))}${kv('恢复验收结果',esc(result.recovery.note))}${kv('验收人 / 时间',esc(result.recovery.actor)+' / '+esc(result.recovery.time))}<p class="sub">原失败记录继续保留；此候选版本没有发布成功。</p></div>`;
 }).join('');
}
function buildJobBadge(j){
 const c=j.buildWorktreeCleanup?.status;
 if(j.status==='succeeded'&&j.sealedPackage&&c&&c!=='passed')return badge(c==='blocked'?'包已构建，收尾受阻':'包已构建，待收尾',c==='blocked'?'red':'orange');
 return badge(statusText(j.status),j.status==='failed'?'red':j.status==='succeeded'?'green':'orange');
}
function buildCloseout(j){
 const r=j.buildWorktreeCleanup;if(!r)return '';
 const labels={pending:'工作区清理中，任务尚未收尾',passed:'工作区清理完成',blocked:'工作区清理受阻，任务尚未收尾',verified:'来源核验通过，待删除'};
 return `<details open><summary>${esc(labels[r.status]||'工作区收尾待核实')}</summary>${r.reason?`<div class="errorbox">${esc(r.reason)}</div>`:''}<p class="sub">发布包与清理状态分别记录；清理完成前不能将整个任务视为已收尾。</p><pre class="code">${esc(pretty(r))}</pre></details>`;
}
function buildPipelineResult(j){
 const branches=j.buildPipelines;if(!branches)return '';
 const labels={pending:'等待开始',running:'运行中',passed:'分支完成',failed:'失败',cancelled:'已取消'};
 return `<section class="reviewbox"><h3>前后端构建进度</h3>${['backend','frontend'].map(role=>{const r=branches[role]||{};return `<div>${kv(role==='backend'?'后端构建':'前端构建',esc(labels[r.status]||'状态未知，请核对'))}${r.stage?kv('阶段',esc(r.stage)):''}${r.waitingFor==='image-slot'?`<p class="sub">等待镜像构建名额</p>`:''}${r.startedAt?kv('开始时间',esc(r.startedAt)):''}${r.finishedAt?kv('结束时间',esc(r.finishedAt)):''}${r.error?`<div class="errorbox">${esc(r.error)}</div>`:''}</div>`;}).join('')}<p class="sub">两分支完成后还需统一校验和封包，任务结果见完整执行记录。</p></section>`;
}
let prepareTestSelected,earlyProdOriginCheckSelected;
function resetBuildOptions(){
 prepareTestSelected=!(applicationId==='intruoyi' && new URLSearchParams(location.search).get('online')==='1');
 earlyProdOriginCheckSelected=false;
}
resetBuildOptions();
function testPreparationOption(){
 if(!remoteApplication())return '';
 let html='';
 if(capability('parallelTestPreparation'))html+=`<div class="field"><label><input type="checkbox" id="prepare-test" ${prepareTestSelected?'checked':''}> 构建时提前停写并备份测试服</label><small>默认勾选，构建和备份并行。测试服将保持停写，直到发布或核对后取消准备。只需本地构建时，请取消勾选。</small></div>`;
 if(capability('earlyProdOriginCheck'))html+=`<div class="field"><label><input type="checkbox" id="early-prod-origin-check" ${earlyProdOriginCheckSelected?'checked':''}> 构建时提前检查正式服起点</label><small>仅执行只读差异预警；不能代替正式发布阶段的实时检查，默认关闭。</small></div>`;
 return html;
}
function earlyProdOriginCheckResult(j){
 const r=j.earlyProdOriginCheck;if(!r)return '';
 const labels={running:'构建期间只读检查中',passed:'检查完成，未发现起点差异',warning:'发现差异或检查未完成，请查看证据'};
 return `<section class="reviewbox"><h3>正式服起点提前检查</h3>${kv('检查结果',esc(labels[r.status]||'状态未知，请核对原任务'))}${r.error?`<div class="errorbox">${esc(r.error)}</div>`:''}<p class="sub">只读检查结果仅作提前预警，正式发布仍会重新核对实时起点和准入条件。</p></section>`;
}
function testPreparationResult(j){
 const r=j.testPreparation;if(!r)return '';
 const labels={'not-started':'准备未开始',preparing:'正在停写并备份',prepared:'备份完成，保持停写',aborted:'准备已取消，恢复结果见回执','recovery-required':'结果待核对，禁止继续发布',deployed:'已接续发布',recovered:'已恢复原版本，准备占用已释放'};
 const canAbort=remoteApplication()&&capability('parallelTestPreparation')&&j.action==='build-release'&&['succeeded','failed','interrupted'].includes(j.status)&&['prepared','recovery-required'].includes(r.status)&&!state.jobs.some(x=>x.status==='running');
 const noteKey='test-preparation-abort:'+j.id;
 return `<section class="reviewbox" data-test-preparation="${esc(j.id)}"><h3>构建与测试服准备</h3>${kv('本地构建',j.sealedPackage?'发布包已封存':esc(statusText(j.status)))}${kv('测试服准备',esc(labels[r.status]||'状态未知，请核对原任务'))}${r.error?`<div class="errorbox">${esc(r.error)}</div>`:''}<p class="sub">${r.status==='not-started'?'只读预检未通过，准备未开始；未停止测试服，无需恢复。':'准备完成不代表发布完成。取消前将核对原远端任务与恢复条件，无法证明安全时保持停写并报告。'}</p>${canAbort?`<div class="field"><label>取消原因与核对依据（至少5字）</label><textarea class="input" rows="2" data-draft-key="${esc(noteKey)}" data-test-preparation-note>${esc(appSession.getItem(noteKey)||'')}</textarea></div><button data-action="abort-test-preparation" data-job-id="${esc(j.id)}">核对后取消准备并恢复原服务</button>`:''}</section>`;
}
function logs(all=false){
 const jobs=state.jobs.filter(j=>all||!selected||j.releaseTag===selected||(j.action==='build-release'&&j.status==='running'));
 return card('实际执行记录',jobs.length?`<div class="pad">${jobs.map(j=>`<article class="task-record"><h3>${esc(j.action)} ${buildJobBadge(j)}</h3><div class="sub">任务 ${esc(j.id)} · 操作人 ${esc(j.actor)} · ${esc(j.createdAt)}</div>${kv('阶段 / 目标',esc(j.target||j.env||j.payload?.target||targetForAction(j.action)||'构建/登记'))}${j.currentStep?kv('当前或失败步骤',esc(pretty(j.currentStep))):''}${historicalBusinessFailure(j)?notice('历史业务问题：保留原失败记录，不属于当前三项发布成功判据。'):''}${j.error?`<div class="errorbox">${esc(j.error)}</div>`:''}${remoteExecution(j)}${migrationPlan(j)}${cleanupResult(j)}${buildCloseout(j)}${buildPipelineResult(j)}${testPreparationResult(j)}${earlyProdOriginCheckResult(j)}${jobResult(j)}${j.outcomes?`<pre class="code">${esc(pretty(j.outcomes))}</pre>`:''}${j.payload?.note?kv(remoteApplication()?'任务备注':'本次人工备注',esc(j.payload.note)):''}${technicallyReconciled(j)?notice('后续真实技术检查已通过：'+esc(j.reconciledBy)+'；本条原失败记录保留。'):''}${j.resolution?`<div class="reviewbox"><h3>原任务技术处理（保留原执行状态）</h3>${kv('决定',j.resolution.decision==='preparation-not-started'?'只读预检未通过，准备未开始；未停止测试服，无需恢复':j.resolution.decision==='reconciled'?'中断已核对，具体结果见关联核对任务':j.resolution.decision==='restored'?'已恢复升级前版本并开放业务':j.resolution.decision==='retry'?(j.resolution.originalBuildJobId?'原包已校验并重新上传 NAS，尚未部署':j.resolution.resumeReceipt?(j.resolution.originalPreparationJobId?(j.resolution.resumeReceipt.kind==='captured-transfer'?'原快照传输与恢复完成，候选升级仍需单独执行':'保留隔离副本启动尾段恢复完成，候选升级仍需单独执行'):remoteApplication()?'同包测试部署收尾完成，技术结果见三项检查':'同包测试部署收尾完成，仍需功能验收'):'核对通过，允许返回原阶段操作'):'核对通过，放弃本任务')}${kv('核对任务',esc(j.resolution.jobId))}${j.resolution.supersededBy?kv('已验收替代版本',esc(j.resolution.supersededBy)):''}${kv('处理人 / 时间',esc(j.resolution.actor)+' / '+esc(j.resolution.time))}<p>${esc(j.resolution.note)}</p></div>`:''}<pre class="code">${esc((j.logs||[]).map(l=>l.time+'  '+l.message).join('\n'))}</pre></article>`).join('')}</div>`:'<div class="pad sub">尚未执行此包任务。</div>');
}
function technicalEvidence(p,env,evidence=p.outcomes?.[env]?.technical){
 const owner=state.jobs.find(job=>job.id===evidence?.jobId);
 const bound=!!owner&&owner.releaseTag===p.releaseTag&&owner.target===env&&evidence.env===env&&evidence.releaseTag===p.releaseTag&&evidence.packageSha256===p.packageSha256;
 const status=bound&&['running','passed','failed'].includes(evidence.status)?evidence.status:'pending';
 const checks=['version','upgrade','login'].map(key=>{const value=bound?evidence.checks?.[key]:null;return {key,status:['pending','running','passed','failed'].includes(value?.status)?value.status:'pending',error:value?.error};});
 return {evidence,bound,checks,status:status==='passed'&&(owner.status!=='succeeded'||!checks.every(check=>check.status==='passed'))?'pending':status};
}
function technicalBadge(status){return badge({pending:'待查',running:'进行中',passed:'通过',failed:'失败'}[status]||'待查',status==='passed'?'green':status==='failed'?'red':status==='running'?'orange':'gray');}
function technicalResults(p){
 const rows=(directWorkflow()?['test','prod','backup']:['test','rehearsal','prod','backup']).map(env=>{
  const record=technicalEvidence(p,env),deployment=p.outcomes?.[env]?.deployment;
  const cells=record.checks.map(check=>technicalBadge(check.status)+(check.error?`<small>${esc(check.error)}</small>`:''));
  const openingError=record.bound&&record.evidence.phase==='opening'&&record.evidence.opening?.status==='failed';
  return [esc(targetName(env)),deployment?badge(statusText(deployment.status),deployment.status==='succeeded'?'green':deployment.status==='failed'?'red':'orange'):'尚未执行',...cells,technicalBadge(record.status)+(openingError?`<small>入口开放失败：${esc(record.evidence.opening.error||record.evidence.error||'请查看原任务并核对实际开放状态')}</small>`:''),esc(record.bound?record.evidence.jobId:record.evidence?'证据未绑定当前包':'尚无技术检查记录')];
 });
 const history=(p.acceptances||[]).map(record=>`<div class="reviewbox"><h3>${esc(record.action)} · 历史业务记录</h3>${kv('原任务 / 时间',esc(record.jobId||'未绑定')+' / '+esc(record.time))}<p>${esc(record.note)}</p></div>`).join('');
 const oldOutcomes=['test','rehearsal'].flatMap(env=>{const old=p.outcomes?.[env]?.acceptance;return old?[`<div class="reviewbox"><h3>${esc(targetName(env))} · 历史业务验收 ${esc(old.status)}</h3>${kv('原任务',esc(old.jobId))}<p>${esc(old.note||old.error||'未记录备注')}</p></div>`]:[];}).join('');
 const formal=['prod','backup'].map(env=>{const item=p.outcomes?.[env]?.acceptance;return [esc(targetName(env)),item?badge(item.status==='passed'?'业务验收通过':'业务验收失败',item.status==='passed'?'green':'red'):'等待业务验收',esc(item?.note||'—'),esc(item?.jobId||'—')];});
 return card('正式与备用业务验收',table(['环境','业务验收','验收说明','验收任务'],formal))+card('三项技术发布检查',`<div class="pad sub">版本与镜像、迁移与启动、Playwright 真实认证登录并进入页面分别记录；正式和备用服技术检查通过后，仍须人工业务验收才能开放业务。</div>`+table(['环境','部署执行','版本与镜像','迁移完整与启动正常','真实登录并进入页面','技术检查结果','检查任务'],rows))+(history||oldOutcomes?card('历史业务记录（不属于当前发布成功判据）',`<div class="pad">${history}${oldOutcomes}</div>`):'');
}
function stageResults(){
 const p=pkg();if(!p)return '';
 if(remoteApplication())return technicalResults(p);
 const jobs=state.jobs.filter(j=>j.releaseTag===selected);
 const stages=[['test','publish-test',testAcceptance()],['rehearsal','upgrade-rehearsal',rehearsalAcceptance()],['prod','promote-prod','accept-prod'],['backup','promote-backup','accept-backup']];
 const rows=stages.map(([env,deployAction,acceptAction])=>{
  const deploy=jobs.find(j=>j.action===deployAction),accepted=jobs.find(j=>j.action===acceptAction);
  const outcome=p.outcomes?.[env],deployment=outcome?.deployment,acceptance=outcome?.acceptance;
  const deploymentText=deployment?badge(statusText(deployment.status),deployment.status==='succeeded'?'green':deployment.status==='failed'?'red':'orange'):(deploy?`无独立记录；原任务：${badge(statusText(deploy.status),deploy.status==='succeeded'?'green':'orange')}`:'尚未执行');
  const acceptanceText=acceptance?badge(acceptance.status==='passed'?'业务验收通过':'业务验收失败',acceptance.status==='passed'?'green':'red')+(acceptance.note?`<small>${esc(acceptance.note)} · ${esc(acceptance.actor)} · ${esc(acceptance.time)}</small>`:''):(accepted?`无独立记录；原任务：${badge(statusText(accepted.status),accepted.status==='succeeded'?'green':'orange')}`:'尚未业务验收');
  return [esc(targetName(env)),deploymentText,acceptanceText,`<div>执行：${esc(deployment?.jobId||deploy?.id||'—')}</div><div>验收：${esc(acceptance?.jobId||accepted?.id||'—')}</div>`,esc(deployment?.status==='failed'?deployment.step||deployment.error||'见原任务错误':deploy?.error?deploy.currentStep||'见原任务错误':'—')];
 });
 const notes=(p.acceptances||[]).map(a=>`<div class="reviewbox"><h3>${esc(a.action)} · ${a.action==='reject-acceptance'?'验收失败': '人工验收记录'}</h3>${kv('任务 / 操作人',esc(a.jobId||jobs.find(j=>j.action===a.action&&j.payload?.note===a.note)?.id||'原记录未绑定任务')+' / '+esc(a.actor))}${kv('阶段 / 时间',esc(a.stage||targetForAction(a.action)||'')+' / '+esc(a.time))}<p>${esc(a.note)}</p></div>`).join('');
 return card('各阶段独立结果',table(['阶段','部署 / 升级执行','业务验收','关联任务','失败步骤'],rows)+(notes?`<div class="pad">${notes}</div>`:''));
}
function rehearsalHistory(){
 if(remoteApplication()){
  const rows=(pkg()?.rehearsals||[]).filter(record=>record.purpose!=='restore-drill').map(record=>{const technical=technicalEvidence(pkg(),'rehearsal',record.technical);return [esc(record.id),esc(targetName(record.source)),esc(record.originReleaseTag),technicalBadge(technical.status),`<span class="mono">${esc(record.originFingerprint)}</span><small>固定包 ${esc(record.packageSha256)}</small>`,esc(record.technical?.jobId||'尚无三项技术检查记录')];});
  return card('正式基线隔离验证记录',rows.length?table(['演练编号','起点来源','起点版本','技术检查','绑定身份','检查任务'],rows):'<div class="pad sub">尚无隔离验证记录；正式流量不会切入隔离环境。</div>');
 }
 const rows=(pkg()?.rehearsals||[]).map(r=>[esc(r.id),esc(targetName(r.source)),esc(r.originReleaseTag),`${badge(statusText(r.status),r.status==='passed'?'green':'orange')}<small>升级执行：${esc(r.deployment?statusText(r.deployment.status):'无独立记录')}</small><small>业务验收：${esc(r.acceptance?(r.acceptance.status==='passed'?'通过':'失败'):'无独立记录')}</small>`,`<span class="mono">${esc(r.originFingerprint)}</span><small>固定包 ${esc(r.packageSha256)}</small>`,`${esc(r.acceptance?.note||r.note||'尚未填写验收结果')}<small>操作人 ${esc(r.acceptance?.actor||r.actor||'—')} · 执行任务 ${esc(r.deployment?.jobId||r.jobId||'—')} · 验收任务 ${esc(r.acceptance?.jobId||'—')}</small>`]);
 return card('独立演练记录与已通过证据',rows.length?table(['演练编号','起点来源','起点版本','结果','绑定身份','验收备注'],rows):'<div class="pad sub">尚无演练记录。每次演练的起点、原包与验收结果独立保存。</div>');
}
function restoreDrillPanel(){
 const p=pkg();if(!remoteApplication()||!state.application.capabilities.independentRestoreDrill||!p)return '';
 const prod=state.environments.prod,active=activeRehearsal();
 const current=p.stage==='completed'&&prod?.releaseTag===p.releaseTag&&prod.maintenance===false&&p.outcomes?.prod?.acceptance?.status==='passed';
 const enabled=current&&!state.environments.rehearsal;
 const rows=(p.rehearsals||[]).filter(r=>r.purpose==='restore-drill').map(r=>{const v=r.restoreVerification,d=v?.data;return [esc(r.id),esc(r.originReleaseTag),esc(v?.status==='passed'?'恢复验证通过':v?.status==='failed'?'恢复验证失败':'副本已恢复，等待验证'),d?esc(`${d.tableCount} 张表校验通过；${d.encoding} ${d.snapshotBytes} 字节`):'尚无完整数据校验记录',esc(v?.login?.authenticated?'真实登录通过':v?.error||'等待登录验证')];});
 const start=action('执行独立备份恢复演练','prepare-rehearsal',enabled).replace('data-action="prepare-rehearsal"','data-action="prepare-rehearsal" data-purpose="restore-drill"');
 return card('独立备份恢复演练',`<div class="pad"><p>使用正式当前已完成发布的版本，采集完整压缩备份并在隔离环境恢复，不重新编译或升级三服。采集期间暂停正式业务写入，采集完成后恢复正式服务。</p><p>核对数据库全部表、展厅资源、程序版本和真实登录；结果单独记录，不改变原发布验收。</p>${!current?notice('请选择正式当前已完成且已开放业务的发布包。'):state.environments.rehearsal?notice('隔离环境已占用，请先使用上方“清除独立验证环境（保留证据）”。'):''}${start} ${action('重新核对本次恢复结果','verify-restore-drill',active?.purpose==='restore-drill'&&['restore-ready','restore-passed'].includes(active.status)&&!!state.environments.rehearsal)}</div>`+(rows.length?table(['演练任务','正式起点版本','恢复验证','数据库证据','真实登录'],rows):'<div class="pad sub">尚无独立备份恢复演练记录。</div>'));
}
function interruptionPanel(){
 if(!remoteApplication()||!capability('interruptionReconciliation'))return '';
 const pending=state.jobs.filter(j=>['failed','interrupted'].includes(j.status)&&!j.resolution&&!j.reconciledBy&&!['inspect-interruption','reconcile-interruption','check-prerequisites','scan-artifacts','clean-artifacts'].includes(j.action));
 const executing=state.jobs.some(j=>j.status==='running');
 const rows=pending.map(j=>{const evidence=j.interruptionInspection;return `<section class="reviewbox" data-interruption="${esc(j.id)}"><h3>${esc(j.id)} · ${esc(j.action)}</h3>${kv('固定版本',esc(j.releaseTag||'构建尚未分配版本'))}${kv('原步骤',esc(j.currentStep||'尚未开始'))}${evidence?notice(esc(evidence.detail))+kv('核对时间',esc(evidence.observedAt)):notice('中断后先核对原任务；不会因刷新页面自动重新发布。')}<button class="btn" data-action="inspect-interruption" ${executing?'disabled':''}>核对原任务执行状态</button><div class="field"><label>处理依据</label><textarea class="input" data-interruption-note data-draft-key="interruption:${esc(j.id)}">${esc(appSession.getItem('interruption:'+j.id)||'')}</textarea></div><button class="btn" data-action="reconcile-interruption" ${executing||!['close-build','close-pre-effect','verify-deployment','verify-opening','verify-checks','verify-backend-restoration'].includes(evidence?.disposition)?'disabled':''}>${evidence?.disposition==='verify-opening'?'核对并完成原验收开放':['verify-deployment','verify-checks'].includes(evidence?.disposition)?'继续部署后的技术检查':'核对并关闭本次失败尝试'}</button></section>`;}).join('');
 return card('中断核对',rows?`<div class="pad">${rows}</div>`:'<div class="pad sub">没有待核对的中断任务。</div>');
}
function backupRetryPanel(){
 if(!remoteApplication()||!capability('independentBackupRetry'))return '';
 const original=state.backupRetries?.[selected];
 if(!original)return '';
 return card('备用服独立补发',`<div class="pad">${notice('固定使用正式当前已验收的原包，仅重新发布备用服；正式服不重新部署、不重新验收。')}${kv('原备用任务',esc(original))}${action('仅补发备用服','promote-backup',true).replace('data-action="promote-backup"',`data-action="promote-backup" data-retry-of="${esc(original)}"`)}</div>`);
}
const nasBuildRoot=j=>{if(!remoteApplication()||!capability('nasPackageRetry'))return null;const root=j.originalBuildJobId?state.jobs.find(x=>x.id===j.originalBuildJobId):j;return root&&unresolved(root)&&root.action==='build-release'&&root.currentStep==='publish-original-package-to-nas'&&!root.effectsStarted&&root.releaseTag===j.releaseTag?root:null;};
function taskResolution(){
 const pending=state.jobs.filter(j=>unresolved(j)&&!historicalBusinessFailure(j)),executing=state.jobs.some(j=>j.status==='running');
 return card('失败与中断任务技术处理',pending.length?`<div class="pad">${notice('先核对失败步骤与真实影响，再按原任务的处理范围执行。未知或部分迁移不能直接续接或放弃；技术处理结果以实际检查证据为准。')}${pending.map(j=>{const key='releaseCenterResolution:'+j.id,tail=testTailRoot(j),preparationTail=preparationTailRoot(j),nasBuild=nasBuildRoot(j);return `<section class="reviewbox" data-resolution="${esc(j.id)}"><h3>${esc(j.id)} · ${esc(j.action)} ${badge(statusText(j.status),'red')}</h3>${kv('原固定包',esc(j.releaseTag||'构建未封包'))}${kv('失败步骤',esc(pretty(j.currentStep||'请查原任务日志')))}${nasBuild?notice('校验原提交对应的完整封包后重新上传 NAS；保留版本号、包摘要及失败记录，不重新编译或部署三服。'):''}${preparationTail?notice(preparationPhase(preparationTail)==='capture-complete'?'继续原任务 '+esc(preparationTail.id)+' 已完成快照的传输与恢复；核对原包和正式起点，复用摘要一致的数据块，不再次停正式服采集。成功后仅登记隔离基线，候选升级仍需单独执行。':'核对原准备任务 '+esc(preparationTail.id)+' 的实际恢复进度：资源尚未创建则继续原副本首次恢复；已创建则仅核对完整恢复证据并继续启动尾段，禁止重复导入。全程不重新采集正式服。成功后仅登记隔离基线，候选升级仍需单独执行。'):''}${tail?notice('仅继续原测试任务 '+esc(tail.id)+' 的同包部署收尾；不重跑 SQL、不重新备份，发布成功以三项技术检查为准。开放阶段失败须先核对实际启动结果；只有原候选健康且身份一致才可继续，其他情况停止处理。'):''}<p class="dangertext">${esc(j.error||'进程中断，真实效果需核对')}</p><div class="field"><label>技术处理决定</label><select class="input" data-resolution-decision="${esc(j.id)}">${!remoteApplication()||tail||preparationTail||nasBuild?`<option value="retry" ${appSession.getItem('releaseCenterDecision:'+j.id)!=='abandon'?'selected':''}>${nasBuild?'校验原包并重新上传 NAS':preparationTail?(preparationPhase(preparationTail)==='capture-complete'?'继续已捕获副本的传输与恢复':'核对恢复进度并继续原副本'):tail?'继续同包测试部署收尾':'核对后允许返回原阶段续接'}</option>`:''}<option value="abandon" ${appSession.getItem('releaseCenterDecision:'+j.id)==='abandon'?'selected':''}>${remoteApplication()&&j.action==='prepare-rehearsal'&&!j.effectsStarted&&!j.remoteStatusRequired?'核对前置失败并结束本次任务，保留失败记录':(['prepare-rehearsal','upgrade-rehearsal'].includes(j.action)||preparationTail)?'核对源服与远端停止证据，清除本次隔离环境并保留失败记录':restoredDeployment(j)||tail?'已恢复原起点，核对后放弃原任务':'核对后放弃原任务'}</option></select></div><div class="field"><label>原因、核对与处置依据（至少5字）</label><textarea class="input" rows="3" data-draft-key="${esc(key)}" data-resolution-note="${esc(j.id)}">${esc(appSession.getItem(key)||'')}</textarea></div><button class="primary" data-action="resolve-task" data-job-id="${esc(j.id)}" ${executing||(remoteApplication()&&j.effectsStarted&&j.action!=='restore-metadata'&&!restoredDeployment(j)&&!tail&&!preparationTail&&!(j.action==='prepare-rehearsal'&&j.remoteProgress?.status!=='running'))?'disabled':''}>执行技术核对并记录决定</button></section>`;}).join('')}</div>`:'<div class="pad sub">当前没有未处理的失败或中断任务。</div>');
}
function accept(label,id,enabled){if(id==='verify-test')return notice('仅复核本次测试部署的版本、迁移和登录，保留原始记录，不授予晋级资格。')+action('复核原包的三项技术检查',id,enabled);if(remoteApplication()&&!['accept-prod','accept-backup'].includes(id))return notice('部署后自动执行三项技术检查。')+action('重新执行三项技术检查',id,enabled);const draftKey='releaseCenterNote:'+JSON.stringify([selected,pkg()?.stage||'',page,page===4?pkg()?.activeRehearsal:'']);const draft=appSession.getItem(draftKey)||'';const failed=state.jobs.some(j=>unresolved(j)&&j.releaseTag===selected);return `<div class="field"><label for="accept-note">业务验收结果</label><textarea id="accept-note" data-draft-key="${esc(draftKey)}" class="input" rows="3" placeholder="填写已实际检查的功能与数据结果（至少5字）">${esc(draft)}</textarea></div>${remoteApplication()?action('重新执行三项技术检查',id==='accept-prod'?'verify-prod':'verify-backup',enabled):''}${action(label,id,enabled)} <button class="danger" data-action="reject-acceptance" ${!enabled||busy||failed?'disabled':''}>记录验收失败并停止</button>`;}
function recoveryPanel(){
 if(capability('releaseRecovery')!==true||!pkg())return '';
 const p=pkg(),executing=state.jobs.some(j=>j.status==='running');
 const jobs=state.jobs.filter(j=>j.releaseTag===selected&&['publish-test','promote-prod','promote-backup'].includes(j.action)&&j.effectsStarted&&(!j.resolution||(j.resolution.decision==='reconciled'&&j.resolution.disposition==='verify-deployment'))&&j.status!=='running'&&(state.environments[j.target]?.maintenance!==false||state.environments[j.target]?.maintenanceUnknown||state.environments[j.target]?.recoveryPending)&&p.outcomes?.[j.target]?.deployment?.jobId===j.id&&p.outcomes?.[j.target]?.acceptance?.status!=='passed');
 return card('迁移失败与验收失败恢复',jobs.length?`<div class="pad">${notice('仅恢复尚未开放业务的发布。核对原任务及恢复点，恢复升级前程序、数据库和数据卷；失败 SQL 不直接重跑。恢复后仍需验收旧版本，再开放业务。')}${jobs.map(j=>{
  if(j.workflowPolicy?.recoveryMode==='external')return `<section class="reviewbox"><h3>${esc(targetName(j.target))} · ${esc(j.id)}</h3>${notice('本次正式发布使用独立备份与恢复，Spug没有生成全量恢复点。失败时保留维护状态和原始证据，按独立机制恢复；此处不提供虚假的检查点恢复按钮。')}<button data-action="inspect-release-recovery" data-job-id="${esc(j.id)}" ${executing?'disabled':''}>核对迁移执行状态</button></section>`;
  const recovery=p.outcomes?.[j.target]?.recovery,key='recovery-note:'+j.id;
  const statuses={applied:'已完成',pending:'未执行','failed-or-unknown':'失败或结果未知，可能部分生效'};
  const rows=(j.migrationExecution?.migrations||[]).map(row=>[esc(row.migrationId),esc(statuses[row.status]||row.status)]);
  return `<section class="reviewbox" data-recovery="${esc(j.id)}" data-recovery-status="${esc(recovery?.status||'pending')}"><h3>${esc(targetName(j.target))} · ${esc(j.id)}</h3>${kv('拟恢复版本',esc(j.originState?.releaseTag||'未记录'))}${kv('恢复状态',esc({'pending-acceptance':'已恢复，等待验收','accepted':'恢复已验收并开放'}[recovery?.status]||'尚未恢复'))}${rows.length?table(['迁移编号','实际执行状态'],rows):''}<button data-action="inspect-release-recovery" ${executing?'disabled':''}>核对迁移执行状态</button><div class="field"><label>恢复原因或恢复后的验收结果（至少5字）</label><textarea class="input" data-recovery-note data-draft-key="${esc(key)}">${esc(appSession.getItem(key)||'')}</textarea></div><button class="danger" data-action="recover-release" ${executing||recovery?.status==='pending-acceptance'?'disabled':''}>恢复本次升级前版本及数据</button> <button class="primary" data-action="accept-recovery" ${executing||recovery?.status!=='pending-acceptance'?'disabled':''}>恢复验收通过并开放旧版本</button>${envlink(j.target)}</section>`;
 }).join('')}</div>`:completedRecoveries(p)+'<div class="pad sub">当前包没有等待恢复的部署。已开放业务的版本不允许直接恢复升级前数据。</div>');
}
function auditBaseline(){
 if(capability('auditBaseline')===false||remoteApplication()&&capability('auditBaseline')!==true)return '';
 const p=pkg();return card(remoteApplication()?'现有基线核对登记':'现有演示基线核对登记',`<div class="pad">${notice('选择带结构合同的新候选包，用其累计迁移定义审核已运行的已知包。只核对登记，不修改程序、数据库或迁移历史。')}${['test','prod','backup'].map(target=>{const key=`releaseCenterAudit:${selected}:${target}`,current=appSession.getItem(key+':version')||'';return `<section class="reviewbox"><h3>${esc(targetName(target))} · ${esc(targetAddress(target))}</h3>${kv('用于审核的候选包',esc(p?.releaseTag||'请先在页首选择候选包'))}<div class="field"><label>明确选择此环境当前已运行的已知包</label><select class="input" data-audit-target="${target}" data-storage-key="${esc(key+':version')}"><option value="">请选择真实已运行版本</option>${state.packages.map(item=>`<option value="${esc(item.releaseTag)}" ${current===item.releaseTag?'selected':''}>${esc(item.releaseTag)} · ${esc(item.gitCommit.slice(0,12))}</option>`).join('')}</select></div><div class="field"><label>核对登记原因与现状说明（至少5字）</label><textarea class="input" rows="2" data-audit-note="${target}" data-draft-key="${esc(key+':note')}">${esc(appSession.getItem(key+':note')||'')}</textarea></div><button class="primary" data-action="audit-baseline" data-target="${target}" ${!p||!current||busy?'disabled':''}>只核对并登记${targetName(target)}现有基线</button></section>`;}).join('')}</div>`);
}
function remoteStorage(){
 return card('发布包存储位置',`<div class="pad">${kv('构建包存储路径',esc(state.application.packageStoragePath||'尚未提供实际包存储路径'))}${state.application.nasPath?kv('NAS 位置',esc(state.application.nasPath)):''}</div>`);
}
function remoteBaselines(){
 const entries=['test','prod','backup'].map(env=>{
  const entry=state.environments[env];
  const registration=entry?.error?badge('登记失败','red'):entry?.baselineStatus==='registered'?badge('已只读核对登记','green'):badge('尚未核对登记','gray');
  return `<section class="reviewbox"><div class="envtop"><h3>${esc(targetName(env))}</h3>${registration}</div>${kv('实际运行入口',esc(targetAddress(env)))}${kv('已读取版本',esc(entry?.releaseTag||'尚未读取'))}${kv('快照时间',esc(entry?.observedAt||'尚未读取'))}${kv('维护状态',esc(maintenanceText(env)))}${kv('后端健康',esc(entry?.backendHealth===undefined?'尚未读取':pretty(entry.backendHealth)))}${kv('GxP 实际运行模式',esc(entry?.gxpAudit?.mode||'未确认'))}${kv('GxP 已保存模式',esc(entry?.gxpAudit?.configuredMode||'未确认'))}${entry?.gxpAudit?.pendingRestart?notice('GxP 配置与运行模式不同，待重启生效。'):''}${entry?.gxpAudit?.observationFailed?notice('GxP 状态读取失败：'+(entry.gxpAudit.message||entry.gxpAudit.category)):''}${kv('前端 HTTP 状态',esc(entry?.frontendHttpStatus??'尚未读取'))}${kv('已应用迁移数',esc(Array.isArray(entry?.ledgerRecords)?new Set(entry.ledgerRecords.filter(row=>['APPLIED','SKIPPED_ALREADY_APPLIED'].includes(row.status)).map(row=>row.migrationId)).size:entry?.migrationCount??'尚未读取'))}${entry?.imageIds?kv('后端镜像',`<span class="mono">${esc(entry.imageIds.backend||'尚未读取')}</span>`)+kv('前端镜像',`<span class="mono">${esc(entry.imageIds.frontend||'尚未读取')}</span>`):''}${entry?.schemaSha256?kv('结构 SHA256',`<span class="mono">${esc(entry.schemaSha256)}</span>`):''}${entry?.fingerprint?kv('基线指纹',`<span class="mono">${esc(entry.fingerprint)}</span>`):''}${entry?.error?`<div class="errorbox">${esc(pretty(entry.error))}</div>`:''}${envlink(env)}</section>`;
 }).join('');
 return notice('以下为远程三服最后一次只读核对的登记快照；未读取或失败的项目保持原始状态。此入口不初始化数据库、不修改程序。')+`<div class="grid two"><div>${card('远程三服只读登记快照',`<div class="pad">${entries}</div>`)}</div><div>${card('三服基线核对登记',`<div class="pad"><p>读取真实三服版本、镜像、健康与结构信息，核对后登记各自基线。</p>${action('核对并登记三服基线','register-targets')}${capability('restoreMetadata')===true?`<div class="field"><p>首次接入时，可按已核实的原包 manifest 恢复遗漏的版本文件。</p>${action('补齐当前包版本信息','restore-metadata',!Object.keys(state.environments).length&&!state.packages.length)}<small>仅补历史运行容器的静态文件，原镜像重建后仍会缺失；新构建必须单独通过镜像内文件校验。</small></div>`:''}<div class="sidenote">无需先选择候选包。构建、部署与验收结果仍需分别执行，不会因登记自动通过。</div></div>`)}${remoteStorage()}</div></div>`;
}
function capabilityStatus(){
 if(!remoteApplication())return '';
 const labels={registerTargets:'三服基线核对登记',buildRelease:'完整程序包构建',prepareRehearsal:'隔离演练环境准备'};
 const rows=Object.entries(labels).map(([key,label])=>[label,capability(key)===true?badge('入口已接入，执行时核对前置条件'):capability(key)===false?badge('当前不可执行','orange'):badge('尚未提供准备状态','gray'),esc(state.application.capabilityReasons?.[key]||'')]);
 return card('实际接入与准备状态',table(['能力','入口状态','实际原因'],rows));
}
const precheckOperation=()=>({1:'build-release',3:'publish-test',5:'promote-prod',6:'promote-backup'}[page]);
function precheckResult(job){
 const report=job?.result;
 if(!report)return job?notice(esc(job.error||'检查任务已创建，等待结果。')):'';
 const labels={running:'检查中',passed:'通过',failed:'未通过',interrupted:'检查中断，需重新检查',blocked:'未检查'};
 const scope={'build-release':'构建前','publish-test':'测试服发布前','promote-prod':'正式服发布前','promote-backup':'备用服发布前'}[report.operation];
 return `<div data-precheck-result="${esc(job.id)}">${kv('检查任务',esc(job.id))}${kv('检查范围',esc(scope||report.operation))}${kv(report.commit?'源码提交':'发布版本',esc(report.commit||report.releaseTag))}${kv('检查结果',esc(labels[report.status]||report.status))}${kv('检查时间',esc(report.finishedAt||report.startedAt))}${report.packageSha256?kv('包摘要',`<span class="mono">${esc(report.packageSha256)}</span>`):''}${table(['检查项','结果','说明'],(report.checks||[]).map(row=>[esc(row.label),badge(labels[row.status]||({passed:'通过',failed:'失败'}[row.status])||row.status,row.status==='passed'?'green':row.status==='running'?'gray':'red'),esc(row.detail)]))}${notice(esc(report.limits||'检查中断，结果不完整。'))}<p class="sub">结果仅对应本次所选提交或发布包及检查时刻；不会自动构建、发布或通过验收。再次操作前可以重新检查。</p></div>`;
}
function precheckPanel(){
 const operation=precheckOperation();
 if(!remoteApplication()||!capability('releasePrecheck')||!operation)return '';
 const build=operation==='build-release',retry=operation==='promote-backup'?state.backupRetries?.[selected]:undefined;
 const job=state.jobs.find(j=>j.action==='check-prerequisites'&&j.payload?.operation===operation&&(build?j.payload.commit===chosenCommit:j.releaseTag===selected&&j.payload.retryOf===retry));
 const label=build?'检查构建前条件':'检查发布前条件';
 const disabled=state.jobs.some(j=>j.status==='running')||(build?!chosenCommit:!pkg());
 return card('发布前检查',`<div class="pad"><p>${build?'按下面选择的固定源码提交，检查构建工具、本地与 NAS 存储及三服环境。':'检查当前所选包、目标环境、空间和发布流程前置条件。'}</p><button class="primary" data-action="check-prerequisites" ${disabled?'disabled':''}>${label}</button>${precheckResult(job)}</div>`);
}
const artifactScan=()=>state.jobs.find(j=>j.action==='scan-artifacts');
const artifactSelection=job=>JSON.parse(appSession.getItem('artifact-selection:'+job.id)||'[]');
function artifactGroups(report){
 const groups=new Map();
 for(const row of report?.items||[]){const key=row.location+':'+row.releaseTag;if(!groups.has(key))groups.set(key,{key,location:row.location,releaseTag:row.releaseTag,items:[]});groups.get(key).items.push(row);}
 return [...groups.values()];
}
function artifactPanel(){
 if(!remoteApplication()||!capability('artifactRetention'))return notice('当前应用尚未接入发布产物清理。');
 const job=artifactScan(),report=job?.result,cleanup=state.jobs.find(j=>j.action==='clean-artifacts'),occupied=state.jobs.some(j=>j.status==='running');
 const consumed=job&&state.jobs.some(j=>j.action==='clean-artifacts'&&j.payload.scanJobId===job.id);
 const ready=job?.status==='succeeded'&&report?.complete&&!consumed&&!occupied&&Number(appSession.getItem('artifact-keep')||'3')===report.keepLatest;
 const chosen=job?artifactSelection(job):[],locations={local:'本机',nas:'NAS',test:'测试服',prod:'正式服',backup:'备用服'};
 const size=bytes=>(bytes/1024/1024/1024).toFixed(2)+' GiB';
 const keep=appSession.getItem('artifact-keep')||'3';
 let html=card('保留规则与扫描',`<div class="pad"><p>保留最近版本，并额外保护三服当前版本、正式上一稳定版本、验证环境和未结束任务需要的产物。容器引用的镜像不会删除。</p><label>最近版本保留数量 <select id="artifact-keep" class="input">${[2,3,5,10,20].map(n=>`<option value="${n}" ${String(n)===keep?'selected':''}>${n} 个</option>`).join('')}</select></label><button class="primary" data-action="scan-artifacts" ${occupied?'disabled':''}>扫描发布产物</button><p class="sub">仅清理登记包、镜像标签和过期恢复归档。保留清单、发布记录和恢复记录；不删除容器、数据库、数据卷、失败现场或未知文件。扫描不执行删除。</p></div>`);
 if(job)html+=card('本次扫描',`<div class="pad">${kv('任务',esc(job.id))}${kv('状态',esc(statusText(job.status)))}${kv('保留最近版本',esc(job.payload.keepLatest)+' 个')}${kv('扫描时间',esc(report?.scannedAt||job.createdAt))}${job.error?notice(esc(job.error)):''}${(report?.errors||[]).map(r=>notice(esc(r.location+'：'+r.error))).join('')}${consumed?notice('这次扫描已用于清理。请重新扫描实际剩余产物。'):''}</div>`);
 if(report)html+=card('产物占用与可清理项',table(['选择','位置 / 版本','登记文件大小','产物数量','必须保留的原因'],artifactGroups(report).map(g=>{
  const available=g.items.filter(r=>!r.reasons.length),ids=available.map(r=>r.id),checked=ids.length&&ids.every(id=>chosen.includes(id));
  const reasons=[...new Set(g.items.flatMap(r=>r.reasons))];
  const key=storageKey('artifact-details:'+job.id+':'+g.key);
  const details=`<details data-plan-key="${esc(key)}" ${sessionStorage.getItem(key)==='open'?'open':''}><summary>查看产物明细</summary>${g.items.map(r=>`<p><span class="mono">${esc(r.reference||r.root+'/'+r.file.relative)}</span><small>${esc(r.reasons.length?'保留：'+r.reasons.join('；'):'可清理')} · ${r.kind==='image'?'镜像共享层，释放量以 Docker 为准':r.kind==='directory'?'目录内容未统计':size(r.bytes)}</small></p>`).join('')}</details>`;
  return [`<input type="checkbox" aria-label="选择 ${esc(g.key)}" data-artifact-group="${esc(g.key)}" ${checked?'checked':''} ${ready&&ids.length?'':'disabled'}>`,esc(locations[g.location])+'<small>'+esc(g.releaseTag)+'</small>',size(g.items.reduce((n,r)=>n+(r.bytes||0),0))+(g.items.some(r=>r.kind==='directory')?' + 未统计目录':''),`${available.length} 可清理 / ${g.items.length-available.length} 保护`,esc(reasons.join('；')||'不在保留范围，可选择清理')+details];
 })))+notice('大小仅统计登记文件，不包含 Docker 共享镜像层。移除镜像标签不保证释放同等磁盘空间。勾选一组只选择其中的可清理项。');
 html+=card('确认清理',`<div class="pad"><p>已选 ${chosen.length} 项。删除不可撤销，涉及的发布包将标记为产物已退役，不能重新发布。</p><label for="artifact-confirm">输入“确认清理”</label><textarea id="artifact-confirm" placeholder="确认清理"></textarea><button class="primary" data-action="clean-artifacts" ${ready&&chosen.length?'':'disabled'}>清理选中产物</button></div>`);
 if(cleanup)html+=card('最近清理结果',`<div class="pad">${kv('任务',esc(cleanup.id))}${kv('状态',esc(statusText(cleanup.status)))}${kv('已完成项',String(cleanup.result?.removed?.length||0))}${cleanup.error?notice(esc(cleanup.error)):''}${cleanup.status!=='succeeded'?notice('失败或中断不代表全部未删除。已完成明细保留，请重新扫描后处理剩余产物。'):''}</div>`);
 return html;
}
function render(){
 const pageNames=names.map((name,index)=>index===4&&directWorkflow()?'演练管理（可选）':name);
 const current=applications.find(x=>x.id===applicationId);
 document.getElementById('application').innerHTML='<option value="">请选择应用</option>'+applications.map(x=>`<option value="${esc(x.id)}" ${x.id===applicationId?'selected':''}>${esc(x.name)}${x.status==='pending'?' · 待接入':''}</option>`).join('');
 document.getElementById('application').disabled=!applications.length;
 document.getElementById('application-scope').textContent=remoteApplication()?'IntRuoyi · 远程三服发布':current?.scope||'请明确选择已登记的应用';
 document.getElementById('nav').innerHTML=pageNames.map((n,i)=>i===9&&!capability('artifactRetention')?'':`<a class="nav ${i===page?'active':''}" href="${esc(appUrl(i))}"><i>${icons[i]}</i>${n}</a>`).join('')+(capability('frontendPatch')?'<a class="nav" href="frontend-patch.html"><i>▧</i>前端补丁</a>':'');document.getElementById('nav').innerHTML+=(capability('backendPatch')?'<a class="nav" href="backend-patch.html"><i>▣</i>后端补丁</a>':'')+(capability('smartTest')?'<a class="nav" href="smart-test.html"><i>⇄</i>智能增量发布</a>':'');document.getElementById('crumb').textContent=(current?current.name+' / ':'')+pageNames[page];document.title=(current?current.name+' · ':'')+pageNames[page]+' · 发布中心';
 if(current?.status==='pending'){document.getElementById('app').innerHTML=head(pageNames[page],esc(current.name)+' · 发布接入待完成')+card('应用接入状态',`<div class="pad">${kv('当前应用',esc(current.name))}${kv('源码目录',esc(current.repo))}${kv('接入状态',badge('待接入','orange'))}<div class="notice warn">此应用尚未接入本发布中心，不能读取其三服版本或执行构建、发布。不会使用其他应用的数据代替。</div><ul>${current.blockers.map(x=>`<li>${esc(x)}</li>`).join('')}</ul><p class="sub">切换应用仅改变当前操作对象；正在运行的应用和原发布任务保持原状。</p></div>`);return;}
 if(!state){document.getElementById('app').innerHTML=`<div class="errorbox">${esc(connectionError||error||'读取中…')}</div><a class="button" href="/">返回 Spug 登录</a>`;return;}
 if(capability('blueGreen'))document.getElementById('nav').innerHTML+='<a class="nav" href="blue-green.html"><i>⇆</i>蓝绿演练</a>';
 busy=running();let p=pkg(),stage=p?.stage,html=head(pageNames[page],state.application.name+' · 同一完整程序包贯穿测试、验证与两服发布',link('刷新状态',page));
 html+=`<div class="card pad"><label for="package">当前发布包　</label><select id="package" class="input"><option value="">请选择已构建发布包</option>${state.packages.map(x=>`<option value="${esc(x.releaseTag)}" ${x.releaseTag===selected?'selected':''}>${esc(x.releaseTag)} · ${esc(x.stage)}${x.baseline?' · 初始基线':''}</option>`).join('')}</select></div>`;
 if(error)html+=`<div role="alert" class="errorbox">${esc(error)}</div>`;
 if(connectionError)html+=`<div role="alert" class="errorbox" data-connection-error>${esc(connectionError)}</div>`;
 html+=precheckPanel();
 if(busy)html+=notice('原任务正在执行或存在未处理的中断。页面刷新不会重新提交。')+link('查看原任务与技术处理',7);
 if(page===0){html+=(remoteApplication()&&(state.application.capabilities?.currentVersions===true)?actualVersionCards():'<div class="grid three">'+['test','prod','backup'].map(env=>{const e=state.environments[env],remote=remoteApplication();const registered=remote?e?.baselineStatus==='registered'&&!e?.error:!!e;return `<div class="card pad"><div class="envtop"><span class="envname">${esc(targetName(env))}</span>${e?.error?badge('登记失败','red'):badge(registered?'已登记':remote?'尚未核对登记':'未初始化',registered?'green':'gray')}</div><div class="envhost">${esc(targetAddress(env))}${remote?'':' · 本地独立演示'}</div><div class="version">${esc(e?.releaseTag||'尚无基线')}${e?.frontendPatchTag?'<small>前端补丁 '+esc(e.frontendPatchTag)+'</small>':''}</div><div class="envmeta">${remote?esc(maintenanceText(env)):e?.maintenanceError?'维护状态无法确认 · 需技术核对':e?.maintenance?'维护中 · 写入暂停':'状态以实际发布检查为准'}</div>${remote?`<div class="sub">核对时间：${esc(e?.observedAt||'尚未读取')}</div>`:''}${envlink(env)}</div>`;}).join('')+'</div>')+card('当前候选发布包',detail(),link('查看发布包',2))+stageResults()+logs();}
 if(page===1){html+=flow(0)+`<div class="grid two">${card('选择构建来源',`<div class="pad"><div class="field"><label>源码仓库</label><div class="input">${esc(state.application.repo)}</div></div><div class="field"><label for="commit">固定 Git 提交</label><select id="commit" class="input">${chosenCommit&&!commits.some(c=>c.commit===chosenCommit)?`<option value="${esc(chosenCommit)}" selected disabled>所选提交不在当前列表：${esc(chosenCommit.slice(0,12))}</option>`:''}${commits.map(c=>`<option value="${c.commit}" ${c.commit===chosenCommit?'selected':''}>${esc(c.commit.slice(0,12)+' · '+c.message)}</option>`).join('')}</select><small>在专用干净 worktree 构建完整后端、前端镜像与迁移文件。</small></div>${testPreparationOption()}${action('开始构建','build-release',commits.some(c=>c.commit===chosenCommit))}</div>`)}${card('构建内容',`<div class="pad">${kv('完整程序镜像','后端 + 前端')}${kv('前端版本验收','从镜像读回 release-info.json')}${kv('导出内容','images.tar + migrations + manifest')}${kv('版本规则','北京时间 yyyy-MM-dd-HH-mm-ss')}<div class="reviewbox">只接受已提交 Git 源码。未提交开发修改不进入发布包。</div></div>`)}</div>`+logs();}
 if(page===2){html+=card('本次固定包',detail())+card('发布包目录与身份',p?`<div class="pad">${kv('包位置',esc(p.directory))}${p.nasDirectory?kv('NAS 原包位置',esc(p.nasDirectory)):''}${kv('Manifest SHA256',`<span class="mono">${esc(p.manifestSha256)}</span>`)}${kv('程序包 SHA256',`<span class="mono">${esc(p.packageSha256)}</span>`)}<div class="checks"><span>完整镜像导出</span><span>编号迁移及校验和</span><span>Git 提交独立记录</span></div>${link('发布测试服',3)}</div>`:'<div class="pad">先构建完整程序包。</div>');}
 if(page===3){html+=flow(1)+`<div class="grid two"><div>${card('固定测试发布包',detail())}${logs()}</div><div>${card(remoteApplication()?'测试部署与技术检查':'测试部署与功能验收',`<div class="pad">${testDeploymentAction(stage,p)}${remoteApplication()?`<div class="sidenote">${directWorkflow()?'固定原包直接部署测试服，三项技术检查通过后进入正式服发布。':'固定原包直接部署到测试服，三项技术检查通过后进入正式基线隔离验证。'}</div>`:''}${envlink('test')}<div class="sidenote">部署读取原包、校验迁移历史，检查镜像、后端 UP、前端200与版本。</div>${accept(remoteApplication()?'当前测试版本验收通过':'功能测试通过',testAcceptance(),remoteApplication()?['test-deployed','tested'].includes(stage):stage==='test-deployed')}${directWorkflow()?link('进入正式服发布',5):link('进入隔离升级验证',4)}</div>`)}</div></div>`;}
 if(page===4){const active=activeRehearsal(),source=rehearsalSource(),canPrepare=!!p&&!p.baseline&&!state.environments.rehearsal&&(remoteApplication()?['tested','rehearsal-passed'].includes(stage):((source==='prod'&&['function-passed','tested'].includes(stage))||(source==='backup'&&stage==='prod-accepted')));html+=(directWorkflow()?'':flow(2))+notice(directWorkflow()?'本页为可选演练管理，不是三服发布前置。现有演练及历史保留；主流程从测试服直接进入正式服。':remoteApplication()?'测试服三项技术检查通过后，从正式服当前真实基线建立隔离副本；同包升级并通过三项技术检查后才允许正式发布。隔离验证不切换正式流量。':'从明确选择的演示正式或备用起点建立独立副本。每次演练绑定起点与原包；既有正式验收结果独立保留。')+`<div class="grid two"><div>${card('验证起点与目标',`<div class="pad">${remoteApplication()?kv('本次演练起点',esc(targetName('prod'))):`<div class="field"><label for="rehearsal-source">本次演练起点</label><select id="rehearsal-source" class="input"><option value="">请明确选择起点</option><option value="prod" ${source==='prod'?'selected':''}>${esc(targetName('prod'))}</option><option value="backup" ${source==='backup'?'selected':''}>${esc(targetName('backup'))}</option></select></div>`}${kv('所选起点当前版本',esc(source?state.environments[source]?.releaseTag||'尚未登记':'未选择'))}${kv('候选原包',esc(p?.releaseTag||'未选择'))}${kv('当前演练编号',esc(active?.id||'尚未准备'))}${kv('当前演练来源',esc(active?targetName(active.source):'—'))}${kv('当前演练状态',active?(remoteApplication()&&active.status==='passed'?technicalBadge(technicalEvidence(p,'rehearsal',active.technical).status):badge(statusText(active.status),'orange')):'尚未准备')}${kv('绑定起点指纹',`<span class="mono">${esc(active?.originFingerprint||'准备后记录')}</span>`)}${envlink('rehearsal')}</div>`)}${rehearsalHistory()}</div><div>${card('升级验证操作',`<div class="pad"><div class="field"><label>① 建立所选起点的隔离副本</label>${action(remoteApplication()?'准备正式基线验证环境':'准备所选起点验证环境','prepare-rehearsal',canPrepare)} ${action('清除独立验证环境（保留证据）','reset-rehearsal',!!p&&!!state.environments.rehearsal)}<small>重新准备前先清除独立验证环境，历史证据保留。正式起点发生变化时必须重新演练并验收。</small></div><div class="field"><label>② 使用原候选包执行升级</label>${action('执行升级验证','upgrade-rehearsal',active?.status==='ready'&&(!remoteApplication()||active.source==='prod'))}</div>${accept('正式起点升级演练验收通过',rehearsalAcceptance(),(remoteApplication()?['upgraded','passed'].includes(active?.status)&&active.source==='prod':active?.status==='upgraded'))}<div class="reviewbox">${remoteApplication()?'技术检查绑定当前演练、正式基线与固定包；各环境独立记录，不替代其它环境检查。':'验收绑定当前演练编号、正式起点与包身份。测试验收、演练验收及正式验收分别记录。'}</div></div>`)}</div></div>`+stageResults()+logs();}
 if(page===4)html+=restoreDrillPanel();
 if(page===5)html+=productionRecoveryPanel();
 if(page===5||page===6){const prod=page===5,env=prod?'prod':'backup';html+=flow(prod?3:4)+notice(directWorkflow()?(prod?'正式服使用测试服三项技术检查通过的同一原包；核对当前起点及迁移计划，升级后保持维护，验收通过再开放。'+(state.application.releaseWorkflow.productionRecovery==='external'?'正式服晋级前必须通过同一版本的正式保护点与隔离恢复演练；':'发布前捕获本目标恢复点。'):'备用服直接使用正式已验收开放的同一原包，核对已验证起点及升级后结构，执行自身迁移和三项技术检查。'):remoteApplication()?(prod?'正式服发布必须使用当前包绑定的正式保护点、NAS 读回、隔离恢复和业务检查证明；原地升级通过技术检查后保持维护，人工业务验收通过才开放入口。':'备用服直接发布正式已通过业务验收的同一原包，核对起点与正式演练基线兼容并执行自身数据检查；升级后自动执行三项技术检查。'):'在演示目标原地升级，先暂停写入并生成数据库恢复点；部署后等待人工验收开放。')+`<div class="grid two"><div>${card('本次固定发布包',detail())}${logs()}</div><div>${card(remoteApplication()?esc(targetName(env))+'发布与技术检查':prod?'正式演示发布与验收':'备用演示发布与验收',`<div class="pad">${kv('目标',esc(targetAddress(env))+(remoteApplication()?'':' · 独立演示'))}${action(prod?'开始发布正式服':'开始发布备用服',prod?'promote-prod':'promote-backup',(prod&&directWorkflow()?['tested','rehearsal-passed'].includes(stage):stage===(prod?(remoteApplication()&&!directWorkflow()?'rehearsal-passed':'tested'):'prod-accepted')))}${envlink(env)}<div class="sidenote">${remoteApplication()?'技术检查通过后保持维护；请检查实际业务，明确验收后再开放。':'运行检查通过后依然保持维护状态，人工确认业务后开放写入。'}</div>${accept(prod?'正式验收通过并开放业务':'备用验收通过并完成发布',prod?'accept-prod':'accept-backup',(remoteApplication()?(prod?['prod-deployed','prod-accepted']:['backup-deployed','completed']).includes(stage):stage===(prod?'prod-deployed':'backup-deployed')))}</div>`)}</div></div>`;}
 if(page===7){html+=taskResolution()+card('所有持久任务',table(['任务 / 操作','固定版本','原执行状态 / 技术处理','失败或当前步骤','操作人 / 创建时间'],state.jobs.map(j=>[esc(j.id)+'<small>'+esc(j.action)+'</small>',esc(j.releaseTag||'尚未封包'),badge(statusText(j.status),j.status==='failed'?'red':j.status==='succeeded'?'green':'orange')+(j.resolution?'<small>已记录技术处理：'+esc(j.resolution.decision)+'</small>':''),esc(j.currentStep||'—'),esc(j.actor)+'<small>'+esc(j.createdAt)+'</small>'])))+stageResults()+logs(true);}
 if(page===8&&!remoteApplication()){html+=notice('只初始化本应用的空白演示资源。已存在未知容器或数据库结构时立即停止，不登记默认成功。')+`<div class="grid two"><div>${card('已登记环境',table(['目标','当前版本','运行入口'],Object.entries(state.environments).map(([env,e])=>[esc(env),esc(e.releaseTag),envlink(env)])))}${card('隔离与迁移规则',`<div class="pad">${kv('数据库镜像','mysql:8.0.39')}${kv('迁移表','release_migration_history')}${kv('历史迁移','仅跳过 succeeded 且校验和匹配项')}<div class="reviewbox">未知迁移、失败迁移和校验和变化立即失败；原任务不会盲目重试。</div></div>`)}</div><div>${card('首次初始化演示基线',`<div class="pad"><p>选择第一版基线程序包，在独立测试、演示正式和演示备用环境建立真实数据库与程序。</p>${detail()}${action('初始化三服演示基线','initialize-baseline',!!p&&Object.keys(state.environments).length===0)}<div class="sidenote">此操作仅用于首次建立真实起点，不自动通过后续业务验收。</div>${action('清除已登记隔离验证环境（保留证据）','reset-rehearsal',!!p&&!!state.environments.rehearsal)}</div>`)}</div></div>`;}
 if(page===8&&remoteApplication())html+=remoteBaselines()+logs(true);
 if(page===9)html+=artifactPanel();
 if(remoteApplication()&&[0,1,4,8].includes(page))html+=capabilityStatus();
 if(remoteApplication()&&[1,2].includes(page))html+=remoteStorage();
 if([2,3,5,6].includes(page))html+=stageResults();
 if(remoteApplication()&&[3,5,6,7].includes(page))html+=recoveryPanel();
 if(remoteApplication()&&[0,3,4,5,6,7].includes(page))html+=interruptionPanel();
 if(page===6)html+=backupRetryPanel();
 if(page===8)html+=auditBaseline();
 if([0,8].includes(page))html+=databasePanel();
 html+='<div class="bottomnote"><span>通用发布执行器 · 持久化任务与原包身份</span><span>所有状态来自真实执行记录</span></div>';document.getElementById('app').innerHTML=html;
}
document.addEventListener('toggle',event=>{
 const control=event.target;
 if(control.tagName==='DETAILS'&&control.isConnected&&control.dataset.planKey)sessionStorage.setItem(control.dataset.planKey,control.open?'open':'closed');
},true);
document.addEventListener('change',event=>{
 const control=event.target;
 if(control.id==='artifact-keep'){appSession.setItem('artifact-keep',control.value);render();return;}
 if(control.dataset.artifactGroup){const job=artifactScan(),group=artifactGroups(job?.result).find(g=>g.key===control.dataset.artifactGroup);if(!job||!group)return;const ids=group.items.filter(r=>!r.reasons.length).map(r=>r.id),selectedIds=new Set(artifactSelection(job));for(const id of ids){if(control.checked)selectedIds.add(id);else selectedIds.delete(id);}appSession.setItem('artifact-selection:'+job.id,JSON.stringify([...selectedIds]));render();return;}
 if(control.id==='application'){selectApplication(control.value);return;}
 if(control.id==='package'){selected=control.value;packageChoiceMade=true;appLocal.setItem('releaseCenterPackage',selected);render();}
 else if(control.id==='commit'){chosenCommit=control.value;earlyProdOriginCheckSelected=false;const originOption=document.getElementById('early-prod-origin-check');if(originOption)originOption.checked=false;appLocal.setItem('releaseCenterCommit',chosenCommit);}
 else if(control.id==='prepare-test'){prepareTestSelected=control.checked===true;}
 else if(control.id==='early-prod-origin-check'){earlyProdOriginCheckSelected=control.checked===true;}
 else if(control.id==='rehearsal-source'){appSession.setItem(sourceKey(),control.value);render();}
 else if(control.dataset.storageKey){appSession.setItem(control.dataset.storageKey,control.value);render();}
 else if(control.dataset.resolutionDecision){appSession.setItem('releaseCenterDecision:'+control.dataset.resolutionDecision,control.value);}
});
 document.addEventListener('input',event=>{if(event.target.dataset.draftKey)appSession.setItem(event.target.dataset.draftKey,event.target.value);});
 document.addEventListener('click',async event=>{
 const planButton=event.target.closest('[data-job-plan]');
 if(planButton?.dataset.jobPlan!==undefined&&!planButton.disabled){planButton.disabled=true;const box=planButton.parentElement.querySelector('[data-plan-output]');try{const job=await api('jobs/'+encodeURIComponent(planButton.dataset.jobPlan));box.innerHTML=migrationPlan(job);}catch(exc){box.textContent='读取迁移明细失败：'+exc.message;}finally{planButton.disabled=false;}return;}
 const detailButton=event.target.closest('[data-job-detail]');
 if(detailButton?.dataset.jobDetail!==undefined&&!detailButton.disabled){detailButton.disabled=true;const box=detailButton.parentElement.querySelector('pre');try{const job=await api('jobs/'+encodeURIComponent(detailButton.dataset.jobDetail));box.textContent=pretty(job);}catch(exc){box.textContent='读取完整任务证据失败：'+exc.message;}finally{detailButton.disabled=false;}return;}
 const readButton=event.target.closest('[data-read-versions]');if(readButton?.dataset.readVersions!==undefined&&!readButton.disabled&&state){await refreshActualEnvironments();return;}
 const databaseButton=event.target.closest('[data-read-databases]');if(databaseButton?.dataset.readDatabases!==undefined&&!databaseButton.disabled&&state){await readDatabaseVersions();return;}
 const button=event.target.closest('[data-action]');if(!button||button.disabled||!state)return;button.disabled=true;
 const originApplication=applicationId,originEpoch=selectionEpoch;
 let sendingRecovery=false;
 try{
  const id=button.dataset.action,payload={requestId:crypto.randomUUID(),applicationId:originApplication};
  if(id==='verify-test'&&deploymentBlock(id))throw Error(deploymentBlock(id));
  if(!capabilityAllowed(id))throw Error('此操作当前未接入或未准备：'+(state.application.capabilityReasons?.[actionCapabilities[id]]||id));
  if(id==='scan-artifacts')payload.keepLatest=Number(document.getElementById('artifact-keep').value);
  else if(id==='retry-release-cleanup')payload.jobId=button.dataset.jobId;
  else if(id==='abort-test-preparation'){
   if(!remoteApplication()||!capability('parallelTestPreparation'))throw Error('此执行器尚未接入测试服并行准备');
   const original=state.jobs.find(j=>j.id===button.dataset.jobId);
   if(!original||original.action!=='build-release')throw Error('原构建任务不存在，请刷新核对');
   payload.jobId=original.id;payload.releaseTag=original.releaseTag;
   payload.note=button.closest('[data-test-preparation]').querySelector('[data-test-preparation-note]').value;
  }
  else if(id==='clean-artifacts'){const scan=artifactScan();if(!scan)throw Error('请先扫描');payload.scanJobId=scan.id;const selectedIds=artifactSelection(scan);payload.groups=artifactGroups(scan.result).filter(g=>g.items.some(r=>!r.reasons.length&&selectedIds.includes(r.id))).map(g=>g.key);payload.confirmation=document.getElementById('artifact-confirm').value.trim();}
  else if(id==='check-prerequisites'){
   payload.operation=precheckOperation();
   if(payload.operation==='build-release')payload.commit=document.getElementById('commit').value;
   else{payload.releaseTag=selected;if(payload.operation==='promote-backup'&&state.backupRetries?.[selected])payload.retryOf=state.backupRetries[selected];}
  }else if(id==='build-release'){payload.commit=document.getElementById('commit').value;if(remoteApplication()&&capability('parallelTestPreparation')&&document.getElementById('prepare-test')?.checked)payload.prepareTest=true;if(remoteApplication()&&capability('earlyProdOriginCheck')&&document.getElementById('early-prod-origin-check')?.checked)payload.earlyProdOriginCheck=true;}else if(!['register-targets','restore-metadata'].includes(id))payload.releaseTag=selected;
  if(id==='production-recovery'){
   const request=recoveryRequest(button.dataset);
   if(!request){button.disabled=false;return;}
   Object.assign(payload,request);
   sendingRecovery=recoverySubmitting=true;
   render();
  }
  if(id==='prepare-rehearsal'){payload.source=rehearsalSource();if(!payload.source)throw Error('请明确选择演练起点');if(button.dataset.purpose==='restore-drill')payload.purpose='restore-drill';}
  if(['promote-backup','publish-test'].includes(id)&&button.dataset.retryOf)payload.retryOf=button.dataset.retryOf;
  if(['inspect-interruption','reconcile-interruption'].includes(id)){
   const group=button.closest('[data-interruption]'),original=state.jobs.find(j=>j.id===group.dataset.interruption);
   if(!original)throw Error('原任务不存在，请刷新核对');
   payload.jobId=original.id;payload.releaseTag=original.releaseTag;
   if(id==='reconcile-interruption')payload.note=group.querySelector('[data-interruption-note]').value;
  }else if(['inspect-release-recovery','recover-release','accept-recovery'].includes(id)){
   const group=button.closest('[data-recovery]');payload.jobId=group.dataset.recovery;
   if(id!=='inspect-release-recovery')payload.note=group.querySelector('[data-recovery-note]').value;
  }else if(id==='resolve-task'){
   const job=state.jobs.find(j=>j.id===button.dataset.jobId);
   if(!job)throw Error('原任务不存在，请刷新核对');
   const group=button.closest('[data-resolution]');payload.jobId=job.id;payload.releaseTag=job.releaseTag;payload.decision=group.querySelector('[data-resolution-decision]').value;payload.note=group.querySelector('[data-resolution-note]').value;
  }else if(id==='audit-baseline'){
   payload.target=button.dataset.target;payload.currentReleaseTag=document.querySelector(`[data-audit-target="${payload.target}"]`).value;payload.note=document.querySelector(`[data-audit-note="${payload.target}"]`).value;
   if(!payload.currentReleaseTag)throw Error('请明确选择目标当前已运行的已知包');
  }else if(['function-passed','mark-tested','accept-rehearsal','accept-prod','accept-backup','reject-acceptance'].includes(id)){
   payload.note=remoteApplication()&&!['accept-prod','accept-backup','reject-acceptance'].includes(id)?'执行三项技术检查：版本镜像、迁移启动、真实登录进入页面':document.getElementById('accept-note').value;
  }
  if('note' in payload&&payload.note.trim().length<5)throw Error('请填写至少5字的真实核对或验收依据');
  await api('actions/'+id,payload,originApplication);if(originEpoch!==selectionEpoch)return;if(id==='build-release')resetBuildOptions();error='';await refresh();
 }catch(exc){if(originEpoch===selectionEpoch){error=exc.message;render();}}
 finally{if(sendingRecovery){recoverySubmitting=false;render();}}
});
function selectApplication(identity){
 resetBuildOptions();
 if(identity==='fenbeitong'&&applications.some(x=>x.id===identity&&x.status==='ready')){location.href='fenbeitong.html?app=fenbeitong&page=0';return;}
 applicationId=identity;selectionEpoch++;state=null;commits=[];busy=false;error='';connectionError='';liveVersions=null;versionsLoading=false;versionsError='';versionsAttempted=false;databaseVersions=null;databaseLoading=false;databaseError='';
 selected=appLocal.getItem('releaseCenterPackage')||'';chosenCommit=appLocal.getItem('releaseCenterCommit')||'';packageChoiceMade=appLocal.getItem('releaseCenterPackage')!==null;
 localStorage.setItem('releaseCenterApplication',identity);history.replaceState(null,'',appUrl(page));
 if(!applications.some(x=>x.id===identity)){error='未登记的应用，请明确选择其他应用；未自动切换。';render();return;}
 render();refresh();
}
async function refresh(){
 const current=applications.find(x=>x.id===applicationId),epoch=selectionEpoch,identity=applicationId;
 if(!current||current.status!=='ready'||refreshingEpoch===epoch)return;
 refreshingEpoch=epoch;
 try{
  const next=await api('ui-state',undefined,identity);if(epoch!==selectionEpoch)return;
  if(next.application?.id!==identity)throw Error('返回状态的应用身份不符，已停止显示。');
  state=next;connectionError='';
  if(page===0&&remoteApplication()&&state.application.capabilities?.currentVersions===true&&!versionsAttempted)readCurrentVersions();
  if(page===1&&!commits.length){const rows=await api('commits',undefined,identity);if(epoch!==selectionEpoch)return;commits=rows;if(!chosenCommit&&commits.length){chosenCommit=commits[0].commit;appLocal.setItem('releaseCenterCommit',chosenCommit);}}
  if(!packageChoiceMade&&!selected&&state.packages.length){selected=state.packages[0].releaseTag;packageChoiceMade=true;appLocal.setItem('releaseCenterPackage',selected);}
  render();
 }catch(exc){if(epoch===selectionEpoch){state=null;connectionError='发布状态读取失败：'+exc.message;render();}}
 finally{if(refreshingEpoch===epoch)refreshingEpoch=null;}
}
async function initialize(){try{const catalog=await api('applications');applications=catalog.applications;if(!Array.isArray(applications)||!applications.length)throw Error('没有已登记应用');selectApplication(applicationId||catalog.defaultApplication);}catch(exc){connectionError=exc.message;render();}}
initialize();setInterval(()=>{if(!document.querySelector('details[data-job-evidence][open],textarea:focus')&&!document.querySelector('select:focus'))refresh();},3000);
