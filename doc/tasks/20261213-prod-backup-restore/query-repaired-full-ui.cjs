const fs=require('node:fs');
const {chromium}=require('C:/Users/D01021/Documents/ChatGPT/IntRuoyiE2E/node_modules/playwright');
const login=JSON.parse(fs.readFileSync('C:/SpugHandoff/release/private/spug-login.private.json','utf8').replace(/^\uFEFF/,''));
const operationId=process.argv[2];
if(!/^smallapp-[a-f0-9]{32}$/.test(operationId||'')){console.error('OPERATION_ID_REQUIRED');process.exit(2)}
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try{
  const page=await browser.newPage();page.setDefaultTimeout(30000);
  await page.goto('http://127.0.0.1:18080/',{waitUntil:'domcontentloaded'});
  await page.locator('#username').fill(login.username);await page.locator('#password').fill(login.password);
  const wait=page.waitForResponse(r=>r.request().method()==='POST'&&r.url().includes('/account/login/'));
  await page.getByRole('button',{name:/^登\s*录$/}).click();const auth=await wait;
  if(auth.status()!==200||(await auth.json()).error)throw new Error('SPUG_LOGIN_FAILED');
  const warning=page.getByRole('button',{name:'知道了',exact:true});if(await warning.isVisible())await warning.click();
  await page.waitForFunction(()=>!!localStorage.getItem('token'));
  const result=await page.evaluate(async id=>{
   const headers={'X-Token':localStorage.getItem('token')};
   const read=async path=>{const r=await fetch('/backup-entry-api'+path,{headers,cache:'no-store'});let body;try{body=await r.json()}catch{body=null}return{http:r.status,body}};
   const [op,progress]=await Promise.all([read('/operations/'+encodeURIComponent(id)),read('/progress/'+encodeURIComponent(id))]);
   const record=op.body?.data||op.body||{},result=record.result||{};
   const safe=value=>Array.isArray(value)?value.map(safe):value&&typeof value==='object'?Object.fromEntries(Object.entries(value).filter(([key])=>!/(password|token|secret|credential|authorization|cookie)/i.test(key)).map(([key,item])=>[key,safe(item)])):value;
   return{operationHttp:op.http,operationId:record.request?.operationId||record.operationId||id,action:record.request?.action||record.action||null,dispatchState:record.dispatchState||null,resultState:result.state||null,errorCode:result.errorCode||op.body?.errorCode||null,result:safe(result),createdAt:record.createdAt||null,progressHttp:progress.http,progress:progress.body&&{state:progress.body.state,startedAt:progress.body.startedAt,finishedAt:progress.body.finishedAt,steps:progress.body.steps,events:progress.body.events}};
  },operationId);
  console.log(JSON.stringify({observedAt:new Date().toISOString(),loginHttp:auth.status(),...result}));
 }finally{await browser.close()}
})().catch(e=>{console.error(JSON.stringify({code:/^[A-Z0-9_]+$/.test(e.message)?e.message:'UI_STATUS_QUERY_FAILED'}));process.exitCode=1});
