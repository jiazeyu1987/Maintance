'use strict';
const fs=require('node:fs');
const crypto=require('node:crypto');
const{spawnSync}=require('node:child_process');
const{sameCommittedSource}=require('./committed_source_identity.cjs');
const task='doc/tasks/20261213-prod-backup-restore/';
const scriptPath=task+'repair_program_capture_pin_remote.py';
const privatePath='C:/SpugHandoff/release/executor.private.json';
const output='C:/SpugHandoff/release/sixstep-timed-20261215';
function git(args){const result=spawnSync('git',args,{encoding:'utf8',windowsHide:true});if(result.status!==0)throw Error('GIT_IDENTITY_CHECK_FAILED');return result.stdout.trim()}
function committed(commit,path){const result=spawnSync('git',['show',commit+':'+path],{windowsHide:true,maxBuffer:4*1024*1024});if(result.status!==0)throw Error('COMMITTED_INPUT_MISSING');return result.stdout}
function quote(value){return "'"+value.replaceAll("'","'\\''")+"'"}
const commit=git(['rev-parse','HEAD']);
if(git(['branch','--show-current'])!=='int_main')throw Error('INT_MAIN_REQUIRED');
const source=committed(commit,scriptPath);
if(!sameCommittedSource(source,fs.readFileSync(scriptPath)))throw Error('SCRIPT_COMMIT_MISMATCH');
const validate=process.argv.includes('--validate-only');
const install=process.argv.includes('--install');
if(validate===install||process.argv.length!==3)throw Error('MODE_REQUIRED');
const cfg=JSON.parse(fs.readFileSync(privatePath,'utf8').replace(/^\uFEFF/,''));
const target=cfg.targets.prod;
const pyCommand=quote(target.python)+' -B -c '+quote("exec(bytes.fromhex('"+source.toString('hex')+"'))")+
  (validate?' --validate-only':' --install --commit '+commit);
const args=['-F','NUL','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','IdentitiesOnly=yes',
  '-i',cfg.sshIdentityFile,'-o','UserKnownHostsFile='+cfg.sshKnownHostsFile,'root@'+target.host,pyCommand];
const startedAt=new Date().toISOString(),clock=process.hrtime.bigint();
const result=spawnSync('ssh',args,{windowsHide:true,encoding:'utf8',timeout:180000,maxBuffer:4*1024*1024});
const record={mode:validate?'validate-only':'install',commit,startedAt,finishedAt:new Date().toISOString(),
  elapsedNanoseconds:(process.hrtime.bigint()-clock).toString(),exitCode:result.status};
if(result.status===0){try{record.remote=JSON.parse(result.stdout.trim())}catch{record.errorCode='REMOTE_JSON_INVALID';process.exitCode=1}}
else{record.errorCode=result.error?'SSH_EXECUTION_FAILED':'REMOTE_OPERATION_FAILED';process.exitCode=1}
if(!fs.existsSync(output))fs.mkdirSync(output,{recursive:true});
record.receiptSha256=crypto.createHash('sha256').update(JSON.stringify(record)).digest('hex');
fs.writeFileSync(`${output}/program-capture-pin-${Date.now()}.json`,JSON.stringify(record)+'\n',{flag:'wx'});
console.log(JSON.stringify(record));
