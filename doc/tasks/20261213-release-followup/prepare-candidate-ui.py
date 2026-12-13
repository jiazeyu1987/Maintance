# Historical first-pass generator; superseded by audited candidate-page-check.cjs. Do not rerun.
raise SystemExit('Use the audited candidate-page-check.cjs snapshot; original failure evidence retained')
from pathlib import Path
import subprocess
out=Path('C:/SpugHandoff/release/private/latest-followup-1213')
source=(out/'page-check.cjs').read_text('utf-8')
extra="""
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
  const quick=cert.locator('.table-quick-filter:visible');
  for(const [label,key,operator] of [['批准日期起始','approvalStart','大于等于'],['批准日期截止','approvalEnd','小于等于']]){
    await quick.locator('.table-quick-filter__field').click();
    await page.getByRole('option',{name:label,exact:true}).click();
    const actualOperator=await quick.locator('.table-quick-filter__operator').innerText();
    if(actualOperator.trim()!==operator)throw Error('DATE_OPERATOR_MISMATCH');
    const input=quick.locator('.table-quick-filter__value--single-date input');
    await input.fill('2026-12-02');await input.press('Tab');
    const filteredWait=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/dcc/registration-certificates/page')&&new URL(r.url()).searchParams.get(key)==='2026-12-02');
    await quick.getByRole('button',{name:'查询',exact:true}).click();
    const response=await filteredWait,body=await response.json();
    if(!response.ok()||body.code!==0||!Array.isArray(body.data?.list))throw Error('DATE_FILTER_FAILED');
    await page.waitForLoadState('networkidle');
    if(await cert.locator('.el-alert--error:visible').count())throw Error('DATE_FILTER_VISIBLE_ERROR');
    result.checks.push({name:'certificate-inclusive-date-filter',status:'PASS',key,operator,rows:body.data.list.length,total:body.data.total});
  }
"""
source=source.replace("  const dockRoot=",extra+"  const dockRoot=",1)
source=source.replace("environment+'-'+tag+'-v2'","environment+'-'+tag+'-candidate'")
(out/'candidate-page-check.cjs').write_text(source,encoding='utf-8')
subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(out/'candidate-page-check.cjs')],check=True)
print('Candidate UI checker prepared')
