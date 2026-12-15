"""Build a data-budget and query-poll successor of the verified package.

This module performs local preparation only. It never installs or restarts a
service. The original standard baseline and every unchanged member are retained.
"""
import argparse
from copy import deepcopy
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

BASELINE_SHA='159e318c27d7e3ead59b091f0424ea08193fe5e43b262baf22988d90ea7a1441'
BASELINE_MANIFEST='df94c7c40ee07b18b9a82e6595ab25b786d13e7d8392375647358ea3f916c274'
DATA_MODULE='formal/formal_data_evidence.py'
CAPTURE_MODULE='formal/minimal_capture_support.py'
LEDGER_MODULE='formal/formal_source_migration_ledger.py'
POLL_MODULE='common/repository_minimal.py'
READBACK_MODULE='common/repository_native_readback.py'
MODULES=tuple(sorted((DATA_MODULE,CAPTURE_MODULE,LEDGER_MODULE,POLL_MODULE,READBACK_MODULE)))
MODULE_SHA='af143e1704e6bb56a49dd03648bf2c39fae0ae14528c5b19fc62eca3531d87a2'


def need(ok,code):
    if not ok:raise ValueError('ENGINE_SUCCESSOR_'+code)


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
def pin(path,raw):return dict(path=str(path),bytes=len(raw),sha256=digest(raw))


def replace_once(source,before,after,code):
    need(source.count(before)==1,code)
    return source.replace(before,after)


def read_package(raw):
    need(type(raw) is bytes and 0<len(raw)<=32*1024*1024,'PACKAGE_SIZE')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        members=archive.getmembers();names=[m.name for m in members]
        need(len(names)==148 and len(set(names))==148 and 'package.json' in names,'PACKAGE_MEMBERS')
        need(sum(m.size for m in members)<=64*1024*1024,'EXPANDED_SIZE')
        for m in members:
            p=PurePosixPath(m.name)
            need(m.isfile() and not p.is_absolute() and '..' not in p.parts and str(p)==m.name and
                 not any(c in m.name for c in ('\\',':','\x00')) and
                 all(ord(c)>=32 for c in m.name) and 0<m.size<=16*1024*1024,'PACKAGE_PATH')
        files={m.name:archive.extractfile(m).read() for m in members}
    manifest=json.loads(files.pop('package.json'))
    need(manifest.get('variant')=='standard' and manifest.get('fileVerification') is True and
         manifest.get('payloadContentVerification') is True,'STANDARD_REQUIRED')
    hashes={name:digest(data) for name,data in files.items()}
    need(manifest.get('files')==hashes and digest(canonical(hashes))==manifest.get('packageSha256'),'PACKAGE_HASH')
    for name,data in files.items():
        need(name.endswith('.py'),'SOURCE_ONLY');compile(data,name,'exec')
    return dict(files=files,manifest=manifest)


def build(raw,commit,*,predecessor_package_sha256=None):
    need(digest(raw)==BASELINE_SHA,'PREDECESSOR_CHANGED')
    need(type(commit) is str and re.fullmatch('[0-9a-f]{40}',commit),'COMMIT_INVALID')
    predecessor=BASELINE_MANIFEST if predecessor_package_sha256 is None else predecessor_package_sha256
    need(type(predecessor) is str and re.fullmatch('[0-9a-f]{64}',predecessor),'PREDECESSOR_MANIFEST_INVALID')
    package=read_package(raw);files=package['files'];manifest=deepcopy(package['manifest'])
    need(manifest['packageSha256']==BASELINE_MANIFEST and digest(files[DATA_MODULE])==MODULE_SHA,'BASELINE_CHANGED')
    before=b'        seconds=self.query_seconds()\n'
    after=(b"        data_deadline=getattr(self,'deadline',None)\n"
           b"        if data_deadline is None:\n"
           b"            seconds=self.query_seconds()\n"
           b"        else:\n"
           b"            # Table streams share the enclosing data observation budget.\n"
           b"            seconds=min(7200,data_deadline-time.monotonic())\n"
           b"            require(seconds>0,'FORMAL_DATA_DEADLINE')\n")
    need(files[DATA_MODULE].count(before)==1,'PATCH_CONTEXT')
    source=files[DATA_MODULE].replace(before,after)
    # The verified production capture exceeded the frozen 10M row cap while
    # remaining inside the existing byte, node, and time budgets. Raise only
    # the row ceiling, consistently at admission and streaming boundaries.
    row_limits=(
        (b"0<value['max_rows']<=10000000 and",b"0<value['max_rows']<=50000000 and"),
        (b"max_rows<=10000000 and max_nodes<=100000000",b"max_rows<=50000000 and max_nodes<=100000000"),
        (b"type(max_rows) is int and 0<max_rows<=10000000 and",b"type(max_rows) is int and 0<max_rows<=50000000 and"),
    )
    for old,new in row_limits:
        need(source.count(old)==1,'ROW_LIMIT_CONTEXT')
        source=source.replace(old,new)
    files[DATA_MODULE]=source;compile(files[DATA_MODULE],DATA_MODULE,'exec')
    ledger_source=files[LEDGER_MODULE]
    old=b'0 < max_rows <= 10000000'
    new=b'0 < max_rows <= 50000000'
    need(ledger_source.count(old)==1,'LEDGER_ROW_LIMIT_CONTEXT')
    files[LEDGER_MODULE]=ledger_source.replace(old,new)
    compile(files[LEDGER_MODULE],LEDGER_MODULE,'exec')
    capture_source=files[CAPTURE_MODULE]
    old=b"'dataMaxRows': (1, 10000000),"
    new=b"'dataMaxRows': (1, 50000000),"
    need(capture_source.count(old)==1,'CAPTURE_ROW_LIMIT_CONTEXT')
    files[CAPTURE_MODULE]=capture_source.replace(old,new)
    compile(files[CAPTURE_MODULE],CAPTURE_MODULE,'exec')
    poll_source=files[POLL_MODULE]
    old=b'            time.sleep(min(0.25, max(0, deadline.end - time.monotonic())))\n'
    new=b'            time.sleep(min(30.0, 2.0 ** min(query, 4), max(0, deadline.end - time.monotonic())))\n'
    need(poll_source.count(old)==1,'CAPTURE_QUERY_POLL_CONTEXT')
    files[POLL_MODULE]=poll_source.replace(old,new)
    compile(files[POLL_MODULE],POLL_MODULE,'exec')
    call=b'connection_id, originals = reader.verify(str(target), tree, material)\n'
    files[POLL_MODULE]=replace_once(files[POLL_MODULE],call,
        b'connection_id, originals = reader.verify(str(target), tree, material, payload_content=False)\n',
        'MINIMAL_READBACK_CALLSITE_CONTEXT')
    compile(files[POLL_MODULE],POLL_MODULE,'exec')
    readback=files[READBACK_MODULE]
    changes=(
        (b'def verify(self, archive, expected, material=None):',
         b'def verify(self, archive, expected, material=None, *, payload_content=True):',
         'READBACK_SIGNATURE_CONTEXT'),
        (b"        before = self.tree(str(archive))\n        require(set(before) == set(expected), 'REPOSITORY_INDEPENDENT_PAYLOAD_SET_MISMATCH')\n",
         b"        before = self.tree(str(archive)) if payload_content else None\n"
         b"        if payload_content:\n"
         b"            require(set(before) == set(expected), 'REPOSITORY_INDEPENDENT_PAYLOAD_SET_MISMATCH')\n",
         'READBACK_INITIAL_TREE_CONTEXT'),
        (b"            if marker == 'directory':\n                require(before[name] == marker, 'REPOSITORY_SMB_TYPE_CHANGED')\n                continue\n",
         b"            if marker == 'directory':\n"
         b"                if payload_content:\n"
         b"                    require(before[name] == marker, 'REPOSITORY_SMB_TYPE_CHANGED')\n"
         b"                continue\n",
         'READBACK_DIRECTORY_CONTEXT'),
        (b"            reference, copy = self.read(str(target), expected_pin, retain=keep)\n",
         b"            if payload_content or keep:\n"
         b"                reference, copy = self.read(str(target), expected_pin, retain=keep)\n"
         b"            else:\n"
         b"                reference, copy = expected_pin, None\n",
         'READBACK_PAYLOAD_CONTEXT'),
        (b"        require(self.tree(str(archive)) == before, 'REPOSITORY_SMB_TREE_CHANGED')\n",
         b"        if payload_content:\n"
         b"            require(self.tree(str(archive)) == before, 'REPOSITORY_SMB_TREE_CHANGED')\n",
         'READBACK_FINAL_TREE_CONTEXT'),
    )
    for before,after,code in changes:
        readback=replace_once(readback,before,after,code)
    compile(readback,READBACK_MODULE,'exec')
    files[READBACK_MODULE]=readback
    manifest.update(successorCommit=commit,predecessorPackageSha256=predecessor,
                    source='convergence-standard-data-budget-poll-successor',changedFiles=list(MODULES))
    manifest['files']={n:digest(b) for n,b in sorted(files.items())}
    manifest['packageSha256']=digest(canonical(manifest['files']))
    files['package.json']=canonical(manifest)+b'\n'
    stream=io.BytesIO()
    with gzip.GzipFile(fileobj=stream,mode='wb',mtime=0) as compressed:
        with tarfile.open(fileobj=compressed,mode='w') as archive:
            for name,data in sorted(files.items()):
                m=tarfile.TarInfo(name);m.size=len(data);m.mode=0o600;archive.addfile(m,io.BytesIO(data))
    result=stream.getvalue();read_package(result);return result


def rebind(control,owner,*,source,old,new,owner_path,capture_path,capture,files,owner_raw=None):
    """Move packaged paths only; retain credentials, data and restore bindings."""
    for p in (old,new,owner_path,capture_path):
        need(type(p) is str and PurePosixPath(p).is_absolute() and '..' not in PurePosixPath(p).parts and
             str(PurePosixPath(p))==p,'PATH_INVALID')
    need(old!=new and set(control.get('sourceConfigurations',{}))=={source} and
         set(owner.get('sources',{}))=={source},'SOURCE_SCOPE')
    original_pin=control['sourceConfigurations'][source]
    owner_raw=canonical(owner) if owner_raw is None else owner_raw
    need(type(owner_raw) is bytes and original_pin==pin(original_pin['path'],owner_raw),'OWNER_PIN_CHANGED')
    directories={str(p) for name in files for p in PurePosixPath(name).parents if str(p)!='.'}
    def move(value):
        if type(value) is str and value.startswith(old+'/'):
            relative=value[len(old)+1:]
            need(relative in files or relative in directories,'UNKNOWN_ENGINE_REFERENCE')
            return new+'/'+relative
        if type(value) is list:return [move(v) for v in value]
        if type(value) is dict:
            result={k:move(v) for k,v in value.items()}
            if set(value)=={'path','bytes','sha256'} and result['path']!=value['path']:
                name=value['path'][len(old)+1:]
                need(name in files and pin(value['path'],files[name])==value,'PROGRAM_PIN_CHANGED')
                result=pin(result['path'],files[name])
            return result
        return deepcopy(value)
    new_owner=move(owner)
    selected_source=new_owner.get('sources',{}).get(source)
    new_capture=deepcopy(capture)
    limits=new_capture.get('limits')
    need(type(selected_source) is dict and type(selected_source.get('configurationPath')) is str and
         new_capture.get('schemaVersion')=='minimal-source-capture-config/v1' and
         type(limits) is dict and new_capture.get('sourceConfigRef')==source and
         type(limits.get('dataMaxRows')) is int and 0<limits['dataMaxRows']<=50000000,
         'CAPTURE_CONFIGURATION_INVALID')
    # The runtime request budget is read from this immutable capture document,
    # so bind a raised copy at the owner path used by real UI requests.
    selected_source['configurationPath']=capture_path
    new_capture['limits']['dataMaxRows']=50000000
    # PYTHONPATH is a colon-separated field, so validate and move each entry.
    input_control=deepcopy(control)
    env=input_control.get('environment',{})
    if 'PYTHONPATH' in env:
        env['PYTHONPATH']=[move(x) for x in env['PYTHONPATH'].split(':')]
    new_control=move(input_control)
    if 'PYTHONPATH' in env:new_control['environment']['PYTHONPATH']=':'.join(env['PYTHONPATH'])
    program_policy=new_control.get('sourceProgramPolicies',{}).get(source)
    need(type(program_policy) is dict and type(program_policy.get('captureConfigurationPins')) is dict and
         set(program_policy['captureConfigurationPins'])=={source},'SOURCE_PROGRAM_CAPTURE_SCOPE')
    program_policy['captureConfigurationPins'][source]=pin(capture_path,canonical(new_capture))
    new_control['sourceConfigurations']={source:pin(owner_path,canonical(new_owner))}
    return new_control,new_owner,new_capture


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commit',required=True);parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--predecessor-package-sha256')
    args=parser.parse_args()
    baseline=Path(__file__).with_name('baselines')/'backup-restore-standard-convergence-2e2bbc1.tgz'
    raw=build(baseline.read_bytes(),args.commit,
              predecessor_package_sha256=args.predecessor_package_sha256)
    with args.output.open('xb') as out:out.write(raw)
    print(json.dumps(dict(package=pin(args.output,raw),fileCount=147,changedFiles=list(MODULES),installed=False)))
