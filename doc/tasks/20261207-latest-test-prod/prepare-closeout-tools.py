from pathlib import Path

task=Path(__file__).resolve().parent
prior=task.parent/'20261206-latest-7e8ece9d'
for name in ('closeout-worktrees.py','audit-task-records.py'):
    source=(prior/name).read_text('utf-8')
    for old,new in [('latest-7e8ece9d-20261206','latest-test-prod-20261207'),
                    ('helper-pins.json','package-pin.json'),("out/'test-retry1'",'out'),
                    ('audit-20261206','audit-20261207'),
                    ('app-latest-7e8ece9d','app-latest-1207'),('mt-latest-7e8ece9d','mt-latest-1207')]:
        source=source.replace(old,new)
    compile(source,str(task/name),'exec')
    with (task/name).open('x',encoding='utf-8') as stream:stream.write(source)
print('closeout helpers prepared; not executed')
