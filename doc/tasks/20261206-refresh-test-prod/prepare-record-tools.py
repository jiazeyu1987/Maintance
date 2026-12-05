"""Adapt reviewed prior record audit and selective commit to this task."""
from pathlib import Path
task=Path(__file__).resolve().parent
prior=task.parent/'20261204-refresh-test-prod/final-d7a029af8'
s=(prior/'audit-task-records.py').read_text('utf8')
s=s.replace('Path(__file__).resolve().parent.parent','Path(__file__).resolve().parent')
s=s.replace('refresh-test-prod-20261204/final-d7a029af8','refresh-test-prod-20261206')
(task/'audit-task-records.py').write_text(s,encoding='utf8')
s=(prior/'commit-final-records.py').read_text('utf8')
s=s.replace('20261204-refresh-test-prod','20261206-refresh-test-prod').replace('refresh-test-prod-20261204/final-d7a029af8','refresh-test-prod-20261206')
s=s.replace("task.parent/'task.md'","task/'task.md'").replace("task.parent/'request-command-log.md'","task/'request-command-log.md'")
s=s.replace('- 2026-12-04 refresh-test-prod: user goal latest IntRuoyi -> test58 -> same package prod57.','- 2026-12-06 refresh-test-prod:')
s=s.replace("read_text('utf8')\nassert segment.startswith(marker)","read_text('utf8').lstrip()\nassert segment.startswith(marker)")
(task/'commit-final-records.py').write_text(s,encoding='utf8')
print('Prepared current task audit and selective commit tools')
