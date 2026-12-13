from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/latest-followup-1213'
for name in ('review-event-binding.py','install-event-binding.py'):
    text=(root/'sixstep-timed-20261213'/name).read_text('utf-8')
    text=text.replace("tag='2026-12-13-20-12-11'", "tag='2026-12-13-22-44-50'")
    text=text.replace('20261213-sixstep-timed/user-authorized-release', '20261213-release-followup/user-authorized-release')
    compile(text,str(out/name),'exec')
    with (out/name).open('x',encoding='utf-8') as f:f.write(text)
print('Review/install helpers prepared only; not executed')
