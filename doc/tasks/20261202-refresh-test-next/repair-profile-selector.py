import json,hashlib
from pathlib import Path
out=Path('C:/SpugHandoff/release/private/refresh-test-20261202/pages-test')
p=out/'menu-page-check.cjs';s=p.read_text(encoding='utf-8')
v=json.loads((out/'menu-page.private.json').read_text(encoding='utf-8'))
assert v['status']=='BLOCKED' and 'strict mode violation' in v['error']
assert any(c['name']=='tenant-common-permissions-read-only' and c['status']=='PASS' for c in v['checks'])
for name in ['menu-page-check.cjs','menu-page.private.json','menu-page.private.png','menu-page-progress.private.json']:
    source=out/name;dest=out/('attempt2-'+name);assert not dest.exists();dest.write_bytes(source.read_bytes())
old="await page.getByRole('menuitem',{name:'个人中心',exact:true}).click();"
new="await page.locator('.el-dropdown-menu:visible').getByRole('menuitem',{name:'个人中心',exact:true}).click();"
assert s.count(old)==1;s=s.replace(old,new);p.write_text(s,encoding='utf-8')
pin=dict(file='pages-test/menu-page-check.cjs',sha256=hashlib.sha256(p.read_bytes()).hexdigest(),reason='Expand actual role menu ancestors; scope profile menu to the opened avatar dropdown; persist all raw checks/observations')
Path(__file__).with_name('verification-page-final-pin.json').write_text(json.dumps(pin,indent=2),encoding='utf-8')
print('Preserved second failed attempt; scoped profile menu to visible avatar dropdown.')
