"""TEST only. Journalled prewarming and graceful Nginx handoff for compatible full releases."""
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import build_opener, ProxyHandler

import live_pair
from intruoyi_runtime import require, RuntimeBlocked, file_sha, gxp_release_mode, validate_release_state

PREPARE = 'online-prepare'
SWITCH = 'online-switch'
CANCEL = 'online-cancel'
ROLES = live_pair.ROLES
PORTS = range(39101,39108)
LABEL = 'intruoyi.online.'
HOST = '172.30.30.58'
MASTER = '/etc/nginx/nginx.conf'
MAIN_SHA = '4dee6b0c7c8278f6a9b827261c25d3215c9ea8955e41ff7fe3eabdd5297edce7'
SITE_SHA = 'b3ac648ab447b67320dd883fdef76142df29e4f0a89327a5f4b09c0896754028'


def validate_plan(plan):
    live_pair.compatible(plan)
    require(plan['items'], '缺少已审核的迁移计划')


def view(state):
    env = state.get('environments',{}).get('test') or {}
    source = env.get('releaseTag')
    if not source or env.get('maintenanceUnknown'):
        return None
    current = env.get('onlineState')
    if current:
        return current
    pair = live_pair.latest(state)
    if not pair:
        return None
    owner = next(j for j in state['jobs'] if j['id']==pair['deploymentId'])
    if owner['status'] != 'succeeded':
        return None
    target = pair['previousTag'] if source==pair['releaseTag'] else pair['releaseTag']
    ready = next((j for j in state['jobs'] if j['action']==PREPARE and j['status']=='succeeded'
                  and j['payload']['revision']==pair['revision']),None)
    return ready['onlineState'] if ready else dict(source=source,target=target,revision=pair['revision'],ready=False)


def admit(state,action,data):
    keys={'target','applicationId','releaseTag','sourceTag','revision','confirmation','online','requestId'}
    require(set(data)==keys and data['target']=='test' and data['applicationId']=='intruoyi'
            and data['online'] is True and all(isinstance(data[k],str) for k in keys-{'online'})
            and re.fullmatch('[a-f0-9]{32}',data['requestId'])
            and re.fullmatch(live_pair.JOB,data['revision'])
            and data['confirmation']=='TEST '+data['releaseTag'], '请确认测试服目标版本')
    source,target=data['sourceTag'],data['releaseTag']
    env=state['environments']['test']
    require(source!=target and all(re.fullmatch(live_pair.TAG,t) for t in (source,target))
            and source==env['releaseTag'] and not any(env.get(k) for k in (
                'maintenance','maintenanceUnknown','recoveryPending','runtimeOpeningPending',
                'backendPatchTag','frontendPatchTag')), '测试服版本或状态已变化')
    pair=view(state)
    require(pair and pair['revision']==data['revision'] and pair['source']==source,
            '预热记录或版本已变化，请刷新')
    if action==PREPARE and not pair['ready'] and target!=pair['target']:
        pair=dict(pair,target=target,publish=True,previousTarget=pair['target'])
    if action==CANCEL:
        require(pair['ready'] and pair['target']==target,'没有可释放的预热记录')
        return pair
    require(not pair.get('loginFailed'),'请释放登录验收失败的备用实例并重新预热')
    expected='publish-test' if pair.get('publish') else SWITCH
    require(target==pair['target'] and action==(expected if pair['ready'] else PREPARE),
            '请按顺序预热并确认目标版本')
    if pair.get('publish'):
        package=next((p for p in state.get('packages',[]) if p['releaseTag']==target),None)
        require(target>source and package and package['stage']=='built' and not any(
                package.get(key) for key in ('testPreparation','abandoned','artifactsPruned','portableLocalOmission'))
                and any(j['action']=='build-release' and j.get('releaseTag')==target
                        and j['status']=='succeeded' for j in state['jobs']), '请选择未提前停写的新版完整包')
        check=next((j for j in state['jobs'] if j['action']=='check-prerequisites'
                    and j.get('releaseTag')==target and j.get('result',{}).get('operation')=='publish-test'),None)
        require(check and check['status']=='succeeded' and check['result']['status']=='passed' and
                all(check['result'].get(k)==package[k] for k in ('releaseTag','manifestSha256','packageSha256')),
                '请对新版原包完成测试服发布前检查')
    return pair


def login(executor,job,candidate,url,phase):
    from intruoyi_login import verify_login
    binding=dict(jobId=job['id'],env='test',releaseTag=candidate['releaseTag'],packageSha256=candidate['packageSha256'])
    result=verify_login(executor.c,url,executor.root/'technical-evidence'/job['id']/phase,binding)
    require(result['status']=='passed' and result['authenticated'] and result['binding']==binding,
            '蓝绿版本登录未通过')


def private_login(executor,job,slot,candidate):
    import socket
    port=slot['port']
    require(port in PORTS,'预热端口不在范围内')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        local=sock.getsockname()[1]
    url='http://127.0.0.1:'+str(local)
    command=['ssh',*executor.runtime.ssh_options(),'-N','-o','ExitOnForwardFailure=yes',
             '-L','127.0.0.1:%d:127.0.0.1:%d'%(local,port),'root@'+HOST]
    proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        for _ in range(80):
            require(proc.poll() is None,'预热验收隧道启动失败')
            if not socket_test(local):
                time.sleep(.2)
                continue
            break
        require(proc.poll() is None and metadata(url)==candidate['releaseTag'],'预热入口版本不符')
        login(executor,job,candidate,url,'preflight-'+candidate['releaseTag'])
        require(proc.poll() is None,'候选登录期间隧道断开')
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=15)
        proc.stderr.close()


def socket_test(port):
    import socket
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(('127.0.0.1',port))==0


def inputs(executor,tags,env):
    from intruoyi_build import target_input_plan
    from intruoyi_runtime import package_identity,audit_ledger
    candidates={}
    for tag in tags:
        package,m=executor.manifest(tag)
        require(not package.get('artifactsPruned') and not package.get('portableLocalOmission')
                and m['releaseTag']==m['IMAGE_TAG']==tag,'需要完整原包')
        audit_ledger(env,m)
        plan=target_input_plan(m['migrations'],env['ledgerRecords'],'test')
        validate_plan(plan)
        candidates[tag]=dict(releaseTag=tag,images=m['images'],gitCommit=m['gitCommit'],
            packageSha256=package['packageSha256'],manifestSha256=package['manifestSha256'],
            identity=package_identity(m),gxpMode=gxp_release_mode(m))
    a,b=candidates.values()
    require(a['gxpMode']==b['gxpMode']==env['gxpAudit']['mode'] and a['gitCommit']!=b['gitCommit']
            and all(a['images'][k]['id']==env['images'][k]!=b['images'][k]['id'] for k in ROLES),
            '要求不同提交的完整前后端版本、相同审计模式')
    return candidates


def run(executor,job):
    from executor import stamp
    from intruoyi_executor import validate_origin
    from blue_green import baseline
    profile=executor.runtime.profile('test')
    live_pair.check_profile(profile)
    pair=admit(executor.state,job['action'],job['payload'])
    env=executor.state['environments']['test']
    source,target=pair['source'],pair['target']
    baseline(env,source)
    candidates=inputs(executor,(source,target),env)
    if job['action']==CANCEL:
        executor.step(job,'核验并释放预热实例',effects=True)
        result=executor.runtime.call('test',CANCEL,pair=pair,candidates=candidates,origin=live_pair.slot(env))
        require(result['released'],'预热实例未释放')
        with executor.lock:
            env['onlineState']=dict(source=source,target=pair.get('previousTarget',target),
                                    revision=job['id'],ready=False,active=pair.get('active',False))
            job['result']=result
            executor.save()
        return
    if pair.get('publish'):
        from intruoyi_build import target_input_plan
        package,manifest=executor.package(target)
        executor.check_deployment_order('publish-test',package)
        plan=target_input_plan(manifest['migrations'],env['ledgerRecords'],'test')
        validate_plan(plan)
        job['migrationPlan']=plan
        runtime_manifest=dict(executor.runtime_manifest('test',manifest),executionPlans={'test':plan})
        require(not runtime_manifest.get('testPreparation'),'在线发布禁止提前停写')
        if job['action']==PREPARE:
            executor.step(job,'上传并核验测试服原包')
            executor.runtime.stage('test',package['directory'],manifest)
            executor.step(job,'核验运行环境与迁移计划')
            executor.runtime.preflight('test',runtime_manifest)
    args=dict(pair=pair,candidates=candidates,origin=live_pair.slot(env))
    if job['action']==PREPARE:
        executor.step(job,'预热备用实例，保持当前版本在线',effects=True)
        result=executor.runtime.call('test',PREPARE,**args)
        new=dict(pair,revision=job['id'],ready=True,proof=result['proof'],owner=job['id'])
        with executor.lock:
            env['onlineState']=dict(new,loginFailed=True)
            executor.save()
        for tag,slot in result['slots'].items():
            executor.step(job,'内网登录验收 '+tag)
            private_login(executor,job,slot,candidates[tag])
        with executor.lock:
            job['onlineState']=new
            job['result']=dict(ready=True,login='passed',source=source,target=target)
            env['onlineState']=new
            executor.save()
        return
    executor.step(job,'复核预热实例和当前版本')
    require(executor.runtime.call('test','online-check',**args)['ready'],'预热复核失败')
    executor.step(job,'重载入口、排空旧请求、交接后台任务',effects=True)
    try:
        result=executor.runtime.call('test',SWITCH,**args)
        actual=validate_origin(result['observation'])
        require(actual['releaseTag']==target and actual['maintenance'] is False,'切换后版本不符')
    except Exception:
        with executor.lock:
            env['maintenanceUnknown']=True
            executor.save()
        raise
    new=dict(source=target,target=source,revision=job['id'],ready=result['reverseReady'],
             owner=pair['owner'],proof=pair['proof'],active=True)
    with executor.lock:
        executor.state['environments']['test']=dict(actual,baselineStatus='registered',maintenanceUnknown=False,
            observedAt=stamp(),onlineState=new)
        job.update(activatedTag=target,onlineState=new,result=result['receipt'])
        executor.save()
    executor.step(job,'验证原地址登录')
    login(executor,job,candidates[target],profile['entryUrl'],'public-test')
    job['result']['login']='passed'


def gateway(port,ip,tag):
    require(port in PORTS and re.fullmatch(r'172\.29\.235\.(2[6-9]|3[0-2])',ip)
            and re.fullmatch(live_pair.TAG,tag),'未登记的实例地址')
    def server(ports,upstream):
        listeners=' '.join('listen %s:%d;'%(HOST,p) for p in ports)
        return ('server { '+listeners+' server_name _; client_max_body_size 0; '
                'location / { proxy_pass http://'+upstream+'; proxy_http_version 1.1; '
                'proxy_set_header Host $http_host; proxy_set_header X-Real-IP $remote_addr; '
                'proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; '
                'proxy_set_header X-Forwarded-Proto $scheme; proxy_next_upstream off; '
                'proxy_read_timeout 300s; proxy_send_timeout 300s; proxy_redirect off; '
                'add_header X-Online-Release "'+tag+'" always; } }\n')
    return server((8081,28081),'127.0.0.1:'+str(port))+server((48081,),ip+':48081')


def handoff(route,drain,stop,activate,undo):
    try:
        route()
        drain()
    except Exception:
        undo()
        raise
    stop()
    activate()


def metadata(url):
    with build_opener(ProxyHandler({})).open(url+'/release-info.json',timeout=5) as response:
        return json.load(response)['releaseTag']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(api,profile,payload):
    live_pair.check_profile(profile)
    pair=payload['pair']
    source,target=pair['source'],pair['target']
    require(payload['operationId'] and re.fullmatch(live_pair.JOB,payload['workflowJobId'])
            and source!=target and all(re.fullmatch(live_pair.TAG,t) for t in (source,target))
            and set(payload['candidates'])=={source,target}, '在线操作缺少绑定')
    current=api['observe'](profile)
    live_pair.check_observation(current,payload['origin'])
    require(current['releaseTag']==source and current['frontendHttpStatus']==200
            and current['backendHealth'].get('status')=='UP','原站未通过验收')
    from release_runtime_metadata import read_environment
    require(('IMAGE_TAG='+source).encode() in read_environment(profile)[1].splitlines(),'原站元数据不符')
    api['check_fence'](profile)
    return pair


def base_path(profile):
    return Path(profile['stagingRoot'])/'.online-test'


def original(api,profile,base):
    remote=api['remote']
    path=base/'gateway.private.json'
    if path.exists():
        record=json.loads(path.read_text())
        front=remote.inspect(record['id'])
        require(front['Name'] in ('/'+profile['frontend'],'/'+profile['frontend']+'-gateway')
                and front['Image']==record['image'],'入口归属变化')
    else:
        front=remote.inspect(profile['frontend'])
        require(front['HostConfig']['NetworkMode']=='host','需要现有主机网络入口')
        record=dict(id=front['Id'],image=front['Image'])
    site=remote.run(['docker','exec',front['Id'],'cat','/etc/nginx/conf.d/default.conf'])
    require(front['State']['Running'] and digest(site)==SITE_SHA,'原始入口模板变化')
    if not path.exists():
        main=remote.run(['docker','exec',front['Id'],'cat',MASTER])
        require(digest(main)==MAIN_SHA and main.count(b'include /etc/nginx/conf.d/*.conf;')==1,
                '原始入口主配置变化')
        api['private_json'](path,record)
        (base/'original.conf').write_bytes(main)
    require(file_sha(base/'original.conf')==MAIN_SHA,'原入口配置证据变化')
    return front,site.decode()


def check_candidate(api,profile,candidate,complete):
    tag=candidate['releaseTag']
    root=api['directory'](profile,tag)
    stored=json.loads((root/'manifest.json').read_text())
    stage=json.loads((root/'stage-verified.json').read_text())
    require(api['package_identity'](stored)==stage['manifestSha256']==candidate['identity']
            and stored['images']==candidate['images'] and stored['gitCommit']==candidate['gitCommit']
            and stage['archive']['archiveSha256']==candidate['packageSha256'],'远端原包身份不符')
    if complete:
        from ops.release.release_database_contract import validate_package
        validate_package(root,stored)
        api['verify_files'](root,stage['files'])
        api['verify_database_contract'](profile,root,'online-preparation',stored)
    for k in ROLES:
        image=candidate['images'][k]
        require(image['name']=='intruoyi-'+k+':'+tag and api['remote'].run(
            ['docker','image','inspect','--format','{{.Id}}',image['name']]).decode().strip()==image['id'],
            '前后端镜像标签变化')
    return stored


def backend_state(ip):
    with build_opener(ProxyHandler({})).open('http://'+ip+':48081/actuator/release',timeout=5) as response:
        return json.load(response)


def private_url(slot):
    require(slot['port'] in PORTS,'未知预热端口')
    return 'http://127.0.0.1:'+str(slot['port'])


def private_profile(profile,slot):
    return dict(profile,backend=slot['backend'],frontend=slot['frontend'],
                acceptanceUrl=private_url(slot),entryUrl=private_url(slot))


def verify_slot(api,profile,slot,candidate):
    remote=api['remote']
    for role in ROLES:
        info=remote.inspect(slot[role])
        require(info['Id']==slot[role+'Id'] and info['Image']==candidate['images'][role]['id']
                and info['State']['Running'] and info['State']['StartedAt']==slot[role+'Started']
                and info['Config']['Labels'][LABEL+'job']==slot['job']
                and api['sha'](api['runtime_config_snapshot'](info))==slot[role+'Config'],
                '备用实例发生了重启或配置漂移')
    require(file_sha(slot['config'])==slot['configSha'] and
            api['registered_backend_address'](profile,remote.inspect(slot['backend']))==slot['ip'],
            '备用地址或入口配置变化')
    require(metadata(private_url(slot))==candidate['releaseTag'],'备用前端版本不符')
    state=backend_state(slot['ip'])
    validate_release_state(state,candidate['releaseTag'],True,api['PROTOCOL'])
    api['validate_gxp_runtime'](state,candidate['gxpMode'])
    require(state['instanceId']==slot['instanceId'],'备用进程身份变化')
    with build_opener(ProxyHandler({})).open(private_url(slot)+'/actuator/health',timeout=5) as response:
        require(json.load(response)['status']=='UP','备用服务未就绪')
    return state


def warm(api,profile,candidate,template,folder,job,created):
    remote,docker=api['remote'],api['docker']
    live=remote.inspect(profile['backend'])
    network=profile['acceptanceNetwork']
    extra='intruoyi-test58-erp-egress'
    require(network in live['NetworkSettings']['Networks'] and
            set(live['NetworkSettings']['Networks'])=={network,extra},'测试服网络结构变化')
    net=json.loads(remote.run(['docker','network','inspect',network]))[0]
    require(net['IPAM']['Config'][0]['Subnet']=='172.29.235.0/24' and net['Driver']=='bridge',
            '测试服网段变化')
    used={v['IPv4Address'].split('/')[0] for v in net['Containers'].values()}
    import socket
    port=None
    for p in PORTS:
        ip='172.29.235.'+str(26+p-39101)
        if ip in used:
            continue
        with socket.socket() as sock:
            try:
                sock.bind(('127.0.0.1',p))
            except OSError as e:
                import errno
                if e.errno==errno.EADDRINUSE:
                    continue
                raise
        port=p
        break
    require(port is not None,'没有可验证的预热地址')
    tag=candidate['releaseTag']
    folder.mkdir(mode=0o700)
    slot={'ip':ip,'port':port,'job':job,'tag':tag}
    prefix='intruoyi-online-'+job+'-'+tag
    def start(role,config):
        config['Labels']=dict(config.get('Labels') or {},**{LABEL+'job':job,LABEL+'tag':tag,
                              LABEL+'port':str(port),LABEL+'role':role})
        config['HostConfig']['RestartPolicy']={'Name':'unless-stopped','MaximumRetryCount':0}
        name=prefix+'-'+role
        cid=docker('POST','/containers/create?name='+quote(name),config)['Id']
        created.append((name,cid))
        api['private_json'](folder/(role+'.json'),dict(name=name,id=cid))
        docker('POST','/containers/'+cid+'/start')
        info=remote.inspect(cid)
        require(info['Image']==candidate['images'][role]['id'] and info['State']['Running'],
                '备用实例未启动')
        slot[role]=name
        slot[role+'Id']=cid
        slot[role+'Started']=info['State']['StartedAt']
        slot[role+'Config']=api['sha'](api['runtime_config_snapshot'](info))
    config=api['clone_config'](live,candidate['images']['backend']['id'],True)
    config['HostConfig']['NetworkMode']=network
    config['NetworkingConfig']={'EndpointsConfig':{network:{'IPAMConfig':{'IPv4Address':ip}},extra:{}}}
    config['Hostname']=''
    config=api['full_release_config'](config)
    import online_storage
    online_storage.configure(api, profile, candidate, config)
    api['configure_fenbeitong'](config,profile)
    api['configure_invoice_print'](config,profile)
    api['validate_onlyoffice_file_url'](config)
    require(not config['HostConfig'].get('PortBindings') and not config['HostConfig'].get('Privileged'),
            '后端不得暴露独立端口')
    start('backend',config)
    site=template.split('\nserver {')[0].replace('172.29.235.25:48081',ip+':48081')
    site=site.replace('172.30.30.58:8081','127.0.0.1:'+str(port)).replace('    listen 172.30.30.58:28081;','')
    site=site.replace('server_name _;', 'server_name _; set_real_ip_from 127.0.0.1; real_ip_header X-Real-IP;')
    site=re.sub(r'add_header X-Intruoyi-Release "[^"]+"','add_header X-Intruoyi-Release "'+tag+'"',site)
    require(site.count('listen ')==1 and 'listen 127.0.0.1:'+str(port)+';' in site and ip+':48081' in site,
            '备用站点只能绑定回环地址')
    path=folder/'site.conf'
    path.write_text(site,encoding='utf-8')
    slot.update(config=str(path),configSha=file_sha(path))
    config=api['clone_config'](remote.inspect(profile['frontend']),candidate['images']['frontend']['id'])
    config['HostConfig']={'NetworkMode':'host','Binds':[str(path)+':/etc/nginx/conf.d/default.conf:ro'],
                          'Memory':268435456,'PortBindings':{}}
    config['Hostname']=''
    start('frontend',config)
    return slot


def retire(api,created,job):
    remote=api['remote']
    for name,cid in reversed(created):
        item=remote.inspect(cid)
        require(item['Name']=='/'+name and item['Config']['Labels'][LABEL+'job']==job,
                '候选容器身份变化，保留现场')
        if item['State']['Running']:
            remote.run(['docker','stop','--time','60',cid])
        remote.run(['docker','rm',cid])


def prepare(api,profile,payload,base,front,site):
    job=payload['workflowJobId']
    folder=base/job
    folder.mkdir(mode=0o700)
    pair=payload['pair']
    tags=[pair['target']]
    if pair['target']>pair['source']:
        tags.append(pair['source'])
    available=int(re.search(r'(?m)^MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text()).group(1))
    require(available>(2+6*len(tags))*1024**2,'可用内存不足，保留原版本')
    api['check_storage'](profile,images_imported=True)
    for candidate in payload['candidates'].values():
        check_candidate(api,profile,candidate,True)
    created=[]
    slots={}
    try:
        for tag in tags:
            slots[tag]=warm(api,profile,payload['candidates'][tag],site,folder/tag,job,created)
        for tag,slot in slots.items():
            candidate=payload['candidates'][tag]
            health=api['health'](private_profile(profile,slot),tag,True,through_acceptance=True,
                    expected_protocol=api['PROTOCOL'],expected_gxp_mode=candidate['gxpMode'])
            slot['instanceId']=health['writerControls']['instanceId']
            verify_slot(api,profile,slot,candidate)
        checked(api,profile,payload)
        mounted=live_pair.config_hashes({'backend':api['remote'].inspect(profile['backend']),
                                         'frontend':front})
        proof=folder/'warm.private.json'
        api['private_json'](proof,dict(job=job,slots=slots,candidates=payload['candidates'],
                gateway=front['Id'],mounts=mounted))
        return dict(proof=file_sha(proof),slots={t:dict(port=s['port']) for t,s in slots.items()})
    except Exception:
        retire(api,created,job)
        raise


def reload_site(api,front,main,previous,tag,url,folder):
    remote=api['remote']
    cid=front['Id']
    def run(*args):
        return remote.run(['docker','exec',cid,*args])
    require(run('cat',MASTER)==previous,'Nginx 主配置并发变化')
    temporary='/etc/nginx/.candidate-'+folder.name+'.conf'
    remote.run(['docker','exec','-i',cid,'sh','-c','set -Ce; umask 077; cat > "$1"','sh',temporary],data=main)
    require(run('cat',temporary)==main,'Nginx 配置读回不一致')
    run('nginx','-t','-c',temporary)
    require(run('cat',MASTER)==previous,'Nginx 主配置已变化')
    run('mv',temporary,MASTER)
    run('nginx','-s','reload')
    for _ in range(100):
        with build_opener(ProxyHandler({})).open(url+'/release-info.json',timeout=4) as response:
            if json.load(response)['releaseTag']==tag:
                require(run('cat',MASTER)==main,'Nginx 重载后配置变化')
                return
        time.sleep(.1)
    raise RuntimeBlocked('原地址未切至预期版本')


def workers(api,cid):
    raw=api['remote'].run(['docker','top',cid,'-eo','pid,args']).decode()
    return {line.split()[0] for line in raw.splitlines() if 'nginx: worker process' in line}


def switch(api,profile,payload,base,front):
    from release_runtime_metadata import align
    job=payload['workflowJobId']
    pair=payload['pair']
    owner=pair['owner']
    source,target=pair['source'],pair['target']
    require(re.fullmatch(live_pair.JOB,owner),'预热任务编号错误')
    path=base/owner/'warm.private.json'
    require(file_sha(path)==pair['proof'] and not path.is_symlink(),'预热记录已变化')
    record=json.loads(path.read_text())
    remote,docker=api['remote'],api['docker']
    require(record['job']==owner and record['gateway']==front['Id'] and
            record['candidates']==payload['candidates'],'候选版本绑定已变化')
    slot=record['slots'][target]
    candidate=payload['candidates'][target]
    active={k:remote.inspect(profile[k]) for k in ROLES}
    require(record['mounts']==live_pair.config_hashes({'backend':active['backend'],'frontend':front}),
            '挂载文件变化')
    stored=check_candidate(api,profile,candidate,False)
    if payload['action']=='online-check':
        api['verify_database_contract'](profile,api['directory'](profile,target),'online-before-open',stored)
    state=verify_slot(api,profile,slot,candidate)
    previous=remote.run(['docker','exec',front['Id'],'cat',MASTER])
    master=(base/'original.conf').read_bytes()
    include=b'include /etc/nginx/conf.d/*.conf;'
    def config(port,ip,tag):
        return master.replace(include,gateway(port,ip,tag).encode())
    if active['frontend']['Id']==front['Id']:
        require(previous==master,'入口配置漂移')
    else:
        port=int(active['frontend']['Config']['Labels'][LABEL+'port'])
        require(previous==config(port,api['registered_backend_address'](profile,active['backend']),source),
                '已生效入口配置与版本不一致')
    proposed=config(slot['port'],slot['ip'],target)
    old_workers=workers(api,front['Id'])
    require(old_workers,'无法识别 Nginx 工作进程')
    reverse=source in record['slots'] and record['slots'][source]['backendId']!=active['backend']['Id']
    if reverse:
        verify_slot(api,profile,record['slots'][source],payload['candidates'][source])
    if payload['action']=='online-check':
        return {'ready':True}
    if payload['action']==CANCEL:
        release=[slot]
        if reverse:
            release.append(record['slots'][source])
        created=[(s[k],s[k+'Id']) for s in release for k in ROLES]
        require(all(cid not in (active['backend']['Id'],active['frontend']['Id'],front['Id'])
                    for name,cid in created),'不得释放在用程序')
        retire(api,created,owner)
        checked(api,profile,payload)
        return dict(released=True,count=len(created))
    require(payload['action']==SWITCH,'未知切换动作')
    folder=base/job
    folder.mkdir(mode=0o700)
    api['private_json'](folder/'intent.json',dict(source=source,target=target,job=job,owner=owner,
        operation=payload['operationId'],before=digest(previous),after=digest(proposed),
        original={k:active[k]['Id'] for k in ROLES},next={k:slot[k+'Id'] for k in ROLES}))
    (folder/'before.conf').write_bytes(previous)
    (folder/'after.conf').write_bytes(proposed)
    start=time.monotonic()
    receipt={'fromTag':source,'toTag':target,'databaseRestored':False}
    def route():
        reload_site(api,front,proposed,previous,target,profile['entryUrl'],folder)
        receipt['routeMs']=round((time.monotonic()-start)*1000)
    def undo():
        current=remote.run(['docker','exec',front['Id'],'cat',MASTER])
        if current==proposed:
            reload_site(api,front,previous,proposed,source,profile['entryUrl'],folder)
        require(metadata(profile['entryUrl'])==source,'旧入口恢复验证失败')
    def drain():
        until=time.monotonic()+305
        while time.monotonic()<until:
            current=workers(api,front['Id'])
            if current and not current.intersection(old_workers):
                break
            time.sleep(.25)
        else:
            raise RuntimeBlocked('原请求未排空，撤销切流')
        verify_slot(api,profile,slot,candidate)
        require(metadata(profile['entryUrl'])==target,'原入口未接管')
        receipt['drainedMs']=round((time.monotonic()-start)*1000)
    def stop():
        old=active['backend']['Id']
        remote.run(['docker','stop','--time','90',old],timeout=120)
        status=remote.inspect(old)['State']
        require(not status['Running'] and status['ExitCode']!=137,'原写者未正常退出')
        receipt['oldWriterStopped']=status['FinishedAt']
    def activate():
        for role in ROLES:
            original=active[role]['Id']
            gateway_role=original==front['Id']
            alias=profile[role]+('-gateway' if gateway_role else '-retired-'+job)
            if role=='frontend' and not gateway_role:
                remote.run(['docker','stop','--time','30',original])
            docker('POST','/containers/'+original+'/rename?name='+quote(alias))
            docker('POST','/containers/'+slot[role+'Id']+'/rename?name='+quote(profile[role]))
        require(not remote.inspect(active['backend']['Id'])['State']['Running'],'原后台写者重新启动')
        api['activate_backend'](profile,folder,candidate,remote.inspect(profile['backend']),state)
        api['health'](profile,target,False,expected_protocol=api['PROTOCOL'],expected_gxp_mode=candidate['gxpMode'])
        receipt['activatedMs']=round((time.monotonic()-start)*1000)
    handoff(route,drain,stop,activate,undo)
    receipt['metadata']=align(profile,candidate,folder/'metadata',inspect=remote.inspect,run=remote.run)
    result=api['observe'](profile)
    require(result['releaseTag']==target and result['frontendHttpStatus']==200 and result['backendHealth']['status']=='UP'
            and result['maintenance'] is False and all(result[k]==payload['origin'][k] for k in
            ('schemaSha256','ledgerSha256','databaseIdentity')) and all(
            result['images'][k]==candidate['images'][k]['id'] for k in ROLES),'在线发布后复核失败')
    result['runtimeMetadata']=receipt['metadata']
    receipt.update(backendHealth='UP',frontendHttp=200)
    api['private_json'](folder/'success.json',receipt)
    return dict(observation=result,receipt=receipt,reverseReady=reverse)


DRAIN = 'online-drain'
STORAGE = 'online-window'


def validate_drain(p, current, action=DRAIN, jobs=()):
    require(action in (DRAIN,STORAGE),'未知限写任务')
    if action==STORAGE:
        last=next((row for row in jobs if row['action']==DRAIN and row.get('releaseTag')==current),{})
        result=last.get('result') or {}
        require(last.get('status')=='succeeded' and result.get('drained') is True and
                result.get('reopened') is True and result.get('recoveryPointIssued') is False,
                '请先完成当前版本的应用限写验证')
    prefix='WINDOW ' if action==STORAGE else 'DRAIN '
    require(set(p) == {'applicationId','target','releaseTag','requestId','confirmation','online'}
            and p['online'] is True and p['applicationId']=='intruoyi' and p['target']=='test'
            and re.fullmatch('20[0-9]{2}(-[0-9]{2}){5}',current or '') and p['releaseTag']==current
            and p['confirmation']==prefix+current and re.fullmatch('[0-9a-f]{32}',p['requestId']),
            '仅允许确认测试服当前版本的应用限写演练')


def drain_job(executor, job):
    from blue_green import baseline
    import online_storage
    env=executor.state['environments']['test']
    tag=job['releaseTag']
    images=baseline(env,tag)
    validate_drain(job['payload'],env['releaseTag'],job['action'],executor.state['jobs'])
    _,manifest=executor.package(tag)
    require(online_storage.enabled(executor.runtime.profile('test'),manifest['gitCommit'])
            and images=={k:manifest['images'][k]['id'] for k in ROLES},'当前版本未启用限写')
    executor.step(job,'核对身份、应用排空和自动开放期限',effects=True)
    job['result']=executor.runtime.call('test',job['action'],origin=live_pair.slot(env),tag=tag,
                                       commit=manifest['gitCommit'])


def drain_state(state, intent):
    cp=state.get('checkpoint',{})
    require(all(state.get(k)==intent[k] for k in ('instanceId','releaseTag'))
            and state.get('maintenance') is False and state.get('activationState')=='enabled'
            and cp.get('state') in ('idle','draining','drained') and
            (cp['state']=='idle' or all(cp.get(k)==intent[k] for k in ('job','issuedAt','expiresAt'))),
            '应用限写状态或请求归属异常')
    return cp['state']


def exercise_drain(api,profile,payload,*,capture=None):
    import datetime as dt
    import online_storage as storage
    remote=api['remote']
    tag,job=payload['tag'],payload['workflowJobId']
    require(re.fullmatch('JOB-[0-9a-f]{10}',job) and storage.enabled(profile,payload['commit']),
            '仅限受控测试版')
    def check():
        observation=api['observe'](profile)
        live_pair.check_observation(observation,payload['origin'])
        require(observation['releaseTag']==tag and observation['backendHealth']['status']=='UP'
                and observation['frontendHttpStatus']==200,'当前程序未通过验证')
        return observation
    current=check()
    api['check_fence'](profile)
    backend=remote.inspect(profile['backend'])
    cid=backend['Id']
    require(current['components']['backend']['containerId']==cid,'应用容器已变化')
    config=dict(Env=list(backend['Config']['Env']))
    storage.configure(api,profile,dict(gitCommit=payload['commit']),config,allow_create=False)
    require(config['Env']==backend['Config']['Env'],'当前应用没有使用受限账号')
    address=api['registered_backend_address'](profile,backend)
    opener=build_opener(ProxyHandler({}))
    def read():
        with opener.open('http://'+address+':48081/actuator/release',timeout=1) as response:
            return json.load(response)
    first=read()
    instance=first['instanceId']
    require(re.fullmatch('[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}',instance),'应用实例标识错误')
    target=api['CONTROL_DIRECTORY']+'/checkpoint-'+instance+'.json'
    require(api['container_json'](cid,target) is None,'已有应用限写请求')
    def utc():
        return dt.datetime.now(dt.timezone.utc)
    def stamp(t):
        return t.isoformat().replace('+00:00','Z')
    drill=None
    if payload['action']==STORAGE or capture is not None:
        from window_clients import prepare
        drill=prepare(profile,remote,address,opener)
    seconds=29 if drill else 8
    start=time.monotonic()
    now=utc()
    intent=dict(job=job,releaseTag=tag,instanceId=instance,issuedAt=stamp(now),
                expiresAt=stamp(now+dt.timedelta(seconds=seconds)))
    require(drain_state(first,intent)=='idle','应用正在限写')
    command=('set -eu\numask 077\nmkdir -p '+api['CONTROL_DIRECTORY']+'\ncd '+api['CONTROL_DIRECTORY']+'\n'
             'test ! -L "$1" && test ! -e "$1" || exit 1\n'
             'set -C\ncat > "$1.$2"\nln "$1.$2" "$1"\nunlink "$1.$2"')
    def wait_for(expected,seconds):
        deadline=start+seconds
        while time.monotonic() < deadline:
            if drain_state(read(),intent)==expected:
                return stamp(utc())
            time.sleep(.08)
        raise RuntimeBlocked('应用限写状态核验超时')
    try:
        remote.run(['docker','exec','-i',cid,'sh','-ec',command,'sh',target,job],
                   data=json.dumps(intent).encode(),timeout=2)
        drained=wait_for('drained',4)
        with opener.open(profile['entryUrl']+'/release-info.json',timeout=1) as response:
            require(json.load(response)['releaseTag']==tag,'入口版本已变化')
        def verify_lease():
            require(drain_state(read(),intent)=='drained' and time.monotonic()-start<seconds-1,
                    '超出限写预算')
        verify_lease()
        require(time.monotonic()-start<5,'排空过慢')
        if drill:
            record=drill.exercise(job,verify_lease,capture=capture)
            verify_lease()
    finally:
        owner=api['container_json'](cid,target)
        if owner is not None:
            require(owner==intent,'请求归属变化，保留现场')
            remote.run(['docker','exec',cid,'unlink',target],timeout=2)
    reopened=wait_for('idle',seconds+2)
    elapsed=round((time.monotonic()-start)*1000)
    check()
    require(elapsed<seconds*1000,'未在限写期限内核实主动开放')
    result=dict(drained=True,reopened=True,elapsedMs=elapsed,issuedAt=intent['issuedAt'],
                drainedAt=drained,reopenedAt=reopened,expiresAt=intent['expiresAt'],
                releaseTag=tag,recoveryPointIssued=False)
    if drill:
        drill.baseline()
        result['storage']=record
    return result


def execute(api,profile,payload):
    if payload['action'] in (DRAIN,STORAGE):
        return exercise_drain(api,profile,payload)
    checked(api,profile,payload)
    base=base_path(profile)
    base.mkdir(mode=0o700,exist_ok=True)
    require(not base.is_symlink() and base.resolve()==base,'不安全的在线发布目录')
    front,site=original(api,profile,base)
    if payload['action']==PREPARE:
        return prepare(api,profile,payload,base,front,site)
    return switch(api,profile,payload,base,front)
