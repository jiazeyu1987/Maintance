"""Preserve main checkout edits and verify only this task's merge changes them."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

MAIN=Path('C:/Users/D01021/Documents/ChatGPT/Maintance')
EVIDENCE=Path('C:/SpugHandoff/release/parallel-closeout-1208')
TASK='doc/tasks/20261207-parallel-test-preparation/'
def git(*args):
    return subprocess.run(['git','-C',str(MAIN),*args],check=True,capture_output=True).stdout
def snapshot():
    names=set(git('diff','--name-only','-z').decode().split('\0')) | set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
    # Do not dereference unrelated untracked files (which may be network links).
    return {n:hashlib.sha256((MAIN/n).read_bytes()).hexdigest() for n in sorted(names) if n and (n.startswith(TASK) or n=='docs/request-command-log.md')}
if sys.argv[1]=='before':
    assert not git('diff','--cached','--name-only').strip(), 'Main index is occupied'
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE/'main-dirty.json').write_text(json.dumps(snapshot()),encoding='utf-8')
    for name in ('task.md','execution-log.md'):
        path=MAIN/TASK/name
        (EVIDENCE/name).write_bytes(path.read_bytes())
    print('Saved main dirty hashes and task records')
elif sys.argv[1]=='verify':
    old=json.loads((EVIDENCE/'main-dirty.json').read_text('utf-8'))
    changed=[n for n,h in old.items() if not n.startswith(TASK) and (hashlib.sha256((MAIN/n).read_bytes()).hexdigest() if (MAIN/n).is_file() else None)!=h]
    assert not changed, changed
    print('PASS: shared main command log unchanged; task record backups retained')
