"""Prepare scoped record collectors; this does not deploy or remove files."""
from pathlib import Path

task = Path(__file__).resolve().parent
prior = task.parents[1] / '20261207-latest-test-prod'
for name in ('collect-final-evidence.py', 'audit-task-records.py'):
    source = (prior / name).read_text(encoding='utf-8')
    source = source.replace('private/latest-test-prod-20261207', 'private/validated-test-prod-20261207')
    if name == 'audit-task-records.py':
        source = source.replace('task=Path(__file__).resolve().parent', 'task=Path(__file__).resolve().parent.parent')
    compile(source, str(task / name), 'exec')
    with (task / name).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(source)
    assert (task / name).read_text(encoding='utf-8') == source
print('Final collectors prepared, not executed')
