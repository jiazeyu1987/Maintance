import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release/private/update-test-20261203')
pages=root/'pages-test'
archive=pages/'attempt-1'
archive.mkdir()
for name in ('menu-page-check.cjs','menu-page.private.json','menu-page.private.png','menu-page-progress.private.json'):
    source=pages/name
    (archive/name).write_bytes(source.read_bytes())
# Restore the established post-navigation idle waits; only initial login uses
# DOM readiness. Do not force clicks, bypass navigation, or filter errors.
text=(root/'pages-baseline-2/menu-page-check.cjs').read_text(encoding='utf-8')
(pages/'menu-page-check.cjs').write_text(text,encoding='utf-8')
subprocess.run(['node','--check',str(pages/'menu-page-check.cjs')],check=True)
pin=dict(path=str(pages/'menu-page-check.cjs'),sha256=hashlib.sha256((pages/'menu-page-check.cjs').read_bytes()).hexdigest(),reason='Restore established post-navigation waits so menu rendering settles before ancestor state inspection. Preserve original failed attempt.')
(task/'verification-page-final-pin.json').write_text(json.dumps(pin,indent=2),encoding='utf-8')
print(json.dumps(pin))
