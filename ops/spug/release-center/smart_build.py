"""Seal one independent test-only candidate. No legacy patch inventory mutations."""
import json
import os
from pathlib import Path
import re
import shutil
import tarfile

from executor import digest, require, stamp
from backend_patch_build import verify_java
from backend_patch_contract import RUNTIME_POLICY, validate_changes, validate_manifest
from build_artifact_guard import validate_source_contract, verify_backend_jar, validate_required_gxp_mode
from build_pipelines import run_build_pipelines
from build_processes import run_build_command
from build_resources import check_parallel_resources
from build_stages import measured_stage
from intruoyi_build import check_local_space, cleanup_sealed_build, install_frontend
from intruoyi_login import verify_login
from smart_agent import site_index, validate
from smart_maven import compile_backend


def selected_roles(plan):
    require(set(plan['targets']) == {'test'}, '智能增量仅允许测试服')
    front = [p for p in plan['changedFiles'] if p.startswith('IntRuoyiFronted/')]
    back = [p for p in plan['changedFiles'] if p not in front]
    if back:
        validate_changes(back)
    roles = {role for role, files in (('frontend', front), ('backend', back)) if files}
    require(roles == {'frontend':{'frontend'}, 'backend':{'backend'}, 'joint':{'frontend','backend'}}.get(plan['mode']),
            '智能增量计划与修改范围不一致')
    return roles


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True), encoding='utf-8')


def frontend_delta(dist, root, tag, plan):
    base = plan['releaseTag']
    meta = dict(releaseTag=base, baseReleaseTag=base, frontendPatchTag=tag, sourceCommit=plan['gitCommit'])
    info = dist/'release-info.json'
    require(dist.is_dir() and not dist.is_symlink() and not info.is_symlink(), '前端构建目录或元数据路径异常')
    write_json(info, meta)
    target = site_index(dist)
    with tarfile.open(root/'frontend.tar', 'x:', dereference=True) as archive:
        for path, checksum in sorted(target.items()):
            if plan['frontendIndex'].get(path) != checksum:
                archive.add(dist/path, arcname=path, recursive=False)
    return dict(metadata=meta, index=target)


def files(root, names):
    return [dict(name=n, sha256=digest(root/n)) for n in names]


def test_runtime(executor, plan):
    _, full = executor.manifest(plan['releaseTag'])
    image = full['images']['backend']
    actual = plan['origin']['components']['backend']
    require(full['releaseTag'] == plan['releaseTag'] and image['id'] == actual['imageId'],
            '完整包清单与测试服运行镜像不匹配')
    return dict(image=image['name'], imageId=actual['imageId'])


def backend_manifest(executor, job, plan, root, runtime):
    tag, base = job['releaseTag'], plan['releaseTag']
    proof = verify_backend_jar(root/'app.jar')
    job['backendArtifactContract'] = proof
    executor.step(job, 'smart-verify-backend-offline')
    job['backendJavaCompatibility'] = verify_java(executor, job, root/'app.jar', runtime)
    meta = dict(releaseTag=base, baseReleaseTag=base, backendPatchTag=tag,
                sourceCommit=plan['gitCommit'], backendJarSha256=proof['jarSha256'])
    write_json(root/'release-info.json', meta)
    baseline = dict(releaseTag=base, gitCommit=plan['baseGitCommit'], origins={'test':plan['origin']},
                    targets=plan['targets'])
    return validate_manifest(dict(
        applicationId='intruoyi', kind='backend-patch', releaseTag=tag, baseReleaseTag=base,
        baseGitCommit=plan['baseGitCommit'], gitCommit=plan['gitCommit'], databasePolicy=RUNTIME_POLICY,
        releaseSettings={'gxpAuditMode':'DEVELOPMENT_DISABLED'}, metadata=meta, baseline=baseline,
        changedFiles=[p for p in plan['changedFiles'] if p.startswith('IntRuoyiBackend/')],
        compatibilityReview=job['payload']['note'], files=files(root, ('app.jar','release-info.json'))))


def seal(root, tag, plan, parts):
    require(set(parts) == selected_roles(plan), '增量构建产物缺失')
    names = ['app.jar','release-info.json'] if 'backend' in parts else []
    if 'frontend' in parts:
        names.append('frontend.tar')
    manifest = dict(applicationId='intruoyi', kind='smart-test', releaseTag=tag, baseReleaseTag=plan['releaseTag'],
                    baseGitCommit=plan['baseGitCommit'], gitCommit=plan['gitCommit'], plan=plan,
                    files=files(root, names), **parts)
    validate(manifest)
    write_json(root/'manifest.json', manifest)
    with tarfile.open(root/'release.tar', 'x:', dereference=True) as archive:
        for name in ['manifest.json'] + names:
            archive.add(root/name, arcname=name, recursive=False)
    package = dict(releaseTag=tag, baseReleaseTag=plan['releaseTag'], gitCommit=plan['gitCommit'],
                   directory=str(root), manifestSha256=digest(root/'manifest.json'),
                   packageSha256=digest(root/'release.tar'), mode=plan['mode'], stage='built',
                   deployments={}, accepted={})
    if 'backend' in parts:
        package.update(jarSha256=digest(root/'app.jar'), backendCacheSha256=digest(root/'maven-cache.json'))
    return package


def verify_sealed(package):
    root = Path(package['directory'])
    require(digest(root/'manifest.json') == package['manifestSha256'] and
            digest(root/'release.tar') == package['packageSha256'], '增量原包或清单已变更')
    manifest = json.loads((root/'manifest.json').read_text('utf-8'))
    validate(manifest)
    require(all(manifest[k] == package[k] for k in ('gitCommit','releaseTag','baseReleaseTag')), '原包身份冲突')
    for member in manifest['files']:
        require(digest(root/member['name']) == member['sha256'], '增量构建文件摘要不一致')
    return manifest


def publish_original(executor, job, package):
    from smart_nas import publish_nas
    manifest = verify_sealed(package)
    require(job['releaseTag'] == package['releaseTag'] and job['payload']['commit'] == package['gitCommit'],
            '原构建任务身份不一致')
    cleanup_sealed_build(executor, job)
    executor.step(job, 'smart-publish-original-to-nas')
    require(executor.c.get('nasPath'), '未配置 NAS 包存储')
    package['nasDirectory'] = publish_nas(Path(package['directory']), manifest,
        str(Path(executor.c['nasPath'])/'smart-patches'), executor.c.get('nasCredentialsFile'))
    executor.save()
    return package


def backend_preflight(executor, job, plan):
    c = executor.c
    require(c.get('gxpConfigurationSourceUrl'), '缺少本地 GxP 配置来源')
    runtime = test_runtime(executor, plan)
    evidence = verify_login(c, c['gxpConfigurationSourceUrl'],
        executor.root/'technical-evidence'/job['id']/'source-configuration',
        dict(jobId=job['id'], gitCommit=plan['gitCommit']), read_gxp_mode=True)
    validate_required_gxp_mode(c, evidence['gxpAuditMode'])
    require(evidence['gxpAuditMode'] == plan['origin']['gxpAuditMode'] == 'DEVELOPMENT_DISABLED',
            '本地和测试服 GxP 必须均已关闭')
    job['gxpConfigurationEvidence'] = evidence
    return runtime


def compile_roles(executor, job, plan, root, worktree, roles):
    resources = check_parallel_resources(executor, job) if len(roles) == 2 else {}
    pipelines = {}
    if 'backend' in roles:
        pipelines['backend'] = [('smart-compile-backend', lambda: compile_backend(
            executor, job, plan, root, worktree/'IntRuoyiBackend', resources.get('backendEnv')))]
    if 'frontend' in roles:
        frontend = worktree/'IntRuoyiFronted'
        pnpm = shutil.which('pnpm.cmd' if os.name == 'nt' else 'pnpm')
        require(pnpm, '未找到 pnpm')
        env = dict(resources.get('frontendEnv') or dict(os.environ, NODE_OPTIONS='--max-old-space-size=8192'),
                   VITE_BASE_URL='', VITE_BASE_PATH='/', VITE_OUT_DIR='dist-intruoyi-test')
        pipelines['frontend'] = [
            ('smart-install-frontend', lambda: install_frontend(executor, job, pnpm, frontend, env=env)),
            ('smart-compile-frontend', lambda: run_build_command(executor,
                ['node','node_modules/vite/bin/vite.js','build','--mode','prod'], cwd=frontend, env=env, timeout=2700))]
    if len(roles) == 2:
        run_build_pipelines(executor, job, pipelines)
    else:
        for name, action in next(iter(pipelines.values())):
            executor.step(job, name)
            with measured_stage(executor, job, name):
                action()


def build(executor, job, plan):
    roles = selected_roles(plan)
    commit = plan['gitCommit']
    require(re.fullmatch('[a-f0-9]{40}', commit) and job['payload']['commit'] == commit, '增量源码提交不一致')
    job['sourceContract'] = validate_source_contract(executor, commit)
    job['localBuildStorage'] = check_local_space(executor)
    require(executor.c.get('nasPath'), '未配置 NAS 包存储')
    if 'backend' in roles:
        runtime = backend_preflight(executor, job, plan)
    tag = stamp()
    require(tag > plan['releaseTag'] and not any(j.get('releaseTag') == tag for j in executor.state['jobs']),
            '增量版本冲突，请核对时钟与任务记录')
    root = executor.root/'smart-patches'/tag
    root.mkdir(parents=True, exist_ok=False)
    worktree = Path(executor.c['buildWorktreeRoot'])/tag
    worktree.parent.mkdir(parents=True, exist_ok=True)
    require(not worktree.exists() and not worktree.is_symlink(), '增量工作路径已存在')
    job.update(releaseTag=tag, buildDirectory=str(root), buildWorktree=str(worktree))
    executor.step(job, 'smart-freeze-source')
    executor.run(['git','-c','core.autocrlf=false','-C',executor.c['repo'],'worktree','add','--detach',
                  str(worktree),commit], timeout=900)

    def check_tree():
        git = ['git','-C',str(worktree)]
        require(executor.run(git+['rev-parse','HEAD']).decode().strip() == commit
                and not executor.run(git+['status','--porcelain']).strip(), '构建工作区或提交发生变化')

    check_tree()
    compile_roles(executor, job, plan, root, worktree, roles)
    check_tree()
    parts = {}
    if 'backend' in roles:
        parts['backend'] = backend_manifest(executor, job, plan, root, runtime)
    if 'frontend' in roles:
        executor.step(job, 'smart-compare-static-assets')
        candidate = frontend_delta(worktree/'IntRuoyiFronted/dist-intruoyi-test', root, tag, plan)
        changed = sum(plan['frontendIndex'].get(k) != v for k,v in candidate['index'].items())
        job['frontendDelta'] = dict(changed=changed, reused=len(candidate['index'])-changed,
                                    removed=len(set(plan['frontendIndex'])-set(candidate['index'])),
                                    bytes=(root/'frontend.tar').stat().st_size)
        parts['frontend'] = candidate
    executor.step(job, 'smart-seal')
    package = seal(root, tag, plan, parts)
    job['sealedPackage'] = package
    executor.save()
    return publish_original(executor, job, package)
