from pathlib import Path
import json
task=Path(__file__).resolve().parent
source=(task.parent/'20261206-latest-7e8ece9d/continue-remote-process.py').read_text('utf-8')
start=source.index('with sqlite3.connect(')
end=source.index('\nr.operation_context.binding',start)
source=source[:start]+"from state_store import read_state\nstate=read_state(root/'state/state.sqlite3')\njob=next(j for j in state['jobs'] if j['id']==submission['id'])"+source[end:]
source=source.replace('latest-7e8ece9d-20261206','latest-test-prod-20261207')
source=source.replace("out=out/('prod' if env=='prod' else 'test-retry1')","out=out/'prod' if env=='prod' else out")
source=source.replace('remote-deploy-observation.json','remote-deploy-observation.private.json')
source=source.replace('2026-12-06-19-39-58',json.loads((task/'package-pin.json').read_text('utf-8'))['releaseTag'])
compile(source,str(task/'continue-remote-process.py'),'exec')
with (task/'continue-remote-process.py').open('x',encoding='utf-8') as stream:stream.write(source)
print('process observer prepared')
