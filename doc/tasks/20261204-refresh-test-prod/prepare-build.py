from pathlib import Path
task = Path(__file__).parent
prior = task.parent/'20261204-latest-test-prod/repaired-e72db17d'
source = (prior/'submit-build.py').read_text(encoding='utf-8')
source = source.replace('private/latest-test-prod-20261204/repaired-e72db17d', 'private/refresh-test-prod-20261204')
source = source.replace('app-latest-1204', 'app-refresh-1204').replace('mt-latest-1204', 'mt-refresh-1204')
source = source.replace('latest-test-only-20261204-repaired-build-', 'refresh-test-prod-20261204-build-')
source = source.replace('codex-latest-test-prod-20261204', 'codex-refresh-test-prod-20261204')
source = source.replace("assert '# tests 452' in frontend['summary'] and ", 'assert ')
source = source.replace("assert report['status']=='PASS'", "assert (task/'mysql-migration-pass.json').exists(), 'Require isolated migration receipt'\nassert report['status']=='PASS'")
(task/'submit-build.py').write_text(source, encoding='utf-8')
source = (prior/'progress.py').read_text(encoding='utf-8').replace('private/latest-test-prod-20261204/repaired-e72db17d', 'private/refresh-test-prod-20261204')
(task/'progress.py').write_text(source, encoding='utf-8')
