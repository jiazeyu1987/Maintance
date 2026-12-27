"""Reuse only application artifacts from the exact tested program.

An initial build runs a clean reactor. Subsequent compatible patches seed an
isolated Maven repository using that program's nested JARs and the matching
flattened POMs. The checkout and its class directories are always fresh.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile

from executor import digest, require
from build_processes import run_build_command


def changed_modules(changes):
    modules = set()
    for name in changes:
        if name.startswith('IntRuoyiBackend/'):
            module, src, _ = name[len('IntRuoyiBackend/'):].partition('/src/')
            require(src and re.fullmatch(r'(?:yudao-[\w-]+/)*yudao-[\w-]+', module), '无法识别后端模块')
            modules.add(module)
    require(modules, '没有后端模块')
    return modules


def module_selection(changes, warm):
    if not warm:
        return ['-pl','yudao-server','-am']
    # Maven resolves the full downstream closure, including annotation processors'
    # consumers in the reactor. Repackage the server even when only libraries change.
    return ['-pl',','.join(sorted(changed_modules(changes) | {'yudao-server'})),'-amd']


def libraries(jar):
    result = {}
    with zipfile.ZipFile(jar) as archive:
        for item in archive.infolist():
            if item.filename.startswith('BOOT-INF/lib/') and item.filename.endswith('.jar'):
                name = item.filename[len('BOOT-INF/lib/'):]
                require('/' not in name and name not in result, '嵌套依赖名称冲突')
                result[name] = hashlib.sha256(archive.read(item)).hexdigest()
    require(result, '没有嵌套依赖')
    return result


def check_libraries(jar, before, rebuilt):
    current = libraries(jar)
    require(set(current) == set(before) and current == {**before, **rebuilt},
            '增量构建与已核准依赖或新编译模块不一致，请使用完整发布')


def coordinate(pom):
    project = ET.fromstring(pom)
    group, artifact, version = (project.findtext('{*}'+key, '') for key in ('groupId','artifactId','version'))
    require(group == 'cn.iocoder.boot' and re.fullmatch(r'yudao-[\w-]+',artifact)
            and re.fullmatch(r'\d[\w.-]*',version), '项目 Maven 坐标不受支持')
    return artifact, version


def baseline(executor, plan):
    actual = plan['origin']
    tag = actual.get('backendPatchTag')
    if not tag:
        return None
    matches = [p for p in executor.state.get('smartPatches', []) if p['releaseTag'] == tag]
    if not matches:  # A legacy JAR has no authenticated module cache.
        return None
    require(len(matches) == 1, '后端增量基线不唯一')
    package = matches[0]
    folder = executor.root/'smart-patches'/tag
    require(Path(package['directory']) == folder and package['gitCommit'] == actual['backendMetadata']['sourceCommit']
            and digest(folder/'maven-cache.json') == package['backendCacheSha256']
            and digest(folder/'app.jar') == package['jarSha256'] == actual['backendJarSha256'],
            '后端模块缓存与实际运行程序不一致')
    return folder


def seed_repository(repository, prior):
    poms = json.loads((prior/'maven-cache.json').read_text('utf-8'))
    libs = libraries(prior/'app.jar')
    require(poms and all(name in poms for name in libs if name.startswith('yudao-')), '模块缓存不完整')
    with zipfile.ZipFile(prior/'app.jar') as jar:
        for name, entry in poms.items():
            pom = entry['pom']
            artifact, version = coordinate(pom)
            require(name == f'{artifact}-{version}.jar', '缓存坐标与文件不符')
            target = repository/'cn/iocoder/boot'/artifact/version
            target.mkdir(parents=True, exist_ok=False)
            if name in libs:
                require('auxiliary' not in entry, '运行模块不得由辅助制品替换')
                data = jar.read('BOOT-INF/lib/'+name)
            else:
                data = base64.b64decode(entry['auxiliary'], validate=True)
            (target/name).write_bytes(data)
            (target/(name[:-4]+'.pom')).write_text(pom, encoding='utf-8')
    return libs, poms


def collect_modules(backend, changes, jar, poms):
    """Only outputs built by this clean reactor may replace baseline libraries."""
    current = libraries(jar)
    rebuilt = {}
    compiled = set()
    for pom_path in backend.rglob('.flattened-pom.xml'):
        module = pom_path.parent.relative_to(backend).as_posix()
        output = pom_path.parent/'target'
        if not output.is_dir() or module == 'yudao-server' or not any(output.glob('*.jar')):
            continue
        pom = pom_path.read_text('utf-8')
        artifact, version = coordinate(pom)
        name = f'{artifact}-{version}.jar'
        if name in current:
            require(name not in rebuilt and digest(output/name) == current[name], '后端模块和打包程序不一致')
            compiled.add(module)
            rebuilt[name] = current[name]
            poms[name] = dict(pom=pom)
        else:
            # Test-scope modules are required even with -DskipTests. Pin only
            # the reactor's own output in the local, digest-bound cache.
            data = (output/name).read_bytes()
            poms[name] = dict(pom=pom, auxiliary=base64.b64encode(data).decode('ascii'))
    require(changed_modules(changes) <= compiled | {'yudao-server'}, '变更的模块未被编译并装入运行程序')
    require(poms and all(name in poms for name in current if name.startswith('yudao-')), '后端模块缺少编译来源')
    return rebuilt


def compile_backend(executor, job, plan, root, backend, env):
    mvn = shutil.which('mvn.cmd' if os.name == 'nt' else 'mvn')
    require(mvn, '未找到 Maven')
    prior = baseline(executor, plan)
    changes = plan['changedFiles']
    selection = module_selection(changes, bool(prior))
    command = [mvn, '-B','-ntp','-f',str(backend/'pom.xml'),*selection,'-DskipTests']
    poms = {}
    with TemporaryDirectory(prefix='smart-maven-', dir=root) as tmp:
        if prior:
            before, poms = seed_repository(Path(tmp), prior)
            # Never install application snapshots into the developer's repository.
            # The read-only tail resolves external dependencies for this offline build.
            command += ['-o','-Dmaven.repo.local='+tmp, '-Dmaven.repo.local.tail='+str(Path.home()/'.m2/repository')]
        executor.log(job, 'Maven '+ ' '.join(selection) + ('，复用已校验模块' if prior else '，首次建立模块缓存'))
        run_build_command(executor, command+['clean','package'], cwd=backend, env=env, timeout=5400)
    jar = root/'app.jar'
    shutil.copyfile(backend/'yudao-server/target/yudao-server-exec.jar', jar)
    rebuilt = collect_modules(backend, changes, jar, poms)
    if prior:
        check_libraries(jar, before, rebuilt)
    (root/'maven-cache.json').write_text(json.dumps(poms, sort_keys=True), encoding='utf-8')
    with executor.lock:
        runtime = {k for k,v in poms.items() if 'auxiliary' not in v}
        job['smartMaven'] = dict(rebuilt=sorted(rebuilt), reused=sorted(runtime-set(rebuilt)))
        executor.save()
