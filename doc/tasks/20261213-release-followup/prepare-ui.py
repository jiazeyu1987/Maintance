from pathlib import Path
import subprocess
root=Path('C:/SpugHandoff/release')
out=root/'private/latest-followup-1213'
source=(root/'sixstep-timed-20261213/spug_ui.cjs').read_text('utf-8')
(out/'spug_ui.cjs').write_text(source,encoding='utf-8')
prior=(root/'private/validated-test-prod-20261207/prod/pages-prod-acceptance/menu-page-check.cjs').read_text('utf-8')
start=prior.index("  const menu=page.locator('.el-menu')")
end=prior.index("  const dockRoot=page.getByTestId('release-info-dock')")
middle="""  const menu=page.locator('.el-menu').first();
  await menu.getByText('系统管理',{exact:true}).first().click();
  const responseWait=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/system/user/page')&&r.request().method()==='GET');
  await menu.getByText('用户管理',{exact:true}).first().click();
  const response=await responseWait,body=await response.json();
  if(!response.ok()||body.code!==0||!Array.isArray(body.data?.list)||body.data.list.length===0)throw Error('USER_DATA_UNVERIFIED');
  await page.waitForURL(u=>u.pathname==='/system/user');
  await page.locator('.el-table__body-wrapper').first().waitFor();
  await page.waitForLoadState('networkidle');
  result.checks.push({name:'user-page-real-data',status:'PASS',rows:body.data.list.length,total:body.data.total});
"""
page=prior[:start]+middle+prior[end:]
page=page.replace("const base='http://172.30.30.57:38084',out=__dirname;", "const environment=process.argv[5]||'prod';if(!['test','prod'].includes(environment))throw Error('ENV_INVALID');\nconst base=environment==='prod'?'http://172.30.30.57:38084':'http://172.30.30.58:38084',out=path.join(__dirname,environment+'-'+tag);fs.mkdirSync(out,{recursive:true});")
page=page.replace("environment:'prod',releaseTag:tag", "environment,releaseTag:tag")
page=page.replace("environment+'-'+tag", "environment+'-'+tag+'-v2'")
page=page.replace("!==tag.slice(0,10)", "!=='版本 '+tag.slice(0,10)")
(out/'page-check.cjs').write_text(page,encoding='utf-8')
node='C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
for p in (out/'page-check.cjs',out/'spug_ui.cjs'):
    subprocess.run([node,'--check',str(p)],check=True)
print('UI scripts prepared and syntax verified')
