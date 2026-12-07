"""Stop only this task's verified installer after testing an improved official route."""
import json
from pathlib import Path
import psutil

task = Path(__file__).resolve().parent
record = json.loads((task / 'browser-install-process.json').read_text(encoding='utf-8'))
process = psutil.Process(record['pid'])
assert process.cmdline() == record['command'], process.cmdline()
assert abs(process.create_time() - record['startedAtEpoch']) < 5
children = process.children(recursive=True)
identities = [{'pid': item.pid, 'createTime': item.create_time(), 'command': item.cmdline()} for item in [process, *children]]
assert all(item['createTime'] >= process.create_time() for item in identities)
receipt = {'reason': 'Verified official CDN direct route and official redirect target proxy route; no timeout-based restart', 'processes': identities}
(task / 'browser-install-direct-cancel.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
process.terminate()
process.wait(timeout=15)
for identity in identities[1:]:
    try:
        child = psutil.Process(identity['pid'])
        assert child.create_time() == identity['createTime']
        child.terminate()
        child.wait(timeout=15)
    except psutil.NoSuchProcess:
        pass
receipt['status'] = 'STOPPED_OWNED_PROCESS_TREE'
(task / 'browser-install-direct-cancel.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False))
