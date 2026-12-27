"""Test-only coordinated patch. Called under the shared remote operation lock.

Only compatible changes are admissible: the backend is validated and opened
before the frontend switch. Restore reverses the order. Both retain the
legacy executors' own durable receipts, locks, identity and startup checks.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
from tempfile import TemporaryDirectory

import backend_patch_agent as back
import frontend_patch_agent as front
from backend_patch_contract import need, validate_manifest, RUNTIME_POLICY, PREFIX

HTML = '/usr/share/nginx/html'
TAG = r'\d{4}(-\d{2}){5}'
JOB = r'JOB-[a-f0-9]{10}'
SHA = '[a-f0-9]{64}'


def read(path):
    need(path.is_file() and not path.is_symlink(), '增量回执缺失或不安全')
    return json.loads(path.read_text('utf-8'))


def check_path(name):
    p = PurePosixPath(name)
    need(p.parts and not p.is_absolute() and name == p.as_posix() and '..' not in p.parts
         and not re.search(r'[\\:\x00-\x1f\x7f]', name), '前端资源路径不安全')


def check_index(index):
    need(isinstance(index, dict) and {'index.html','release-info.json'} <= set(index),
         '前端缺少入口或版本元数据')
    for name, checksum in index.items():
        check_path(name)
        need(re.fullmatch(SHA, checksum), '前端资源摘要无效')
        need(all(str(parent) not in index for parent in PurePosixPath(name).parents),
             '前端文件与目录冲突')


def validate(m):
    need(m.get('kind') == 'smart-test' and m.get('applicationId') == 'intruoyi'
         and not set(m).intersection(('sql','migrations','images','hooks','data','executionPlans')),
         '仅允许 IntRuoyi 测试服增量补丁')
    p = m['plan']
    tag, base = m['releaseTag'], m['baseReleaseTag']
    need(re.fullmatch(TAG, tag) and re.fullmatch(TAG, base)
         and p['releaseTag'] == p['origin']['releaseTag'] == base and tag > base, '主版本或增量版本不匹配')
    need(set(p['targets']) == {'test'} and all(re.fullmatch('[a-f0-9]{40}', m.get(k, ''))
         and m[k] == p[k] for k in ('gitCommit','baseGitCommit')), '测试服目标或提交身份不匹配')
    parts = {k for k in ('frontend','backend') if m.get(k)}
    need(parts == {'frontend':{'frontend'}, 'backend':{'backend'}, 'joint':{'frontend','backend'}}.get(p['mode']),
         '增量发布内容不符合申请范围')
    check_index(p['frontendIndex'])
    expected = set()
    if 'backend' in parts:
        b = validate_manifest(m['backend'])
        need(b['databasePolicy'] == RUNTIME_POLICY and b['baseline']['origins'] == {'test':p['origin']}
             and all(m[k] == b[k] for k in ('releaseTag','baseReleaseTag','gitCommit','baseGitCommit'))
             and b['metadata']['backendPatchTag'] == tag and b['metadata']['sourceCommit'] == m['gitCommit']
             and b['metadata']['backendJarSha256'] == b['files'][0]['sha256']
             and all(f in m['files'] for f in b['files']), '后端程序与联合清单不匹配')
        expected.update(('app.jar','release-info.json'))
    if 'frontend' in parts:
        meta = m['frontend']['metadata']
        check_index(m['frontend']['index'])
        need(meta['releaseTag'] == meta['baseReleaseTag'] == base
             and meta['frontendPatchTag'] == tag and meta['sourceCommit'] == m['gitCommit'],
             '前端版本与联合清单不匹配')
        expected.add('frontend.tar')
    need(expected == {f['name'] for f in m['files']} and len(m['files']) == len(expected)
         and all(re.fullmatch(SHA, f['sha256']) for f in m['files']), '增量包文件范围错误')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def site_index(site):
    need(site.is_dir() and not site.is_symlink(), '前端根目录无效')
    result = {}
    for path in site.rglob('*'):
        need(not path.is_symlink() and (path.is_dir() or path.is_file()), '前端静态目录含链接或特殊文件')
        if path.is_file():
            result[path.relative_to(site).as_posix()] = digest(path)
    check_index(result)
    return result


def apply_delta(site, archive, old, target):
    """Only a private copy is ever edited. Verify old, changed and final sets."""
    check_index(target['index'])
    need(site_index(site) == old, '前端静态资源与起点不一致')
    changed = {k for k, v in target['index'].items() if old.get(k) != v}
    with tarfile.open(archive, 'r:') as delta:
        members = delta.getmembers()
        need(len(members) == len(changed) and {m.name for m in members} == changed
             and all(m.isfile() and not m.issparse() for m in members), '前端增量包成员不符')
        for name in set(old) - set(target['index']):
            (site/name).unlink()
        for path in sorted(site.rglob('*'), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        for member in members:
            dst = site/member.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            # Never truncate a possibly hardlinked sibling in the Docker copy.
            if dst.exists():
                dst.unlink()
            with delta.extractfile(member) as src, dst.open('xb') as out:
                shutil.copyfileobj(src, out)
    need(site_index(site) == target['index'] and read(site/'release-info.json') == target['metadata'],
         '前端增量合成结果不符合目标摘要或版本')
    for path in [site, *site.rglob('*')]:
        path.chmod(0o755 if path.is_dir() else 0o644)


def inventory(remote, container):
    info = remote.inspect(container)
    for mount in info['Mounts']:
        dest = mount['Destination'].rstrip('/')
        need(not (HTML == dest or HTML.startswith(dest+'/') or dest.startswith(HTML+'/')),
             '前端目录受运行挂载覆盖')
    # No application path is interpolated into this command.
    command = ('cd /usr/share/nginx/html && bad=$(find . ! -type d ! -type f -print) '
               '&& test -z "$bad" && find . -type f -print0 | xargs -0 sha256sum')
    lines = remote.run(['docker','exec',info['Id'],'sh','-ec',command], timeout=300)
    result = {}
    for line in lines.decode('utf-8').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  \./(.+)',line)
        need(match and match[2] not in result, '无法核对前端静态清单')
        result[match[2]] = match[1]
    check_index(result)
    return result


def database_unchanged(before, after):
    need(all(before[k] == after[k] for k in ('schemaSha256','ledgerSha256','databaseIdentity'))
         and before['components']['database'] == after['components']['database'], '数据库或迁移台账已改变')


def image_base(remote, image):
    """Reuse the original runtime to avoid adding another site layer on each patch."""
    current = remote.inspect(image)
    need(current['Id'] == image, '前端基础镜像身份变化')
    ancestor = (current['Config'].get('Labels') or {}).get('intruoyi.smart.base', image)
    need(re.fullmatch('sha256:'+SHA, ancestor), '前端运行镜像身份无效')
    base = remote.inspect(ancestor)
    layers = base['RootFS']['Layers']
    need(base['Id'] == ancestor and layers and current['RootFS']['Layers'][:len(layers)] == layers
         and not base['Config'].get('OnBuild'), '前端运行镜像来源不匹配')
    return base


def check_space(staging, docker, shared, peak, reserve):
    need(type(reserve) is int and reserve > 0, '缺少 Docker 运行空间保留值')
    # Site reconstruction and a second copy for offline image validation,
    # plus Docker context, layer and build cache on the Docker filesystem.
    local = 2*peak + 1024**3
    engine = 3*peak + reserve
    need(staging >= local and docker >= engine and (not shared or staging >= local + engine),
         '前端合成或镜像文件系统空间不足')


def check_stage_budget(profile, remote, root, peak):
    engine = Path(remote.run(['docker','info','--format','{{.DockerRootDir}}']).decode().strip())
    need(engine.is_absolute() and engine.is_dir(), '未找到 Docker 数据目录')
    check_space(shutil.disk_usage(root).free,shutil.disk_usage(engine).free,
                root.stat().st_dev == engine.stat().st_dev,peak,profile.get('minimumDockerRuntimeFreeBytes'))


def make_image(profile, m, root, a):
    remote = a['remote']
    comp = m['plan']['origin']['components']['frontend']
    source_kb = remote.run(['docker','exec',comp['containerId'],'du','-sk',HTML]).split()[0]
    need(source_kb.isdigit(), '前端站点容量读取失败')
    check_stage_budget(profile,remote,root,int(source_kb)*1024 + (root/'frontend.tar').stat().st_size)
    base = image_base(remote, comp['imageId'])
    pinned = 'intruoyi-smart-base:'+base['Id'].split(':')[1]
    name = 'intruoyi-smart-test:'+m['releaseTag']
    with TemporaryDirectory(dir=root) as folder:
        context = Path(folder)
        site = context/'site'
        site.mkdir()
        remote.run(['docker','cp',comp['containerId']+':'+HTML+'/.',str(site)],timeout=300)
        apply_delta(site, root/'frontend.tar', m['plan']['frontendIndex'], m['frontend'])
        remote.run(['docker','tag',base['Id'],pinned])
        (context/'Dockerfile').write_text(
            'FROM '+pinned+'\nLABEL intruoyi.smart.base="'+base['Id']+'"\n'
            'RUN rm -rf /usr/share/nginx/html\nCOPY site/ /usr/share/nginx/html/\n','utf-8')
        remote.run(['docker','build','--network=none','--pull=false','-t',name,str(context)],timeout=1200)
        image = remote.inspect(name)
        need(re.fullmatch('sha256:'+SHA,image['Id']) and image_base(remote,image['Id'])['Id'] == base['Id'],
             '前端镜像构建身份不一致')
        container = remote.run(['docker','create','--network','none',image['Id']]).decode().strip()
        need(re.fullmatch(SHA,container), '前端镜像验包容器编号无效')
        try:
            check = context/'check'
            check.mkdir()
            remote.run(['docker','cp',container+':'+HTML+'/.',str(check)],timeout=300)
            need(site_index(check) == m['frontend']['index'], '前端候选镜像内容不匹配')
        finally:
            remote.run(['docker','rm','-v',container])
        return dict(name=name, id=image['Id'])


def subdir(profile, kind, tag, job):
    path = Path(profile['stagingRoot'])/(kind+'-patches')/tag/job
    need(path.is_absolute() and not path.is_symlink() and all(not p.is_symlink() for p in path.parents),
         '增量暂存目录存在链接或路径无效')
    return path


def stage(profile, payload, root, a):
    m, job = payload['manifest'], payload['workflowJobId']
    p, tag = m['plan'], m['releaseTag']
    need(root.is_dir() and (root/'release.tar').stat().st_size == payload['archive']['bytes'], '原包大小不符')
    a['unpack_original_package'](root, m, payload['archive'])
    need(back.observation(profile,a) == p['origin'], '实际版本已偏离增量起点')
    if m.get('backend'):
        folder = subdir(profile,'backend',tag,job)
        folder.mkdir(mode=0o700,parents=True,exist_ok=False)
        for item in m['backend']['files']:
            # Same filesystem. Preserve the legacy runtime's mount paths.
            os.link(root/item['name'],folder/item['name'])
        back.write(folder/'manifest.json', m['backend'])
        need(read(folder/'release-info.json') == m['backend']['metadata'], '后端版本文件与清单不符')
    record = dict(jobId=job, archive=payload['archive'])
    if m.get('frontend'):
        folder = subdir(profile,'frontend',tag,job)
        folder.mkdir(mode=0o700,parents=True,exist_ok=False)
        os.link(root/'frontend.tar',folder/'frontend.tar')
        record['image'] = make_image(profile,m,root,a)
    back.write(root/'staged.json',record)
    return dict(staged=True)


def verify_program(profile, a, m, record, *, restored=False):
    origin = m['plan']['origin']
    actual = back.observation(profile,a)
    database_unchanged(origin,actual)
    need(actual['releaseTag'] == origin['releaseTag'], '基础版本已改变')
    for role in ('backend','frontend'):
        if restored or not m.get(role):
            current, old = actual['components'][role], origin['components'][role]
            need(all(current[k] == old[k] for k in ('containerId','imageId'))
                 and actual[role+'Metadata'] == origin[role+'Metadata']
                 and actual[role+'PatchTag'] == origin[role+'PatchTag'], role+' 原程序身份不一致')
    if not restored and m.get('backend'):
        need(actual['backendMetadata'] == m['backend']['metadata']
             and actual['backendPatchTag'] == m['releaseTag']
             and actual['backendJarSha256'] == m['backend']['files'][0]['sha256'], '后端程序版本不匹配')
    else:
        need(actual['backendJarSha256'] == origin['backendJarSha256']
             and actual['backendConfigSha256'] == origin['backendConfigSha256'], '原后端程序或配置漂移')
    index = m['plan']['frontendIndex']
    if not restored and m.get('frontend'):
        need(actual['frontendMetadata'] == m['frontend']['metadata']
             and actual['components']['frontend']['imageId'] == record['image']['id'], '前端候选版本不匹配')
        index = m['frontend']['index']
    need(inventory(a['remote'],profile['frontend']) == index, '前端实际资源不匹配')
    return actual


def switch_frontend(profile, payload, a, record, expected):
    m, job = payload['manifest'], payload['workflowJobId']
    remote = a['remote']
    need(back.observation(profile,a) == expected and
         inventory(remote,profile['frontend']) == m['plan']['frontendIndex'], '切换前程序起点漂移')
    before = front.observation(profile,a)
    need(before['metadata'] == expected['frontendMetadata']
         and all(all(value[key] == expected['components'][role][key] for key in value)
                 for role,value in before['components'].items()), '切换前服务已发生变化')
    image = record['image']
    need(remote.inspect(image['name'])['Id'] == image['id'], '合成的前端镜像已改变')
    patch = dict(kind='frontend-patch', applicationId='intruoyi',
                 releaseTag=m['releaseTag'], baseReleaseTag=m['baseReleaseTag'],
                 images={'frontend':image}, metadata=m['frontend']['metadata'],
                 backendImageId=before['components']['backend']['imageId'],
                 backendProgram=before.get('backendProgram'),
                 files=[f for f in m['files'] if f['name']=='frontend.tar'])
    folder = subdir(profile,'frontend',m['releaseTag'],job)
    front.write(folder/'manifest.json',patch)
    front.execute(profile,dict(payload, action='frontend-patch-deploy', manifest=patch, origin=before),a)


def backend_deploy_scope(profile, a):
    """Isolate background writers only on the disposable smart TEST probe."""
    need(profile.get('environment') == 'test', '智能增量只读探针仅允许测试服')
    # Spring Boot maps dots to underscores and removes hyphens in environment keys.
    switches = ('YUDAO_LOCALJOBCONTROL_DCCBATCHRECOGNITIONENABLED',
                'YUDAO_LOCALJOBCONTROL_DCCNASTRANSFERENABLED',
                'YUDAO_LOCALJOBCONTROL_DCCNASCONTROLAUDITENABLED',
                'YUDAO_LOCALJOBCONTROL_SHOWROOMPRODUCTCOVERBATCHRESUMEENABLED',
                'YUDAO_LOCALJOBCONTROL_STARTUPSYNCENABLED')

    def clone(original, image, maintenance=None):
        config = a['clone_config'](original, image, maintenance)
        if maintenance is not True:
            return config
        # Never override explicit settings, JVM/CLI options or higher-priority
        # Spring JSON. The legacy patch preflight also calls this before stopping writers.
        conflicts = tuple(key.replace('_', '') for key in switches) + ('SPRINGAPPLICATIONJSON',)
        for field in ('Env', 'Cmd', 'Entrypoint'):
            for entry in config.get(field) or []:
                normalized = re.sub('[^A-Z0-9]', '', entry.upper())
                need(not any(key in normalized for key in conflicts), '智能增量只读探针与已有启动配置冲突')
        config['Env'] = config['Env'] + [key+'=false' for key in switches]
        return config

    return dict(a, clone_config=clone)


def deploy(profile, payload, a, root, record):
    m = payload['manifest']
    path = root/'deployment.json'
    need(not path.exists(), '部署已登记，禁止重复执行')
    check_stage_budget(profile,a['remote'],root,0)
    expected = m['plan']['origin']
    need(back.observation(profile,a) == expected and
         inventory(a['remote'],profile['frontend']) == m['plan']['frontendIndex'], '增量起点已改变')
    receipt = dict(record,status='running')
    back.write(path, receipt)
    try:
        if m.get('backend'):
            result = back.execute(profile,dict(payload,action='backend-patch-deploy',
                                               manifest=m['backend'],origin=expected),
                                  backend_deploy_scope(profile,a))
            expected = result['observation']
        if m.get('frontend'):
            switch_frontend(profile,payload,a,record,expected)
        actual = verify_program(profile,a,m,record)
        receipt.update(status='succeeded',observation=actual)
        back.write(path,receipt)
        return dict(status='succeeded',observation=actual)
    except Exception as exc:
        back.write(path,dict(receipt,status='failed',errorType=type(exc).__name__))
        raise


def restore_identity(expected, actual):
    database_unchanged(expected,actual)
    for role in ('frontend','backend'):
        need(all(expected['components'][role][k] == actual['components'][role][k]
                 for k in ('imageId','containerId')), '容器已被替换，不能恢复旧任务')
    need(all(expected[k] == actual[k] for k in ('releaseTag','backendJarSha256','backendConfigSha256',
                                              'frontendMetadata','backendMetadata')),
         '运行程序与原任务回执不匹配')


def restore(profile, payload, a, root, record):
    m, original = payload['manifest'], payload['originalJobId']
    remote = a['remote']
    tag, origin = m['releaseTag'], m['plan']['origin']
    old_front = subdir(profile,'frontend',tag,original)
    old_back = subdir(profile,'backend',tag,original)
    if (root/'deployment.json').exists():
        receipt = read(root/'deployment.json')
        need(receipt['archive'] == payload['archive'] and receipt['jobId'] == original, '原任务包身份不一致')
        if receipt['status'] == 'succeeded':
            # The application may be unhealthy. Check identities without a readiness wait.
            restore_identity(receipt['observation'],back.observation(profile,a,online=False))
            index = m['frontend']['index'] if m.get('frontend') else m['plan']['frontendIndex']
            need(inventory(remote,profile['frontend']) == index, '前端静态资源已漂移，不能回退旧任务')
    front_started = m.get('frontend') and (old_front/'deployment.json').is_file()
    back_started = m.get('backend') and (old_back/'deployment.json').is_file()
    if not front_started and not back_started:
        # No legacy executor wrote its pre-effect receipt. Never infer success
        # from that alone; require the intact untouched origin and no live worker.
        back.require_no_other_stdin_workers()
        need(back.observation(profile,a) == origin and back.fence_state(profile,remote)=='0\t0',
             '原任务未确认切换，现场已变化')
        back.require_no_other_stdin_workers()
    else:
        db = remote.inspect(profile['database'])
        need(db['Id'] == origin['components']['database']['containerId']
             and db['Image'] == origin['components']['database']['imageId'], '数据库容器起点已改变')
        if back_started:
            # The legacy restore checks ownership after stopping writers.
            # Check once here too, before any program changes.
            names = remote.run(['docker','ps','-a','--format','{{.Names}}']).decode().splitlines()
            if profile['backend'] in names:
                live = remote.inspect(profile['backend'])
                labels = live['Config'].get('Labels') or {}
                need(live['Id'] == origin['components']['backend']['containerId']
                     or (labels.get(PREFIX+'tag') == tag and labels.get(PREFIX+'root') == str(old_back)),
                     '后端已切换到其他版本，禁止覆盖')
            else:
                old = remote.inspect(profile['backend']+'-before-'+original)
                need(old['Id'] == origin['components']['backend']['containerId'], '原后端容器身份不一致')
        if front_started:
            before = read(old_front/'deployment.json')['origin']['components']
            for role in ('backend','database'):
                info = remote.inspect(profile[role])
                need(info['Id'] == before[role]['containerId'] and info['Image'] == before[role]['imageId']
                     and info['State']['StartedAt'] == before[role]['startedAt'],
                     '前端切换后服务容器或启动时间已改变，禁止覆盖')
            patch = read(old_front/'manifest.json')
            need(patch['images'] == {'frontend':record['image']} and patch['releaseTag'] == tag
                 and patch['metadata'] == m['frontend']['metadata'], '前端原任务回执与发布不匹配')
            front.execute(profile,dict(payload,action='frontend-patch-restore',manifest=patch),a)
        if back_started:
            back.execute(profile,dict(payload,action='backend-patch-restore',manifest=m['backend']),a)
    actual = verify_program(profile,a,m,record,restored=True)
    result = dict(status='succeeded',originalJobId=original,observation=actual,databaseRestored=False)
    back.write(root/'restored.json',result)
    return result


def execute(profile, payload, a):
    need(profile.get('environment') == 'test' and payload.get('target','test') == 'test',
         '智能增量发布仅允许测试服')
    action = payload.get('action')
    if action == 'smart-test-observe':
        origin = back.observation(profile,a)
        index = inventory(a['remote'],profile['frontend'])
        return dict(origin=origin,frontendIndex=index)
    need(action in ('smart-test-prepare','smart-test-stage','smart-test-deploy',
                    'smart-test-verify','smart-test-restore'), '未知增量操作')
    job = payload.get('workflowJobId','')
    need(re.fullmatch(JOB,job), '缺少增量任务编号')
    if action != 'smart-test-verify':
        need(re.fullmatch(r'OP-[a-f0-9]{20}',payload.get('operationId','')), '缺少共享操作锁及远端操作编号')
    m, archive = payload['manifest'],payload['archive']
    validate(m)
    binding = {k:profile.get(k) for k in ('host','environment','entryUrl','frontend','backend','database')}
    need(all(binding.values()) and binding == m['plan']['targets']['test'], '目标登记与封包时不同')
    need(re.fullmatch(SHA,archive['sha256']) and re.fullmatch(SHA,archive['manifestSha256'])
         and type(archive['bytes']) is int and archive['bytes'] > 0, '缺少增量包原始证据')
    original = job
    if action in ('smart-test-verify','smart-test-restore'):
        original = payload.get('originalJobId','')
        need(re.fullmatch(JOB,original) and job != original, '原增量部署任务编号无效')
    root = subdir(profile,'smart',m['releaseTag'],original)
    if action == 'smart-test-prepare':
        root.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        needed = 2*archive['bytes'] + 1024**3
        need(shutil.disk_usage(root.parent).free >= needed, '增量包暂存空间不足')
        root.mkdir(mode=0o700)
        return dict(directory=str(root), requiredFreeBytes=needed)
    if action == 'smart-test-stage':
        return stage(profile,payload,root,a)
    record = read(root/'staged.json')
    need(record['jobId'] == original and record['archive'] == archive and read(root/'manifest.json') == m
         and digest(root/'manifest.json') == archive['manifestSha256']
         and digest(root/'release.tar') == archive['sha256'], '原增量暂存包已改变')
    need(not (root/'restored.json').exists(), '原任务已恢复')
    a['verify_files'](root,m['files'])
    if action == 'smart-test-deploy':
        return deploy(profile,payload,a,root,record)
    if action == 'smart-test-restore':
        return restore(profile,payload,a,root,record)
    receipt = read(root/'deployment.json')
    need(receipt['status'] == 'succeeded' and receipt['archive'] == archive
         and receipt['jobId'] == original, '目标尚未成功部署')
    actual = verify_program(profile,a,m,record)
    need(actual == receipt['observation'], '验收前目标版本已变化')
    return dict(status='succeeded',observation=actual)
