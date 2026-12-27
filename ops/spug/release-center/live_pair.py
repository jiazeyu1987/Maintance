"""IntRuoyi TEST. Two retained program slots, a single writer and a shared database."""
import json
import re
from pathlib import Path
from urllib.parse import quote

from intruoyi_runtime import require, RuntimeBlocked, file_sha, gxp_release_mode

SWITCH = 'blue-green-switch'
ROLES = ('backend', 'frontend')
JOB = r'JOB-[0-9a-f]{10}'
TAG = r'20\d\d(-\d\d){5}'


def validate(data, switch):
    fields = {'applicationId','requestId','target','blueGreen','confirmation','releaseTag','previousTag'}
    if switch:
        fields.update(('deploymentId','sourceTag','revision'))
    require(set(data) == fields and data['blueGreen'] is True
            and all(isinstance(data[k], str) for k in fields - {'blueGreen'})
            and data['applicationId'] == 'intruoyi' and data['target'] == 'test'
            and re.fullmatch('[a-f0-9]{32}', data['requestId']), '只接受测试服蓝绿发布参数')
    old, new = data['previousTag'], data['releaseTag']
    require(re.fullmatch(TAG, old) and re.fullmatch(TAG, new) and old < new, '请核对不同的新旧版本')
    if switch:
        require(all(re.fullmatch(JOB,data[k]) for k in ('deploymentId','revision'))
                and data['sourceTag'] in (old,new), '演练任务或当前版本不符')
    target = old if data.get('sourceTag') == new else new
    require(data['confirmation'] == 'TEST ' + target, '必须明确确认目标版本')
    return target


def check_profile(profile):
    require(profile.get('environment') == 'test' and profile.get('host') == '172.30.30.58'
            and profile.get('url') == profile.get('entryUrl') == 'http://172.30.30.58:8081'
            and profile.get('writers') == [profile['backend']] and profile.get('writerInventoryConfirmed')
            and not profile.get('backupSourceBinding'), '需要 .58 测试服单写者配置')


def compatible(plan):
    require(plan.get('status') == 'passed' and isinstance(plan.get('items'),list)
            and all(i.get('action') in ('SKIP_ALREADY_APPLIED','SKIP_ENV_NOT_ALLOWED',
                                        'SKIP_SCOPE_EXCLUDED','SKIP_IMMUTABLE') for i in plan['items']),
            '蓝绿切换不支持需要执行数据库迁移的版本')


def slot(value):
    return dict({k:value[k] for k in ('releaseTag','images','schemaSha256','ledgerSha256','databaseIdentity')},
                ids={k:value['components'][k]['containerId'] for k in ROLES})


def check_observation(current, expected):
    require(all(current.get(k) == expected[k] and expected[k] for k in
                ('images','schemaSha256','ledgerSha256','databaseIdentity'))
            and current.get('releaseTag') in (None, expected['releaseTag'])
            and all(current['components'][k]['containerId'] == expected['ids'][k] for k in ROLES)
            and current.get('maintenance') is False and not any(current.get(k) for k in
                ('backendPatchTag','frontendPatchTag','runtimeOpeningPending','backupSourceBindingPending'))
            and current.get('readOnly') == dict(read_only=False,super_read_only=False),
            '程序、数据库、迁移记录或开放状态已改变，拒绝切换')


def check_slot(info, name, cid, image, running):
    require(info['Name'] == '/' + name and info['Id'] == cid and info['Image'] == image
            and info['State']['Running'] is running, '蓝绿容器归属、镜像或启停状态不符')


def latest(state):
    deploy = next((j for j in state['jobs'] if j['action']=='publish-test' and j.get('effectsStarted')),None)
    if not deploy or not deploy.get('pairProof') or deploy['status'] not in ('succeeded','failed'):
        return None
    new = deploy['releaseTag']
    old = deploy['payload']['previousTag']
    current = state['environments']['test']
    if current.get('releaseTag') not in (old,new) or current.get('maintenanceUnknown'):
        return None
    last = next((j for j in state['jobs'] if j['action']==SWITCH
                 and j['payload']['deploymentId']==deploy['id'] and j.get('activatedTag')),None)
    if current['releaseTag'] != (last['activatedTag'] if last else new):
        return None
    return dict(previousTag=old, releaseTag=new, deploymentId=deploy['id'],
                revision=(last or deploy)['id'])


def switch_binding(state, data):
    target = validate(data,True)
    pair = latest(state)
    require(pair and all(pair[k] == data[k] for k in pair)
            and state['environments']['test']['releaseTag'] == data['sourceTag'], '版本对已变化，请刷新页面')
    deployment = next(j for j in state['jobs'] if j['id']==data['deploymentId'])
    require(deployment['status']=='succeeded' or target==pair['previousTag'],
            '未通过验收的新版只允许回退')
    return target, deployment


def pre_publish(executor, job, manifest):
    from intruoyi_build import target_input_plan
    from blue_green import baseline
    profile = executor.runtime.profile('test')
    check_profile(profile)
    payload = job['payload']
    tag = validate(payload,False)
    origin = job['originState']
    previous = payload['previousTag']
    registered = baseline(executor.state['environments']['test'],previous)
    _, prior = executor.manifest(previous)
    require(origin['releaseTag']==previous and not origin.get('frontendPatchTag') and not origin.get('backendPatchTag')
            and tag == manifest['releaseTag'] and prior['gitCommit'] != manifest['gitCommit']
            and all(prior['images'][k]['id']==origin['images'][k]==registered[k]!=manifest['images'][k]['id']
                    for k in ROLES) and gxp_release_mode(prior)==gxp_release_mode(manifest),
            '要求两个不同的完整版本、对应的前后端镜像和相同的审计模式')
    compatible(target_input_plan(manifest['migrations'],origin['ledgerRecords'],'test'))


def switch_job(executor, job):
    from executor import stamp
    from intruoyi_executor import validate_origin
    from intruoyi_login import verify_login
    from blue_green import baseline
    profile = executor.runtime.profile('test')
    check_profile(profile)
    data = job['payload']
    target, owner = switch_binding(executor.state, data)
    registered = executor.state['environments']['test']
    baseline(registered,data['sourceTag'])
    blue, green = data['previousTag'],data['releaseTag']
    candidates = {}
    for tag in (blue,green):
        package, manifest = executor.manifest(tag)
        require(manifest['releaseTag']==tag, '版本与原清单不一致')
        candidates[tag] = dict(releaseTag=tag,images=manifest['images'],packageSha256=package['packageSha256'],
                               manifestSha256=package['manifestSha256'],gxpMode=gxp_release_mode(manifest))
    executor.step(job,'blue-green-switch-check')
    args = dict(proof=owner['pairProof'], deploymentId=owner['id'], candidates=candidates,
                source=data['sourceTag'], target=target, green=green, revision=data['revision'])
    require(executor.runtime.call('test','blue-green-check',**args).get('ready') is True,
            '蓝绿切换预检未通过')
    executor.step(job,'blue-green-switch-traffic',effects=True)
    try:
        result = executor.runtime.call('test',SWITCH,**args)
        current = validate_origin(result['observation'])
        require(current['releaseTag']==target and current['maintenance'] is False, '实际版本不符')
    except Exception:
        with executor.lock:
            registered['maintenanceUnknown']=True
            executor.save()
        raise
    with executor.lock:
        executor.state['environments']['test']=dict(current,baselineStatus='registered',
                                                   maintenanceUnknown=False,observedAt=stamp())
        job['activatedTag']=target
        job['result']=dict(fromTag=data['sourceTag'],toTag=target,metadata=result['metadata'],
                           backendHealth='UP',frontendHttp=200,databaseRestored=False)
        executor.save()
    executor.step(job,'blue-green-switch-login')
    binding=dict(jobId=job['id'],env='test',releaseTag=target,packageSha256=candidates[target]['packageSha256'])
    proof=verify_login(executor.c,profile['entryUrl'],executor.root/'technical-evidence'/job['id']/'test',binding)
    require(proof.get('authenticated') is True and proof.get('status')=='passed'
            and proof.get('binding')==binding,'切换后真实登录未通过')
    job['result']['login']='passed'


# The following functions run only on the registered server, inside operation_journal.
def config_hashes(containers):
    result={}
    for info in containers.values():
        for mount in info['Mounts']:
            path=Path(mount['Source'])
            require(mount['Type']=='bind' and path.is_file() and not path.is_symlink()
                    and mount['Destination'] in ('/etc/nginx/conf.d/default.conf',
                                                '/run/recovery/application-target.properties'),
                    '存在无法验证的应用挂载')
            result[str(path)]=file_sha(path)
    return result


def capture_original(original,old):
    for k in ROLES:
        require(original[k]['Id']==old['components'][k]['containerId']
                and original[k]['Image']==old['images'][k], '发布前快照身份不符')
    require(any(m['Destination']=='/etc/nginx/conf.d/default.conf' for m in original['frontend']['Mounts']),
            '需要已挂载的入口配置')
    return config_hashes(original)


def seal(api,profile,payload,result,mounts):
    check_profile(profile)
    tag=payload['manifest']['releaseTag']
    root=api['directory'](profile,tag)
    original=json.loads((root/'application-before-stop.private.json').read_text())
    old=payload['manifest']['baselines']['test']
    new={k:api['remote'].inspect(profile[k]) for k in ROLES}
    require(mounts==capture_original(original,old)==config_hashes(new)
            and all(old[k]==result[k] for k in ('schemaSha256','ledgerSha256','databaseIdentity')),
            '新旧程序挂载或数据库不兼容')
    path=root/'blue-green.private.json'
    api['private_json'](path,dict(deploymentId=payload['workflowJobId'],mounts=mounts,
        containers={old['releaseTag']:original,tag:new},slots={old['releaseTag']:slot(old),tag:slot(result)}))
    return file_sha(path)


def examine(api,profile,payload):
    from release_runtime_metadata import read_environment
    check_profile(profile)
    remote=api['remote']
    source,target,green=(payload[k] for k in ('source','target','green'))
    require(payload.get('operationId') and re.fullmatch(JOB,payload['workflowJobId'])
            and source!=target and green==max(source,target)
            and all(re.fullmatch(TAG,t) for t in (source,target)), '切换绑定不正确')
    root=api['directory'](profile,green)
    path=root/'blue-green.private.json'
    require(not path.is_symlink() and file_sha(path)==payload['proof'], '蓝绿封存摘要不符')
    pair=json.loads(path.read_text())
    require(pair['slots'][source]['databaseIdentity']==pair['slots'][target]['databaseIdentity']
            and all(pair['slots'][source][k]==pair['slots'][target][k] for k in ('schemaSha256','ledgerSha256')),
            '版本对数据库基线不一致')
    require(set(pair['slots'])=={source,target} and pair['deploymentId']==payload['deploymentId'],
            '蓝绿版本对不匹配')
    progress=json.loads((root/'deployment-progress.private.json').read_text())
    require(progress['jobId']==pair['deploymentId'] and progress['phase']=='succeeded', '原始部署未完成')
    require(('IMAGE_TAG='+source).encode() in read_environment(profile)[1].splitlines(),'运行版本元数据不一致')
    for tag in (source,target):
        candidate=payload['candidates'][tag]
        slot_info=pair['slots'][tag]
        containers=pair['containers'][tag]
        require(config_hashes(containers)==pair['mounts'], '挂载配置内容已变化')
        for k in ROLES:
            expected=containers[k]
            actual=remote.inspect(expected['Id'])
            name=profile[k] if tag==source else profile[k]+'-before-'+green
            check_slot(actual,name,slot_info['ids'][k],slot_info['images'][k],tag==source)
            require(all(actual[a]==expected[a] for a in ('Config','HostConfig'))
                    and sorted(actual['Mounts'],key=str)==sorted(expected['Mounts'],key=str),
                    '容器配置已变化')
            image=candidate['images'][k]
            require(image['name'].endswith(':'+tag) and image['id']==actual['Image']
                    and remote.run(['docker','image','inspect','--format','{{.Id}}',image['name']]).decode().strip()
                    == actual['Image'], '镜像标签或摘要不符')
            for network,endpoint in expected['NetworkSettings']['Networks'].items():
                if network not in ('host','none'):
                    network_id=json.loads(remote.run(['docker','network','inspect',network]))[0]['Id']
                    require(network_id==endpoint['NetworkID'], '原网络已变化')
    require(not any('/'+profile['acceptanceFrontend'] in row['Names']
                    for row in api['docker']('GET','/containers/json?all=1')), '验收入口仍被占用')
    api['check_fence'](profile)
    check_observation(api['observe'](profile),pair['slots'][source])
    return pair,root


def exchange(api,profile,pair,source,target,green,job):
    docker=api['docker']
    for role in ROLES:
        name=profile[role]
        previous=pair['containers'][source][role]
        next_info=pair['containers'][target][role]
        current=api['remote'].inspect(name)
        check_slot(current,name,previous['Id'],previous['Image'],False)
        retained=name+'-before-'+green
        check_slot(api['remote'].inspect(retained),retained,next_info['Id'],next_info['Image'],False)
        def rename(cid,value):
            docker('POST','/containers/'+cid+'/rename?name='+quote(value))
        rename(previous['Id'],name+'-switch-'+job)
        for network in current['NetworkSettings']['Networks']:
            if network not in ('host','none'):
                docker('POST','/networks/'+quote(network)+'/disconnect',{'Container':previous['Id'],'Force':True})
        rename(next_info['Id'],name)
        rename(previous['Id'],retained)
        endpoints=api['clone_config'](next_info,next_info['Image']).get('NetworkingConfig',{}).get('EndpointsConfig',{})
        for network,config in endpoints.items():
            docker('POST','/networks/'+quote(network)+'/connect',{'Container':next_info['Id'],'EndpointConfig':config})


def execute(api,profile,payload):
    from release_runtime_metadata import align
    pair,root=examine(api,profile,payload)
    if payload['action']=='blue-green-check':
        return dict(ready=True)
    require(payload['action']==SWITCH, '蓝绿动作无效')
    source,target,green=(payload[k] for k in ('source','target','green'))
    job=payload['workflowJobId']
    folder=root/('switch-'+job)
    folder.mkdir(mode=0o700)
    api['private_json'](folder/'intent.json',{k:payload[k] for k in (
        'workflowJobId','operationId','source','target','deploymentId','proof','revision')})
    api['stop_writers'](profile)
    check_observation(api['observe'](profile),pair['slots'][source])
    exchange(api,profile,pair,source,target,green,job)
    candidate=payload['candidates'][target]
    api['docker']('POST','/containers/'+pair['slots'][target]['ids']['backend']+'/start')
    acceptance_id=api['acceptance_frontend'](profile,folder)
    args=dict(expected_protocol=api['PROTOCOL'],expected_gxp_mode=candidate['gxpMode'])
    api['health'](profile,target,False,through_acceptance=True,**args)
    api['docker']('POST','/containers/'+pair['slots'][target]['ids']['frontend']+'/start')
    remote=api['remote']
    acceptance=remote.inspect(profile['acceptanceFrontend'])
    require(acceptance['Id']==acceptance_id and acceptance['Config']['Labels'].get('intruoyi.release.acceptance')=='true'
            and acceptance['Image']==pair['slots'][target]['images']['frontend'], '验收入口身份不符')
    remote.run(['docker','stop','--time','30',acceptance['Id']])
    api['health'](profile,target,False,**args)
    actual=api['observe'](profile)
    check_observation(actual,pair['slots'][target])
    require(actual['releaseTag']==target and actual['backendHealth'].get('status')=='UP'
            and actual['frontendHttpStatus']==200,'入口未通过验证')
    metadata=align(profile,candidate,folder/'metadata',inspect=remote.inspect,run=remote.run)
    remote.run(['docker','rm',acceptance['Id']])
    return dict(observation=actual,metadata=metadata)
