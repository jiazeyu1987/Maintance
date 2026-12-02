import json,hashlib
from pathlib import Path
out=Path('C:/SpugHandoff/release/private/refresh-test-20261202/pages-test')
p=out/'menu-page-check.cjs';raw=p.read_bytes();s=raw.decode('utf-8').replace('\r\n','\n')
archive=out/'menu-page-check-first-attempt.cjs'
if archive.exists():assert archive.read_bytes()==raw,'Live helper changed since preserved failure'
else:archive.write_bytes(raw)
(out/'menu-page-first-attempt.failure.json').write_text(json.dumps(dict(status='BLOCKED',reason='Unhandled role page response timeout at line81; no final structured evidence emitted, no partial checks accepted',releaseTag='2026-12-02-22-39-51',scriptSha256=hashlib.sha256(raw).hexdigest(),session=66123,exitCode=1),indent=2),encoding='utf-8')
old="""  const roleResponse=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/system/role/page')&&r.request().method()==='GET');
  await menu.getByText(roles[0].node.name,{exact:true}).first().click();
  const rr=await roleResponse,rb=await rr.json();if(!rr.ok()||rb.code!==0||!Array.isArray(rb.data?.list))throw Error('ROLE_PAGE_READ_FAILED');"""
new="""  result.currentStep='role-menu-ancestors';
  const ancestors=[];let parentId=roles[0].parent;
  while(parentId!==null){const entry=found.get(parentId);if(!entry)throw Error('ROLE_MENU_PARENT_MISSING');ancestors.unshift(entry.node);parentId=entry.parent;}
  result.roleMenuPath=[...ancestors,roles[0].node].map(n=>({id:n.id,name:n.name,path:n.path}));
  for(const ancestor of ancestors){
   const title=menu.getByText(ancestor.name,{exact:true}).first();
   await title.waitFor({state:'visible'});
   const submenu=title.locator('xpath=ancestor::li[contains(@class,"el-sub-menu")][1]');
   if(!(await submenu.getAttribute('class')).split(/\\s+/).includes('is-open'))await title.click();
  }
  result.currentStep='role-page-click-and-response';
  const [rr]=await Promise.all([
   page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/system/role/page')&&r.request().method()==='GET'),
   menu.getByText(roles[0].node.name,{exact:true}).first().click()
  ]);
  const rb=await rr.json();if(!rr.ok()||rb.code!==0||!Array.isArray(rb.data?.list))throw Error('ROLE_PAGE_READ_FAILED');"""
assert old in s;s=s.replace(old,new)
# All page events/checkpoints are persisted as they arrive, so even process-level
# failure retains the observed boundary. No events are filtered or suppressed.
needle=" const allowed=new Set("
assert needle in s
s=s.replace(needle," const checkpoint=()=>fs.writeFileSync(path.join(out,'menu-page-progress.private.json'),JSON.stringify(result,null,2),'utf8');\n for(const key of ['checks','observations']){const original=result[key].push.bind(result[key]);result[key].push=(...items)=>{const count=original(...items);checkpoint();return count;};}\n"+needle)
p.write_text(s,encoding='utf-8')
print('Preserved failed attempt; role navigation now expands actual ancestors and awaits response/click together.')
