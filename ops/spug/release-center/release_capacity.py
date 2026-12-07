"""Candidate-bound peak reservation; estimates never replace live storage checks.

Call package_capacity only after the original package has passed its existing
hash checks. Header scans avoid hashing a large archive again just for sizes.
"""
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from intruoyi_runtime import require, package_identity

UNIT = 4096
VERSION = 'release-capacity-v1'


def positive(value, key):
    require(type(value) is int and value > 0, 'Explicit positive byte budget required: '+key)
    return value


def allocation(size):
    return ((size + UNIT - 1) // UNIT + 1) * UNIT


def package_capacity(root, manifest, identity):
    root = Path(root)
    expected = {'manifest.json'} | {row['name'] for row in manifest['files']}
    archive_path = root/'release.tar'
    require(archive_path.is_file() and not archive_path.is_symlink(), 'Candidate archive missing or linked')
    expanded = 0
    with tarfile.open(archive_path, 'r:') as archive:
        members = archive.getmembers()
        require(len(members) == len(expected) and {row.name for row in members} == expected,
                'Capacity archive members differ from manifest')
        directories = set()
        for member in members:
            name = PurePosixPath(member.name)
            require(member.isfile() and not member.issparse() and not name.is_absolute()
                    and '..' not in name.parts, 'Unsupported capacity archive member')
            expanded += allocation(member.size)
            directories.update(str(p) for p in name.parents if str(p) != '.')
        require(archive.getmember('manifest.json').size <= 16*1024*1024, 'Capacity manifest exceeds limit')
        require(json.load(archive.extractfile('manifest.json')) == manifest, 'Capacity archive manifest differs')
        expanded += UNIT * len(directories)
    image_files = [row['name'] for row in manifest['files']
                   if row['name'].endswith(('.tar', '.tar.gz')) and 'image' in row['name']]
    require(len(image_files) == 1, 'One explicit image archive required for capacity')
    # Read nested headers from the original archive, including before remote
    # extraction. Loose files cannot understate the immutable package budget.
    with tarfile.open(archive_path,'r:') as archive:
        image_member = archive.getmember(image_files[0])
        image_size = image_member.size
        with archive.extractfile(image_member) as source:
            layer_bytes = image_layer_allocation(source)
    # Import may keep a temporary expanded layer while committing its snapshot.
    facts = dict(version=VERSION, packageIdentity=package_identity(manifest),
                 archiveSha256=identity['sha256'], manifestSha256=identity['manifestSha256'],
                 archiveBytes=archive_path.stat().st_size,
                 expandedBytes=expanded+UNIT, imageArchiveBytes=image_size,
                 imageImportBytes=allocation(image_size)+2*layer_bytes,
                 allocationUnitBytes=UNIT)
    validate_capacity(facts,manifest,identity)
    return facts


def image_layer_allocation(source):
    layer_bytes = 0
    with tarfile.open(fileobj=source, mode='r:*') as images:
        image_manifest = images.getmember('manifest.json')
        require(image_manifest.isfile() and image_manifest.size <= 16*1024*1024,
                'Unsupported Docker save manifest for capacity')
        entries = json.load(images.extractfile(image_manifest))
        require(isinstance(entries, list) and entries, 'Docker save capacity manifest empty')
        layers = set()
        for entry in entries:
            require(isinstance(entry,dict) and isinstance(entry.get('Layers'), list), 'Docker save layer inventory required')
            layers.update(entry['Layers'])
        for name in sorted(layers):
            member = images.getmember(name)
            require(member.isfile() and not member.issparse(), 'Unsupported Docker layer capacity member')
            with images.extractfile(member) as stream, tarfile.open(fileobj=stream, mode='r:*') as layer:
                directories = set()
                for item in layer:
                    require(not item.issparse() and (item.isfile() or item.isdir() or item.issym() or item.islnk()),
                            'Unsupported Docker layer capacity entry')
                    # Count links too; never deduplicate potentially materialized data.
                    layer_bytes += allocation(item.size)
                    directories.update(str(p) for p in PurePosixPath(item.name).parents if str(p) != '.')
                layer_bytes += UNIT * len(directories)
    return layer_bytes


def validate_capacity(facts, manifest=None, identity=None):
    require(isinstance(facts, dict) and facts.get('version') == VERSION, 'Candidate capacity evidence required')
    for key in ('archiveBytes','expandedBytes','imageArchiveBytes','imageImportBytes','allocationUnitBytes'):
        positive(facts.get(key),key)
    require(facts['allocationUnitBytes'] == UNIT and facts['imageImportBytes'] >= facts['imageArchiveBytes'],
            'Unsupported candidate allocation model')
    for key in ('packageIdentity','archiveSha256','manifestSha256'):
        require(isinstance(facts.get(key),str) and re.fullmatch('[a-f0-9]{64}',facts[key]), 'Invalid capacity identity: '+key)
    if manifest is not None:
        require(facts['packageIdentity'] == package_identity(manifest), 'Candidate capacity package identity differs')
    if identity is not None:
        require(facts['archiveSha256'] == identity['sha256'] and facts['manifestSha256'] == identity['manifestSha256'],
                'Candidate capacity archive identity differs')
    return facts


def storage_plan(profile, facts, phase, recovery_mode, staging, docker):
    validate_capacity(facts)
    require(phase in ('before-upload','before-expand','before-stop'), 'Unknown candidate capacity phase')
    require(recovery_mode in ('checkpoint','external'), 'Explicit recovery mode required for capacity')
    recovery = positive(profile.get('recoveryCheckpointBudgetBytes'),'recoveryCheckpointBudgetBytes') if recovery_mode == 'checkpoint' else 0
    staging_floor = positive(profile.get('minimumStagingFreeBytes'),'minimumStagingFreeBytes')
    docker_key = 'minimumDockerRuntimeFreeBytes' if phase == 'before-stop' else 'minimumDockerFreeBytes'
    docker_floor = positive(profile.get(docker_key),docker_key)
    staged = recovery + (facts['expandedBytes'] if phase != 'before-stop' else 0)
    if phase == 'before-upload':
        staged += facts['archiveBytes']
    imported = facts['imageImportBytes'] if phase != 'before-stop' else 0
    grouped = {}
    for role, observation, extra, floor in (('staging',staging,staged,staging_floor),('docker',docker,imported,docker_floor)):
        device = observation.get('device')
        require(type(device) is int and type(observation.get('freeBytes')) is int and observation['freeBytes'] >= 0,
                'Filesystem identity and available bytes required')
        require(0 < observation.get('allocationUnitBytes',UNIT) <= UNIT, 'Filesystem allocation unit exceeds capacity model')
        row = grouped.setdefault(device,dict(device=device,freeBytes=observation['freeBytes'],allocationBytes=0,floorBytes=0,roles=[]))
        row['freeBytes'] = min(row['freeBytes'],observation['freeBytes'])
        row['allocationBytes'] += extra
        row['floorBytes'] = max(row['floorBytes'],floor)
        row['roles'].append(role)
    for row in grouped.values():
        row['requiredBytes'] = row['allocationBytes'] + row['floorBytes']
        require(row['freeBytes'] >= row['requiredBytes'], 'Insufficient candidate capacity '+phase+': roles='
                +','.join(row['roles'])+', freeBytes='+str(row['freeBytes'])+', requiredBytes='+str(row['requiredBytes']))
    return dict(scope='candidate',version=VERSION,phase=phase,packageIdentity=facts['packageIdentity'],
                recoveryMode=recovery_mode,recoveryBudgetBytes=recovery,filesystems=list(grouped.values()),
                model='conservative reservation; live capture checks remain required')


def verify_checkpoint_budget(profile, root):
    budget = positive(profile.get('recoveryCheckpointBudgetBytes'),'recoveryCheckpointBudgetBytes')
    files = list(Path(root).glob('recovery*'))
    require(files and all(path.is_file() and not path.is_symlink() for path in files), 'Checkpoint artifacts missing or unsafe')
    actual = sum(allocation(path.stat().st_size) for path in files)
    require(actual <= budget, 'Checkpoint exceeded recoveryCheckpointBudgetBytes; migration refused')
    return dict(budgetBytes=budget,actualBytes=actual)
