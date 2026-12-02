import hashlib, json, subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release')
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
identity='20261201_mes_process_navigation_grouping'
manifest=json.loads((root/'state/packages/2026-12-02-16-34-34/manifest.json').read_text(encoding='utf-8'))
entries=[m for m in manifest['migrations'] if m['migrationId']==identity]
source=subprocess.check_output(['git','-C',str(repo),'-c','http.proxy=http://127.0.0.1:7890','show','origin/int_main:IntRuoyiBackend/sql/mysql/'+identity+'.sql'])
old=subprocess.check_output(['git','-C',str(repo),'show','11a2c165c:IntRuoyiBackend/sql/mysql/'+identity+'.sql'])
crlf=lambda b:b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
report=dict(migrationId=identity,previousRelease=manifest['releaseTag'],sealed=entries,newGitSha256=hashlib.sha256(source).hexdigest(),newCheckoutCRLFSha256=hashlib.sha256(crlf(source)).hexdigest(),oldCheckoutCRLFSha256=hashlib.sha256(crlf(old)).hexdigest(),semanticChange=source.replace(b'\r\n',b'\n')!=old.replace(b'\r\n',b'\n'))
Path(__file__).with_name('migration-history-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
