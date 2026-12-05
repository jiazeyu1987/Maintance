from pathlib import Path
old=Path('C:/SpugHandoff/release/private/latest-test-prod-20261204/repaired-e72db17d/drain-poll.py')
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/repaired-7e48ceecbf0a')
dest=out/'prebuild-readonly-drain.py'
assert not dest.exists()
source=old.read_text(encoding='utf-8').replace("'drain-'+env+'-history.private.jsonl'", "'prebuild-drain-'+env+'-history.private.jsonl'")
compile(source,str(dest),'exec')
dest.write_text(source,encoding='utf-8')
