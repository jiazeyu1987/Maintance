import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).parent
pages=Path('C:/SpugHandoff/release/private/update-test-20261203/pages-test')
archive=pages/'attempt-2'
archive.mkdir()
for name in ('menu-page-check.cjs','menu-page.private.json','menu-page.private.png','menu-page-progress.private.json'):
    (archive/name).write_bytes((pages/name).read_bytes())
script=pages/'menu-page-check.cjs'
text=script.read_text(encoding='utf-8')
start=text.index('  for(const ancestor of ancestors){')
end=text.index("  result.currentStep='role-page-click-and-response';",start)
text=text[:start]+'''  for(let index=0;index<ancestors.length;index++){
   const ancestor=ancestors[index];
   const title=menu.getByText(ancestor.name,{exact:true}).first();
   const child=menu.getByText((ancestors[index+1]||roles[0].node).name,{exact:true}).first();
   await title.waitFor({state:'visible'});
   const visible=await child.isVisible();
   result.menuExpansionEvidence=(result.menuExpansionEvidence||[]).concat([{name:ancestor.name,childVisibleBefore:visible}]);checkpoint();
   if(!visible)await title.click();
   await child.waitFor({state:'visible'});
   await child.click({trial:true});
  }
'''+text[end:]
script.write_text(text,encoding='utf-8')
subprocess.run(['node','--check',str(script)],check=True)
pin=dict(path=str(script),sha256=hashlib.sha256(script.read_bytes()).hexdigest(),reason='Use actual child visibility and Playwright trial actionability before expanding menu, rather than CSS class state that caused an already visible branch to be collapsed. No force click or route bypass.')
(task/'verification-page-final-pin.json').write_text(json.dumps(pin,indent=2),encoding='utf-8')
print(json.dumps(pin))
