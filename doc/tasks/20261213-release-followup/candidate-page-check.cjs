const fs=require('node:fs'),path=require('node:path');
const {chromium}=require('C:/Users/D01021/Documents/ChatGPT/IntRuoyiE2E/node_modules/playwright');
const tag=process.argv[2];if(!/^\d{4}-\d{2}-\d{2}-\d\d-\d\d-\d\d$/.test(tag||''))throw Error('EXPLICIT_RELEASE_TAG_REQUIRED');
const creds=JSON.parse(fs.readFileSync('C:/SpugHandoff/release/private/loginCredentials.json','utf8').replace(/^\uFEFF/,''));
const environment=process.argv[5]||'prod';if(!['test','prod'].includes(environment))throw Error('ENV_INVALID');
const base=environment==='prod'?'http://172.30.30.57:38084':'http://172.30.30.58:8081',out=path.join(__dirname,environment+'-'+tag+'-candidate-v3');fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const context=await browser.newContext({viewport:{width:1500,height:1100},serviceWorkers:'block'});
 const page=await context.newPage();page.setDefaultTimeout(30000);
 const result={environment,releaseTag:tag,startedAt:new Date().toISOString(),checks:[],observations:[],status:'BLOCKED'};
 const checkpoint=()=>fs.writeFileSync(path.join(out,'menu-page-progress.private.json'),JSON.stringify(result,null,2),'utf8');
 for(const key of ['checks','observations']){const original=result[key].push.bind(result[key]);result[key].push=(...items)=>{const count=original(...items);checkpoint();return count;};}
 const allowed=new Set(['/admin-api/system/auth/login','/admin-api/system/captcha/get','/admin-api/system/captcha/check']);
 await context.route('**/*',async route=>{const req=route.request(),u=new URL(req.url());if(!['GET','HEAD','OPTIONS'].includes(req.method())&&!allowed.has(u.pathname)){result.observations.push({kind:'interception',path:u.pathname,method:req.method(),reason:'predeclared read-only boundary'});await route.abort('blockedbyclient');return;}await route.continue();});
 page.on('console',m=>{if(m.type()==='error')result.observations.push({kind:'console',message:m.text(),location:m.location()});});
 page.on('pageerror',e=>result.observations.push({kind:'pageerror',message:String(e)}));
 page.on('requestfailed',r=>result.observations.push({kind:'requestfailed',path:new URL(r.url()).origin+new URL(r.url()).pathname,error:r.failure()?.errorText}));
 let permissions,releaseInfo;const reads=[];
 page.on('response',r=>{const u=new URL(r.url());if(r.status()>=400)result.observations.push({kind:'http',path:u.pathname,status:r.status()});
  if(u.pathname.endsWith('/system/auth/get-permission-info'))reads.push(r.json().then(x=>permissions=x));
  if(u.pathname.endsWith('/release-info.json'))reads.push(r.json().then(x=>releaseInfo=x));
  if(u.pathname.startsWith('/admin-api/')&&r.headers()['content-type']?.includes('json'))reads.push(r.json().then(x=>{if(x.code!==undefined&&x.code!==0&&x.code!==200)result.observations.push({kind:'business',path:u.pathname,code:x.code,message:x.msg});}).catch(e=>result.observations.push({kind:'response-read',path:u.pathname,error:String(e)})));
 });
 try{
  await page.goto(base+'/login?redirect=/index',{waitUntil:'domcontentloaded'});
  await page.locator('.el-form:visible .el-select input').fill(creds.tenantName);await page.getByRole('option',{name:creds.tenantName,exact:true}).click();
  await page.getByPlaceholder('请输入用户名',{exact:true}).fill(creds.username);await page.locator('input[type=password]:visible').fill(creds.password);
  const remember=page.getByRole('checkbox',{name:'记住我',exact:true});if(await remember.isChecked())await remember.uncheck();
  const login=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/system/auth/login')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'登录',exact:true}).click();if((await(await login).json()).code!==0)throw Error('LOGIN_REJECTED');
  await page.waitForURL(u=>u.pathname!='/login');await page.locator('.el-menu').first().waitFor();await Promise.all(reads);
  if(permissions?.data?.user?.username!==creds.username)throw Error('IDENTITY_UNVERIFIED');
  result.checks.push({name:'real-login',status:'PASS'});
  if(process.argv[3]==='login-only'){result.status=result.observations.length?'NEEDS_REVIEW':'PASS';return;}
  const menu=page.locator('.el-menu').first();
  await menu.getByText('系统管理',{exact:true}).first().click();
  const responseWait=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/system/user/page')&&r.request().method()==='GET');
  await menu.getByText('用户管理',{exact:true}).first().click();
  const response=await responseWait,body=await response.json();
  if(!response.ok()||body.code!==0||!Array.isArray(body.data?.list)||body.data.list.length===0)throw Error('USER_DATA_UNVERIFIED');
  await page.waitForURL(u=>u.pathname==='/system/user');
  await page.locator('.el-table__body-wrapper').first().waitFor();
  await page.waitForLoadState('networkidle');
  result.checks.push({name:'user-page-real-data',status:'PASS',rows:body.data.list.length,total:body.data.total});

  const found=new Map();
  function visit(nodes,parent=null){for(const n of nodes||[]){if(found.has(n.id))throw Error('DUPLICATE_MENU');found.set(n.id,{node:n,parent});visit(n.children,n.id);}}
  visit(permissions.data.menus);
  const entries=[...found.values()].filter(x=>x.node.component==='dcc/registration-certificate/index/index');
  if(entries.length!==1)throw Error('CERTIFICATE_MENU_REQUIRED');
  const entry=entries[0],chain=[entry.node];let parent=entry.parent;
  while(parent!==null){const e=found.get(parent);if(!e)throw Error('MENU_PARENT_MISSING');chain.unshift(e.node);parent=e.parent;}
  for(let i=0;i<chain.length-1;i++){
    const next=menu.getByText(chain[i+1].name,{exact:true}).first();
    if(!await next.isVisible())await menu.getByText(chain[i].name,{exact:true}).first().click();
    await next.waitFor({state:'visible'});
  }
  const certWait=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/dcc/registration-certificates/page')&&r.request().method()==='GET');
  await menu.getByText(entry.node.name,{exact:true}).first().click();
  const certResponse=await certWait,certBody=await certResponse.json();
  if(!certResponse.ok()||certBody.code!==0||!Array.isArray(certBody.data?.list))throw Error('CERTIFICATE_PAGE_FAILED');
  const cert=page.getByTestId('registration-certificate-read-page');await cert.waitFor();
  await page.waitForLoadState('networkidle');
  if(await cert.locator('.el-alert--error:visible').count())throw Error('CERTIFICATE_PAGE_ERROR');
  result.checks.push({name:'certificate-menu-and-existing-data',status:'PASS',rows:certBody.data.list.length,total:certBody.data.total});
  await cert.getByText('分类组合筛选与日期范围',{exact:true}).click();
  const quick=cert.locator('.category-filters:visible');
  const dateRow=quick.locator('.el-form-item').filter({has:page.locator('.el-form-item__label').getByText('批准日期',{exact:true})});
  for(const [label,key,operator] of [['此日或之后','approvalStart','gte'],['此日或之前','approvalEnd','lte']]){
    const input=dateRow.getByPlaceholder(label,{exact:true});
    await input.fill('2026-12-02');await input.press('Tab');
    const filteredWait=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/dcc/registration-certificates/page')&&new URL(r.url()).searchParams.get(key)==='2026-12-02');
    await quick.getByRole('button',{name:'组合查询',exact:true}).click();
    const response=await filteredWait,body=await response.json();
    if(!response.ok()||body.code!==0||!Array.isArray(body.data?.list))throw Error('DATE_FILTER_FAILED');
    await page.waitForLoadState('networkidle');
    if(await cert.locator('.el-alert--error:visible').count())throw Error('DATE_FILTER_VISIBLE_ERROR');
    result.checks.push({name:'certificate-inclusive-date-filter',status:'PASS',key,operator,rows:body.data.list.length,total:body.data.total});
  }
  const dockRoot=page.getByTestId('release-info-dock');const dock=dockRoot.locator('button.release-info-dock__version');if((await dock.innerText()).trim()!=='版本 '+tag.slice(0,10))throw Error('PAGE_RELEASE_DATE_MISMATCH');if(!(await dockRoot.getByRole('button',{name:'刷新',exact:true}).isVisible()))throw Error('PAGE_REFRESH_CONTROL_MISSING');
  await dock.click();const dialog=page.locator('.el-dialog:visible');await dialog.getByText('版本变更说明',{exact:true}).waitFor();
  const changes=await dialog.locator('.release-info-dialog li').allTextContents();if(!changes.length)throw Error('CHANGELOG_EMPTY');
  await Promise.all(reads);if(releaseInfo?.releaseTag!==tag||releaseInfo?.sourceCommit!==process.argv[4])throw Error('RELEASE_INFO_MISMATCH');
  result.checks.push({name:'page-version-and-changelog',status:'PASS',releaseTag:releaseInfo.releaseTag,sourceCommit:releaseInfo.sourceCommit,changes});
  result.permissionMenus=permissions.data.menus;result.status=result.observations.length?'NEEDS_REVIEW':'PASS';
 }catch(e){result.error=String(e).replaceAll(creds.password,'<redacted>');process.exitCode=1;}
 finally{
  result.endedAt=new Date().toISOString();result.body=await page.locator('body').innerText().catch(()=>'<unavailable>');
  await page.screenshot({path:path.join(out,(process.argv[3]==='login-only'?'login-baseline.private':'menu-page.private')+'.png'),fullPage:true,animations:'disabled'}).catch(()=>{});
  fs.writeFileSync(path.join(out,(process.argv[3]==='login-only'?'login-baseline.private':'menu-page.private')+'.json'),JSON.stringify(result,null,2),'utf8');
  console.log(JSON.stringify({status:result.status,checks:result.checks,observations:result.observations.length,error:result.error}));await browser.close();
 }
})().catch(e=>{console.error(String(e).replaceAll(creds.password,'<redacted>'));process.exitCode=1;});
