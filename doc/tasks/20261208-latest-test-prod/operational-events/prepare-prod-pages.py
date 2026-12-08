from pathlib import Path
task=Path(__file__).resolve().parent;attempt=task.parent/'attempt-35a83ceb'
prod=Path('C:/SpugHandoff/release/private/final-test-prod-20261208/prod')
pages=prod/'events-attempt/pages-prod-acceptance';pages.mkdir(exist_ok=False)
(pages/'menu-page-check.cjs').write_bytes((prod/'pages-prod-acceptance/menu-page-check.cjs').read_bytes())
for name in ('record-page-review.py','inspect-page-receipt.py'):
    p=attempt/name;s=p.read_text('utf-8')
    s=s.replace("base/'prod'","base/'prod/events-attempt'").replace("'prod/pages-prod-acceptance'","'prod/events-attempt/pages-prod-acceptance'")
    p.write_text(s,encoding='utf-8')
print('New production acceptance evidence directory prepared')
