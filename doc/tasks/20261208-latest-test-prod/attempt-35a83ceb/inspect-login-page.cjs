// Read the actual public login document without credentials or traffic alteration.
const fs=require('node:fs');
const {chromium}=require('C:/Users/D01021/Documents/ChatGPT/IntRuoyiE2E/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const context=await browser.newContext({serviceWorkers:'block'});const page=await context.newPage();
 const result={requests:[],responses:[],errors:[]};const safe=u=>{const x=new URL(u);return x.origin+x.pathname};
 page.on('request',r=>result.requests.push({method:r.method(),url:safe(r.url()),type:r.resourceType()}));
 page.on('response',r=>result.responses.push({status:r.status(),url:safe(r.url())}));
 page.on('pageerror',e=>result.errors.push(String(e)));
 page.on('requestfailed',r=>result.errors.push({url:safe(r.url()),failure:r.failure()}));
 try{
  const response=await page.goto('http://172.30.30.58:8081/login?redirect=/index',{waitUntil:'domcontentloaded',timeout:45000});
  result.http=response.status();result.html=(await response.text()).slice(0,12000);
  await page.getByRole('button',{name:'登录',exact:true}).waitFor({state:'visible',timeout:45000});
  result.dom=await page.evaluate(()=>({ready:document.readyState,title:document.title,body:document.body?.innerText}));
 }catch(e){result.failure=String(e)}
 finally{
  fs.writeFileSync('C:/SpugHandoff/release/private/final-test-prod-20261208/login-page-diagnostic.json',JSON.stringify(result,null,2),'utf8');
  console.log(JSON.stringify(result));await browser.close();
 }
})();
