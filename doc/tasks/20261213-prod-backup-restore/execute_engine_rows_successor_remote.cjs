// Send only the immutable, SHA-pinned package to the committed transaction.
// Default mode validates package bytes remotely without writing server state.
const fs=require('node:fs'),crypto=require('node:crypto');
const{spawnSync,spawn}=require('node:child_process');
const{sameCommittedSource}=require('./committed_source_identity.cjs');
const{remoteFailureSummary}=require('./remote_failure_summary.cjs');
const PRIVATE='C:/SpugHandoff/release/executor.private.json';
const scriptPath='doc/tasks/20261213-prod-backup-restore/install_engine_rows_successor_remote.py';
const taskPath='doc/tasks/20261213-prod-backup-restore/';
function git(args){const r=spawnSync('git',args,{encoding:'utf8',windowsHide:true});if(r.status!==0)throw Error('GIT_IDENTITY_CHECK_FAILED');return r.stdout.trim()}
function committed(commit,path){const r=spawnSync('git',['show',commit+':'+path],{windowsHide:true,maxBuffer:32*1024*1024});if(r.status!==0)throw Error('COMMITTED_INPUT_MISSING');return r.stdout}
function q(s){return "'"+s.replaceAll("'","'\\''")+"'"}
function predecessorFromInstaller(installerSource){
 const source=Buffer.isBuffer(installerSource)?installerSource.toString('utf8'):installerSource;
 if(typeof source!=='string')throw Error('PREDECESSOR_EXPECTATION_INVALID');
 const matches=[...source.matchAll(/^EXPECTED_OLD_PACKAGE='([0-9a-f]{64})'$/gm)];
 if(matches.length!==1)throw Error('PREDECESSOR_EXPECTATION_INVALID');
 return matches[0][1];
}
const install=process.argv.includes('--install');
if(require.main===module){
try{
 const TARGET_COMMIT=git(['rev-parse','HEAD']);const short=TARGET_COMMIT.slice(0,7);
 const output='C:/SpugHandoff/release/engine-source-runtime-rows-output-'+short;
 const CANDIDATE=output+'/backup-restore-standard-successor.tgz';
 if(git(['branch','--show-current'])!=='int_main')throw Error('INT_MAIN_REQUIRED');
 for(const path of ['execute_engine_rows_successor_remote.cjs','committed_source_identity.cjs','remote_failure_summary.cjs']){
  if(!sameCommittedSource(committed(TARGET_COMMIT,taskPath+path),fs.readFileSync(taskPath+path)))throw Error('WRAPPER_COMMIT_MISMATCH');
 }
 const source=committed(TARGET_COMMIT,scriptPath);
 if(process.argv.includes('--build')){
  if(install)throw Error('BUILD_INSTALL_MODES_CONFLICT');
  const builder=committed(TARGET_COMMIT,'ops/backup_engine/source_successor.py');
  const baseline=committed(TARGET_COMMIT,'ops/backup_engine/baselines/backup-restore-standard-convergence-2e2bbc1.tgz');
  const driver="import sys,json,base64;v=json.load(sys.stdin);n={'__name__':'committed_builder'};exec(compile(base64.b64decode(v['builder']),'source_successor.py','exec'),n);sys.stdout.buffer.write(n['build'](base64.b64decode(v['baseline']),v['commit'],predecessor_package_sha256=v['predecessor']))";
  const started=new Date().toISOString(),tick=process.hrtime.bigint();
  const built=spawnSync('docker',['run','--rm','--network','none','-i','python:3.12-bookworm','python','-B','-c',driver],{windowsHide:true,timeout:120000,maxBuffer:32*1024*1024,input:JSON.stringify({builder:builder.toString('base64'),baseline:baseline.toString('base64'),commit:TARGET_COMMIT,predecessor:predecessorFromInstaller(source)})});
  if(built.status!==0||!built.stdout.length)throw Error('COMMITTED_PACKAGE_BUILD_FAILED');
  fs.mkdirSync(output,{recursive:true});fs.writeFileSync(CANDIDATE,built.stdout,{flag:'wx'});
  const record={status:'PASS',commit:TARGET_COMMIT,packageSha256:crypto.createHash('sha256').update(built.stdout).digest('hex'),packageBytes:built.stdout.length,startedAt:started,finishedAt:new Date().toISOString(),elapsedMs:Number(process.hrtime.bigint()-tick)/1e6};
  fs.writeFileSync(output+'/build.json',JSON.stringify(record)+'\n',{flag:'wx'});console.log(JSON.stringify(record));
 }else{
 const raw=fs.readFileSync(CANDIDATE);const packageSha=crypto.createHash('sha256').update(raw).digest('hex');
 const built=JSON.parse(fs.readFileSync(output+'/build.json','utf8'));
 if(built.commit!==TARGET_COMMIT||built.packageSha256!==packageSha||built.packageBytes!==raw.length)throw Error('CANDIDATE_BUILD_MISMATCH');
 if(raw.length>32*1024*1024)throw Error('PACKAGE_TOO_LARGE');
 const cfg=JSON.parse(fs.readFileSync(PRIVATE,'utf8').replace(/^\uFEFF/,''));const t=cfg.targets.prod;
 const mode=install?'':' --validate-package-only';
 const remoteCommand="'/usr/local/libexec/spug-source-control-20261105/python/bin/python3.12' -B -c "+q(source.toString('utf8'))+' --source-commit '+q(TARGET_COMMIT)+mode;
 const args=['-F','NUL','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','IdentitiesOnly=yes','-i',cfg.sshIdentityFile,'-o','UserKnownHostsFile='+cfg.sshKnownHostsFile,'root@'+t.host,remoteCommand];
 const started=new Date().toISOString(),tick=process.hrtime.bigint();
 const child=spawn('ssh',args,{windowsHide:true});let stdout='',stderr='';
 child.stdout.on('data',x=>stdout+=x);child.stderr.on('data',x=>stderr+=x);
 child.on('error',()=>{console.error(JSON.stringify({status:'FAILED',errorCode:'SSH_START_FAILED'}));process.exitCode=1});
 child.on('close',code=>{
  const elapsedMs=Number(process.hrtime.bigint()-tick)/1e6;
  const result={startedAt:started,finishedAt:new Date().toISOString(),elapsedMs,exitCode:code,packageSha256:packageSha,packageBytes:raw.length,successorSourceCommit:TARGET_COMMIT,mode:install?'install':'validate-only'};
  if(code===0){try{result.remote=JSON.parse(stdout.trim())}catch{result.errorCode='REMOTE_JSON_INVALID';code=1}}
  else{Object.assign(result,remoteFailureSummary(stderr))}
  fs.writeFileSync(output+'/'+(install?'install':'validate')+'-'+Date.now()+'.json',JSON.stringify(result)+'\n',{flag:'wx'});
  console.log(JSON.stringify(result));if(code!==0)process.exitCode=code||1;
 });
 child.stdin.end(Buffer.from(raw.toString('base64')+'\n','ascii'));
 }
}catch(e){console.error(/^[A-Z0-9_]+$/.test(e.message)?e.message:'INSTALL_WRAPPER_PREFLIGHT_FAILED');process.exitCode=1}
}
module.exports={predecessorFromInstaller};
