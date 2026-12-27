"""Opt-in actions for the test environment. No package enters the full release queue."""
import json
from pathlib import Path, PurePosixPath
import re
import secrets
import shlex
import subprocess
import threading

from executor import digest, require, stamp
from frontend_patch_baseline import target_binding
from intruoyi_release_contract import COMMIT_PATTERN, TAG_PATTERN
import production_recovery
import blue_green
import online_backup_preflight as backup_check
import online_replica
import online_acquisition
import online_review
import online_data
import isolated_app
import live_pair
import online
from smart_plan import fetch_tip, source_delta

PREFIX = 'smart-test-'
FIELDS = {
    'analyze': set(),
    'build': {'planId', 'commit', 'note'},
    'retry-upload': {'originalJobId', 'note'},
    'deploy': {'releaseTag', 'confirmation', 'note'},
    'accept': {'releaseTag', 'note'},
    'restore': {'releaseTag', 'originalJobId', 'confirmation', 'note'},
}


def validate_request(op, payload):
    require(op in FIELDS and set(payload) == FIELDS[op] | {'applicationId','target','requestId'}
            and all(isinstance(v, str) for v in payload.values()), '增量操作或参数不正确')
    require(payload['applicationId'] == 'intruoyi' and payload['target'] == 'test', '仅限 IntRuoyi 测试服')
    require(re.fullmatch('[a-zA-Z0-9-]{8,80}', payload['requestId']), '请提供唯一请求编号')
    for name in ('originalJobId', 'planId'):
        if name in payload:
            require(re.fullmatch('JOB-[a-f0-9]{10}', payload[name]), '任务编号不正确')
    if 'commit' in payload:
        require(COMMIT_PATTERN.fullmatch(payload['commit']), '必须使用完整提交')
    if 'releaseTag' in payload:
        require(TAG_PATTERN.fullmatch(payload['releaseTag']), '版本号无效')
    if 'confirmation' in payload:
        require(payload['confirmation'] == 'TEST', '请确认目标为 TEST')
    if 'note' in payload:
        require(5 <= len(payload['note'].strip()) <= 2000, '请填写 5 到 2000 字的真实评审或验收说明')


def one(rows, key, value):
    items = [item for item in rows if item.get(key) == value]
    require(len(items) == 1, '找不到唯一的增量包或任务')
    return items[0]


def smart_gate(state, op, payload):
    jobs = state['jobs']
    if op == 'analyze':
        return
    if op == 'build':
        latest = next((j for j in jobs if j['action'] == PREFIX+'analyze'), None)
        plans = state.get('smartPlans')
        require(plans and latest and latest['status'] == 'succeeded'
                and latest['id'] == plans[0]['id'] == payload['planId']
                and plans[0]['gitCommit'] == payload['commit']
                and plans[0]['mode'] in ('frontend','backend','joint'), '请先重新分析可增量发布的最新提交')
        return
    if op == 'retry-upload':
        old = one(jobs, 'id', payload['originalJobId'])
        require(old['action'] == PREFIX+'build' and old['status'] == 'failed' and old.get('sealedPackage')
                and old.get('target') == 'test' and not old.get('smartRetryBy'), '没有可重传的原始增量包')
        return
    tag = payload['releaseTag']
    pack = one(state.get('smartPatches', []), 'releaseTag', tag)
    owners = [j for j in jobs if j['action'] == PREFIX+'deploy' and j.get('target') == 'test'
              and j.get('releaseTag') == tag and j.get('effectsStarted') and not j.get('smartRestoredBy')]
    if op == 'deploy':
        require(not owners and pack['stage'] == 'built', '该包已经执行切换，请验收或恢复原任务')
        return
    require(len(owners) == 1, '缺少唯一的原增量部署任务')
    if op == 'restore':
        require(owners[0]['id'] == payload['originalJobId'] and owners[0]['status'] != 'running'
                and pack['stage'] != 'test-restored', '该增量部署无法恢复')
    else:
        require(pack['stage'] == 'test-deployed' and owners[0]['status'] == 'succeeded'
                and pack['deployments']['test']['jobId'] == owners[0]['id'], '尚未完成该增量包部署')


def plan_record(root, plan):
    folder = root/'smart-plans'
    folder.mkdir(exist_ok=True)
    path = folder/(plan['id']+'.json')
    with path.open('x', encoding='utf-8') as handle:
        json.dump(plan, handle, ensure_ascii=False)
    return dict({k:v for k,v in plan.items() if k not in ('origin','frontendIndex','targets')},
                planSha256=digest(path))


def load_plan(root, record):
    require(re.fullmatch('JOB-[a-f0-9]{10}',record['id']), '计划编号不正确')
    path = root/'smart-plans'/(record['id']+'.json')
    require(not path.is_symlink() and digest(path) == record['planSha256'], '计划文件已被修改')
    plan = json.loads(path.read_text('utf-8'))
    require(all(plan.get(k) == v for k,v in record.items() if k != 'planSha256'), '计划摘要不符')
    return plan


def live_match(plan, observed):
    require(all(observed[key] == plan[key] for key in ('origin','frontendIndex')),
            '测试服程序、配置、数据库结构或静态资源已变化，请重新分析')


def smart_view(view):
    # snapshot() supplies a detached JSON copy. Keep asset inventories on disk.
    view['application']['capabilities']['smartTest'] = True
    view['application']['capabilities']['blueGreen'] = True
    view['application']['capabilities']['backupPreflight'] = True
    view['application']['capabilities']['archiveReplica'] = True
    view['application']['capabilities']['onlineAcquisition'] = True
    view['application']['capabilities']['onlineReview'] = True
    view['application']['capabilities']['onlineData'] = True
    view['application']['capabilities']['isolatedApp'] = True
    view['application']['capabilities']['onlineDrain'] = True
    view['application']['capabilities']['onlineWindow'] = True
    view['application']['capabilities']['livePair'] = True
    view['online'] = online.view(view)
    view['application']['capabilities']['online'] = True
    view['livePair'] = live_pair.latest(view)
    view.setdefault('smartPlans', [])
    for p in view.setdefault('smartPatches', []):
        p.pop('directory', None)
        p.pop('nasDirectory', None)
    for job in view['jobs']:
        if job['action']==online_replica.ACTION:
            job['canResumeArchive']=bool(online_replica.resumable(job))
        if job['action'].startswith(PREFIX) and job.pop('sealedPackage', None):
            job['smartSealed'] = True
    return view


def test_profile(executor):
    profile = executor.runtime.profile('test')
    require(profile.get('environment') == 'test', '测试服登记身份不正确')
    return profile


def validate_registered(registered, origin):
    require(registered.get('baselineStatus') == 'registered' and registered.get('maintenance') is False
            and not any(registered.get(k) for k in ('maintenanceUnknown','recoveryPending','runtimeOpeningPending'))
            and not any(registered.get('readOnly', {}).values()), '请核对并登记测试服实际版本和开放状态')
    for key in ('releaseTag','backendPatchTag','frontendPatchTag','schemaSha256','backendJarSha256','databaseIdentity'):
        require(registered.get(key) == origin.get(key), '已登记测试服与实际版本存在差异 · '+key)
    for role in ('frontend','backend'):
        require(registered['images'][role] == origin['components'][role]['imageId'], '登记镜像与实际程序不符')


def source_plan(config, run, origin, remote):
    def git(*args):
        return run(['git', '--no-replace-objects', '-C', config['repo'], *args]).decode('utf-8').rstrip('\r\n')
    return source_delta(git, origin['frontendMetadata'].get('sourceCommit'),
                        origin['backendMetadata'].get('sourceCommit'), remote)


def recheck_source(config, run, plan):
    remote = fetch_tip(config, run)
    require(remote == plan.get('remoteGitCommit'), '远端 int_main 已变化，请重新分析')
    current = source_plan(config, run, plan['origin'], remote)
    require(all(plan.get(k) == v for k, v in current.items()), 'int_main 来源或变更范围已变化，请重新分析')


def analyze(executor, job):
    profile = test_profile(executor)
    executor.step(job, 'smart-fetch-int-main')
    remote = fetch_tip(executor.c, executor.run)
    executor.step(job, 'smart-read-test')
    observed = executor.smart_call('observe')
    origin = observed['origin']
    registered = executor.state['environments'].get('test', {})
    validate_registered(registered,origin)
    delta = source_plan(executor.c, executor.run, origin, remote)
    plan = dict(delta, **observed, id=job['id'], createdAt=stamp(), releaseTag=origin['releaseTag'],
                targets={'test':target_binding(profile)})
    record = plan_record(executor.root, plan)
    with executor.lock:
        executor.state['smartPlans'] = [record] + executor.state.get('smartPlans', [])[:9]
        job['result'] = dict(planId=plan['id'], mode=plan['mode'], gitCommit=plan['gitCommit'], remoteGitCommit=remote)
        executor.save()


def register_package(executor, package):
    from smart_build import verify_sealed
    verify_sealed(package)
    rows = executor.state.setdefault('smartPatches', [])
    require(not any(p['releaseTag'] == package['releaseTag'] for p in rows), '增量版本编号重复')
    rows.insert(0, package)


def build_selected(executor, job):
    from smart_build import build
    plan = load_plan(executor.root, executor.state['smartPlans'][0])
    executor.step(job, 'smart-recheck-plan')
    recheck_source(executor.c, executor.run, plan)
    require(target_binding(test_profile(executor)) == plan['targets']['test'], '测试服登记已变化')
    live_match(plan, executor.smart_call('observe'))
    package = build(executor, job, plan)
    register_package(executor, package)


def transfer(executor, job, package, args):
    profile = test_profile(executor)
    expected = PurePosixPath(profile['stagingRoot'])/'smart-patches'/package['releaseTag']/job['id']
    executor.step(job, 'smart-transfer')
    prepared = executor.smart_call('prepare', **args)
    require(expected.is_absolute() and prepared['directory'] == str(expected), '增量包上传目录不符')
    ssh = ['ssh', *executor.runtime.ssh_options(), 'root@'+profile['host']]
    with (Path(package['directory'])/'release.tar').open('rb') as stream:
        result = subprocess.run(ssh+['umask 077; set -C; cat > '+shlex.quote(str(expected/'release.tar'))],
                                stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900)
    require(result.returncode == 0, '传输失败，尚未切换程序')
    executor.step(job, 'smart-verify-and-stage')
    require(executor.smart_call('stage', **args).get('staged') is True, '远端增量包校验未完成')


def record_test(executor, actual):
    from intruoyi_executor import validate_origin
    current = validate_origin(executor.runtime.observe('test'))
    for key in ('releaseTag','frontendPatchTag','backendPatchTag','backendJarSha256','schemaSha256'):
        require(current.get(key) == actual.get(key), '切换后完整运行观察与增量观察不一致 · '+key)
    for role in ('frontend','backend','database'):
        require(current['components'][role]['containerId'] == actual['components'][role]['containerId'],
                '实际容器身份不一致')
    require(current.get('maintenance') is False and not current.get('runtimeOpeningPending'), '测试服尚未开放')
    with executor.lock:
        executor.state['environments']['test'] = dict(current, baselineStatus='registered',
                                                      maintenanceUnknown=False, observedAt=stamp())
        # Separate legacy snapshots may describe an older patch. They must be re-read before use.
        for key in ('frontendPatchEnvironments', 'backendPatchEnvironments'):
            executor.state.get(key, {}).pop('test', None)
        executor.save()


def run_package(executor, job, op):
    from smart_build import verify_sealed
    from intruoyi_login import verify_login
    payload = job['payload']
    pack = one(executor.state['smartPatches'], 'releaseTag', job['releaseTag'])
    manifest = verify_sealed(pack)
    profile = test_profile(executor)
    plan = manifest['plan']
    require(target_binding(profile) == plan['targets']['test'], '测试服目标已改变')
    archive = dict(sha256=pack['packageSha256'],manifestSha256=pack['manifestSha256'],
                   bytes=(Path(pack['directory'])/'release.tar').stat().st_size)
    args = dict(manifest=manifest,archive=archive)
    if op == 'deploy':
        live_match(plan, executor.smart_call('observe'))
        transfer(executor, job, pack, args)
        executor.step(job, 'smart-switch-programs', effects=True)
        result = executor.smart_call('deploy', **args)
    elif op == 'restore':
        old = one(executor.state['jobs'],'id',payload['originalJobId'])
        executor.step(job, 'smart-restore-programs', effects=True)
        result = executor.smart_call('restore', originalJobId=old['id'], **args)
    else:
        executor.step(job, 'smart-verify-programs')
        result = executor.smart_call('verify', originalJobId=pack['deployments']['test']['jobId'], **args)
    require(result.get('status') == 'succeeded', '远端未完成增量操作')
    record_test(executor, result['observation'])
    if op == 'deploy':
        pack['deployments']['test'] = dict(jobId=job['id'], status='succeeded')
        pack['stage'] = 'test-deployed'
    elif op == 'restore':
        old['smartRestoredBy'] = job['id']
        if old['status'] in ('failed','interrupted'):
            old['resolution'] = dict(decision='smart-program-restored',jobId=job['id'],time=stamp())
        pack['deployments']['test'] = dict(jobId=old['id'], status='restored')
        pack['stage'] = 'test-restored'
        pack['accepted'].pop('test', None)
    else:
        executor.step(job, 'smart-verify-real-login')
        binding = dict(env='test',jobId=job['id'],releaseTag=pack['releaseTag'],packageSha256=pack['packageSha256'])
        evidence = verify_login(executor.c,profile['entryUrl'],executor.root/'technical-evidence'/job['id']/'test',binding)
        require(evidence.get('status') == 'passed' and evidence.get('authenticated') is True
                and evidence.get('binding') == binding, '真实登录凭证与本次验收不符')
        job['loginEvidence'] = evidence
        pack['accepted']['test'] = dict(jobId=job['id'],actor=job['actor'],note=payload['note'],time=stamp())
        pack['stage'] = 'tested'
    job['result'] = dict(stage=pack['stage'], mode=plan['mode'], baseReleaseTag=pack['baseReleaseTag'])


class SmartTestMixin:
    def proven_test_resume(self, failed, owner, full, manifest, deployment, current):
        from intruoyi_runtime import package_identity
        if owner.get('action') != 'resolve-task' or owner.get('payload', {}).get('decision') != 'retry':
            return False
        root = deployment.get('originalDeploymentJobId')
        original = next((j for j in self.state['jobs'] if j['id'] == root), None)
        result = owner.get('result', {})
        if not (root and original and original.get('action') == 'publish-test'
                and original.get('target') == 'test' and original.get('effectsStarted')
                and original.get('status') in ('failed', 'interrupted')
                and original.get('releaseTag') == full['releaseTag']
                and failed['finishedAt'] < original.get('createdAt', '') <= owner.get('createdAt', '')
                and owner.get('originalDeploymentJobId') == result.get('originalDeploymentJobId') == root):
            return False
        resolution = original.get('resolution') or {}
        receipt = result.get('resumeReceipt') or {}
        return (resolution.get('decision') == 'retry' and resolution.get('jobId') == owner['id']
                and resolution.get('originalDeploymentJobId') == receipt.get('originalJobId') == root
                and resolution.get('resumeReceipt') == receipt and receipt.get('status') == 'completed'
                and receipt.get('phase') == 'complete' and receipt.get('completedByJobId') == owner['id']
                and receipt.get('releaseTag') == full['releaseTag']
                and receipt.get('packageIdentity') == package_identity(manifest)
                and receipt.get('packageSha256') == full['packageSha256']
                and receipt.get('manifestSha256') == full['manifestSha256']
                and current.get('images', {}).get('frontend') == manifest['images']['frontend']['id']
                and full['outcomes']['test'].get('technical', {}).get('jobId') == owner['id'])

    def smart_failure_blocks(self, job):
        """A newer, verified full TEST supersedes an old failed publish even before promotion."""
        if not self.frontend_failure_blocks(job, 'test'):
            return False
        current = self.state['environments'].get('test', {})
        tag = current.get('releaseTag')
        if (job.get('action') != 'publish-test' or job.get('status') != 'failed'
                or not tag or not job.get('releaseTag') or tag <= job['releaseTag']
                or not job.get('finishedAt') or current.get('baselineStatus') != 'registered'
                or current.get('maintenance') is not False or current.get('maintenanceUnknown')
                or current.get('recoveryPending') or current.get('runtimeOpeningPending')
                or any(current.get('readOnly', {}).values())):
            return True
        full, manifest = self.manifest(tag)
        deployment = full.get('outcomes', {}).get('test', {}).get('deployment', {})
        owner = next((j for j in self.state['jobs'] if j['id'] == deployment.get('jobId')), None)
        return not (deployment.get('status') == 'succeeded' and owner and owner.get('status') == 'succeeded'
                    and owner.get('target') == 'test'
                    and (owner.get('action') == 'publish-test' or
                         self.proven_test_resume(job, owner, full, manifest, deployment, current))
                    and owner.get('releaseTag') == tag == manifest.get('releaseTag')
                    and owner.get('createdAt', '') > job['finishedAt']
                    and current.get('images', {}).get('backend') == manifest['images']['backend']['id']
                    and self.technical_passed(full, 'test'))

    def snapshot(self):
        return smart_view(super().snapshot())

    def smart_call(self, action, **arguments):
        return self.runtime.call('test', PREFIX+action, target='test', **arguments)

    def smart_active_tags(self):
        current = self.state.get('environments', {}).get('test', {})
        active = {current.get('frontendPatchTag'), current.get('backendPatchTag')}
        return {p['releaseTag'] for p in self.state.get('smartPatches', []) if p['releaseTag'] in active}

    def smart_commit(self, tag):
        # A full build needs ancestry only. Never allow a legacy deployment/approval
        # action to resolve a smart package through its own package lookup.
        from smart_agent import validate
        p = one(self.state['smartPatches'], 'releaseTag', tag)
        path = Path(p['directory'])/'manifest.json'
        require(digest(path) == p['manifestSha256'], '增量清单摘要不符')
        manifest = json.loads(path.read_text('utf-8'))
        validate(manifest)
        require(manifest['releaseTag'] == tag and manifest['gitCommit'] == p['gitCommit'], '增量版本身份不符')
        return manifest['gitCommit']

    def full_build_backend_commit(self, tag):
        if tag in self.smart_active_tags():
            return self.smart_commit(tag)
        return super().full_build_backend_commit(tag)

    def submit(self, action, payload, actor):
        drain = action in (online.DRAIN,online.STORAGE)
        hot = drain or action in (online.PREPARE,online.SWITCH,online.CANCEL)
        pending = self.state.get('environments',{}).get('test',{}).get('onlineState') or {}
        if 'online' in payload or hot:
            require(actor!='runtime-control-service' and self.c['applicationId']=='intruoyi'
                    and (hot or action=='publish-test'),'仅允许 Spug 测试服在线操作')
            live_pair.check_profile(test_profile(self))
            if not hot:
                with self.lock:
                    online.admit(self.state,action,payload)
        elif pending:
            require(action!=live_pair.SWITCH and 'blueGreen' not in payload,'在线入口已接管，请使用在线切换')
            if pending.get('ready'):
                require(action not in ('publish-test','register-targets','abandon-release','clean-artifacts')
                        and not action.startswith(PREFIX) and not payload.get('prepareTest')
                        and not (action.startswith(('backend-patch-','frontend-patch-')) and payload.get('target')=='test'),
                        '请先释放测试服备用实例')
        switch = action == live_pair.SWITCH
        drill = action == blue_green.ACTION
        replica = action == online_replica.ACTION
        data = action in (online_data.PREVIEW,online_data.RESTORE)
        app = action in isolated_app.ACTIONS
        acquire = app or data or action in (online_acquisition.ACTION,online_review.ACTION)
        preflight = action == backup_check.ACTION
        if 'blueGreen' in payload or switch:
            require(actor != 'runtime-control-service' and self.c['applicationId']=='intruoyi'
                    and (switch or action=='publish-test'), '仅允许 Spug 测试服蓝绿操作')
            live_pair.check_profile(test_profile(self))
            live_pair.validate(payload,switch)
        if not (drill or preflight or replica or acquire or switch or hot) and not action.startswith(PREFIX):
            if self.state.get('smartPatches') and action in ('build-release','mark-tested','verify-test'):
                active = self.smart_active_tags()
                if active:
                    require(action == 'build-release', '测试服正在运行智能增量版本，不能登记原完整包验收')
                    current = self.state['environments']['test']
                    for tag in active - {current.get('backendPatchTag')}:
                        self.run(['git','-C',self.c['repo'],'merge-base','--is-ancestor',
                                  self.smart_commit(tag), payload.get('commit','')])
            return super().submit(action, payload, actor)
        op = action if drill or preflight or replica or acquire or switch or hot else action[len(PREFIX):]
        if preflight or replica or acquire:
            if preflight:
                backup_check.validate_request(payload)
            for role in ('test', 'backup'):
                backup_check.validate_target(role, self.runtime.profile(role))
        elif drill:
            blue_green.validate_request(payload)
            blue_green.check_target(test_profile(self))
        elif not (switch or hot):
            validate_request(op, payload)
        require(actor != 'runtime-control-service' and self.c['applicationId'] == 'intruoyi', '仅限 Spug 页面操作')
        with self.lock:
            self.ensure_persistence()
            for old in self.state['jobs']:
                if old.get('requestId') == payload['requestId']:
                    require(old['action'] == action and old['payload'] == payload, '请求编号已绑定另一操作')
                    return old
            require(not getattr(self,'draining',False) and not getattr(self,'cleanup_active',False),
                    '执行器正在停止或清理')
            require(not production_recovery.active(self.state), 'PRODUCTION_RECOVERY_IN_PROGRESS')
            self.check_test_preparation_admission(action,payload)
            if drain:
                from blue_green import baseline
                env = self.state['environments']['test']
                online.validate_drain(payload, env['releaseTag'],action,self.state['jobs'])
                blue_green.baseline(env, payload['releaseTag'])
            elif hot:
                online.admit(self.state,action,payload)
            if switch:
                target, owner = live_pair.switch_binding(self.state,payload)
            previous = None
            if app:
                isolated_app.validate(action,payload,self.state['environments']['test']['releaseTag'],self.state['jobs'])
            elif data:
                online_data.validate(action,payload,self.state['environments']['test']['releaseTag'],self.state['jobs'])
            elif action == online_review.ACTION:
                online_review.validate(payload,self.state['environments']['test']['releaseTag'],self.state['jobs'])
            elif acquire:
                online_acquisition.validate(payload,self.state['environments']['test']['releaseTag'],self.state['jobs'])
            if replica:
                previous=online_replica.validate(payload,self.state['environments']['test']['releaseTag'],self.state['jobs'])
            for row in self.state['jobs']:
                if previous and row['action']==online_replica.ACTION and row.get('releaseTag')==payload['releaseTag']:
                    continue
                if op == 'restore' and row['id'] == payload['originalJobId'] and row['status'] != 'running':
                    continue
                require(row['status'] != 'running' and not (row['status']=='interrupted' and not row.get('resolution')),
                        '已有执行中或待核对的任务')
                if switch and target == payload['previousTag'] and (row is owner or
                        (row['id']==payload['revision'] and row.get('activatedTag')==payload['sourceTag'])):
                    continue
                if app and isolated_app.recovery_owner(op,row,payload):
                    continue
                require(not self.smart_failure_blocks(row), '请先核对或恢复测试服失败任务')
            if drill or preflight or replica or acquire:
                blue_green.baseline(self.state['environments']['test'], payload['releaseTag'])
            elif not (switch or hot):
                smart_gate(self.state,op,payload)
            job = dict(id='JOB-'+secrets.token_hex(5), action=action, requestId=payload['requestId'],
                       payload=payload, actor=actor, releaseTag=payload.get('releaseTag'), target='test',
                       status='running', createdAt=stamp(), logs=[])
            self.state['jobs'].insert(0,job)
            self.save()
            self.worker = threading.Thread(target=self.smart_job,args=(job,op),daemon=True)
            self.worker.start()
            return job

    def smart_job(self, job, op):
        tracker = None
        self.runtime.operation_context.binding = (job,self.save)
        try:
            if getattr(self,'track_local_processes',False):
                from local_processes import Tracker
                tracker = Tracker(self,job)
            self.step(job,job['action'])
            if op in (online.DRAIN,online.STORAGE):
                online.drain_job(self,job)
            elif op in (online.PREPARE,online.SWITCH,online.CANCEL):
                online.run(self,job)
            elif op == live_pair.SWITCH:
                live_pair.switch_job(self,job)
            elif op == blue_green.ACTION:
                blue_green.run_job(self, job)
            elif op in isolated_app.ACTIONS:
                isolated_app.run_job(self,job)
            elif op in (online_data.PREVIEW,online_data.RESTORE):
                online_data.run_job(self,job)
            elif op == online_review.ACTION:
                online_review.run_job(self,job)
            elif op == online_acquisition.ACTION:
                online_acquisition.run_job(self,job)
            elif op == online_replica.ACTION:
                online_replica.run_job(self,job)
            elif op == backup_check.ACTION:
                backup_check.run_job(self, job)
            elif op == 'analyze':
                analyze(self,job)
            elif op == 'build':
                build_selected(self,job)
            elif op == 'retry-upload':
                from smart_build import publish_original
                old = one(self.state['jobs'],'id',job['payload']['originalJobId'])
                job['releaseTag'] = old['releaseTag']
                register_package(self,publish_original(self,old,old['sealedPackage']))
                old['smartRetryBy'] = job['id']
            else:
                run_package(self,job,op)
            status = 'succeeded'
        except Exception as error:
            message = str(error) or type(error).__name__
            if getattr(self,'password',None):
                message = message.replace(self.password,'[REDACTED]')
            job['error'] = message
            status = 'interrupted' if getattr(error,'remoteStatusUnknown',False) else 'failed'
        finally:
            self.runtime.operation_context.binding = None
            if tracker:
                tracker.close()
        with self.lock:
            if status=='succeeded' and op in (isolated_app.REBUILD,isolated_app.RESUME,isolated_app.RETRY):
                for failed in self.state['jobs']:
                    if isolated_app.recovery_owner(op,failed,job['payload']):
                        failed['resolution']=dict(decision='retry',jobId=job['id'],actor=job['actor'],time=stamp())
            if status=='succeeded' and op==online_replica.ACTION and job['payload'].get('originalJobId'):
                link=job['payload']['originalJobId']
                while link:
                    prior=next(r for r in self.state['jobs'] if r['id']==link)
                    prior['resolution']=dict(decision='retry',jobId=job['id'],actor=job['actor'],time=stamp())
                    link=prior.get('payload',{}).get('originalJobId')
            job.update(status=status,finishedAt=stamp())
            label = '测试服蓝绿切换' if op == live_pair.SWITCH else (
                '测试服蓝绿演练' if op == blue_green.ACTION else '测试服增量操作')
            if op in (online.PREPARE,online.SWITCH,online.CANCEL):
                label='测试服在线蓝绿'
            if op in (online_data.PREVIEW,online_data.RESTORE):
                label='测试服隔离数据'+('预览' if op==online_data.PREVIEW else '恢复')
            if op in isolated_app.ACTIONS:
                label='测试服隔离应用演练'
            if op == online_review.ACTION:
                label='测试服封存与恢复材料核对（只读）'
            if op == online_acquisition.ACTION:
                label='测试服全量采集（未封存，不可恢复）'
            if op == online_replica.ACTION:
                label='测试服受保护归档副本（未生成完整恢复点）'
            if op == backup_check.ACTION:
                label='测试服备份条件检查（只读，未生成恢复点）'
            if op == online.DRAIN:
                label='测试服应用限写演练（未生成恢复点）'
            if op == online.STORAGE:
                label='测试服联合限写演练（未生成恢复点）'
            self.log(job, label + ('完成' if status == 'succeeded' else '未完成 · '+job['error']))
