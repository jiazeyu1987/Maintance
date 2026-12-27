"""Target-local, durable preparation before a test package has been built.

The immutable preparation receipt is not a deployment recovery point. A bound
v1 recovery point is created only after the final package is staged and checked.
"""
import copy
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from intruoyi_runtime import require, sha, file_sha, package_identity, runtime_config_snapshot
from intruoyi_recovery_agent import (capture_materials, checksums, inventory, verify_data, now,
                                    sealed_file_identity, sealed_tree_identity)
from operation_journal import write
from operation_journal import inspect as inspect_operation


def validate(profile, binding):
    require(profile.get('environment') == 'test', 'Preparation is restricted to test')
    require(isinstance(binding, dict) and set(binding) == {'version','buildJobId','releaseTag','gitCommit'}
            and binding['version'] == 'TestBuildPreparation/v1'
            and re.fullmatch(r'JOB-[a-f0-9]{10}', binding['buildJobId'])
            and re.fullmatch(r'\d{4}(-\d{2}){5}', binding['releaseTag'])
            and re.fullmatch(r'[a-f0-9]{40}', binding['gitCommit']), 'Invalid test preparation identity')


def common(profile):
    root=Path(profile.get('operationLockRoot',profile['stagingRoot']))
    require(root.is_absolute() and root.resolve()==root and not root.is_symlink(), 'Unsafe preparation root')
    return root


def profile_digest(profile):
    pinned=copy.deepcopy(profile)
    pinned['stagingRoot']=str(common(profile))
    pinned['operationLockRoot']=str(common(profile))
    return sha(pinned)


def container_identity(info):
    return dict(id=info['Id'], image=info['Image'], config=runtime_config_snapshot(info),
                startedAt=info['State']['StartedAt'], restartCount=info.get('RestartCount',0))


def names(profile):
    writers=profile.get('writers')
    require(profile.get('writerInventoryConfirmed') is True and isinstance(writers,list)
            and profile['backend'] in writers and all(re.fullmatch('[A-Za-z0-9_.-]+',n) for n in writers),
            'Complete registered writer inventory required')
    return list(dict.fromkeys([profile[r] for r in ('frontend','backend','database','redis','minio')]+writers))


def save(profile, value):
    write(common(profile)/'.test-build-preparation.json',value)


def load(profile, binding):
    validate(profile,binding)
    path=common(profile)/'.test-build-preparation.json'
    require(path.is_file() and not path.is_symlink(),'Test preparation reservation missing')
    value=json.loads(path.read_text('utf-8'))
    require(value.get('schemaVersion')=='TestBuildPreparationReservation/v1'
            and value.get('preparation')==binding and value.get('profileSha256')==profile_digest(profile),
            'Preparation owner or target changed')
    root=common(profile)/'.test-build-preparations'/binding['buildJobId']/binding['releaseTag']
    require(value.get('recordRoot')==str(root) and root.resolve()==root and not root.is_symlink(),
            'Preparation data root changed')
    return value,root


def read_original(profile,value,root):
    path=root/'original-containers.private.json'
    require(path.is_file() and not path.is_symlink() and file_sha(path)==value.get('originalContainersSha256'),
            'Original preparation container record changed')
    return json.loads(path.read_text('utf-8'))


def unchanged_containers(profile, original, api, stopped=True):
    for name,old in original.items():
        current=api['remote'].inspect(name)
        require(container_identity(current)==container_identity(old), 'Preparation container identity or restart changed: '+name)
        if stopped and name!=profile['database']:
            require(current['State']['Running'] is False,'Prepared service restarted: '+name)
        if name==profile['database']:
            require(current['State']['Running'] is True,'Prepared database stopped')


def validate_origin_identity(origin, *, require_version=True):
    keys=('fingerprint','schemaSha256','ledgerSha256','databaseIdentity')
    if require_version: keys+=('releaseTag',)
    require(all(isinstance(origin.get(key),str) and origin[key] for key in
                keys),
            'Complete nonempty preparation origin required')
    database=origin['databaseIdentity'].split('\t')
    require(len(database)==4 and database[0] and
            re.fullmatch(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}',database[1])
            and database[2] and database[3] in ('0','1','2'), 'Database instance identity missing or invalid')


def terminal_history(profile):
    """Validate a finished reservation for archival only. Never relax an active binding."""
    from operation_journal import read_test_preparation
    try:
        previous = read_test_preparation(common(profile))
    except ValueError as error:
        from intruoyi_runtime import RuntimeBlocked
        raise RuntimeBlocked(str(error)) from error
    require(previous and previous['status'] in ('released', 'aborted'),
            'Existing preparation must be reconciled; never overwrite')
    historical = profile
    if previous['profileSha256'] != profile_digest(profile):
        # These two online-only settings were introduced after offline preparations.
        # The full earlier profile must still match byte-for-byte by digest.
        historical = {k:v for k,v in profile.items() if k not in ('onlineWindowScope', 'onlineCheckpointCommits')}
    value, root = load(historical, previous['preparation'])
    require(value == previous and root.is_dir() and not os.path.lexists(str(root/'reservation-final.private.json')),
            'Terminal preparation history missing or already archived')
    return value, root


def verify_unstarted(profile, payload):
    """Under the common operation lock, prove the previous reservation was never displaced."""
    from datetime import datetime, timezone
    binding = payload['preparation']
    validate(profile, binding)
    job = binding['buildJobId']
    require(payload.get('originalJobId') == payload.get('originalBuildJobId') == job,
            'Original build cancellation required')
    op = payload['preparationOperationId']
    record = inspect_operation(profile, op, job)
    expected = dict(profile=profile, action='prepare-test-build', preparation=binding,
                    workflowJobId=job, operationId=op)
    require(record.get('status') == 'failed' and record.get('worker') == 'stopped'
            and record.get('action') == expected['action'] and record.get('binding') == sha(expected)
            and record.get('errorType') == 'RuntimeBlocked' and record.get('finishedAt'),
            'Stopped failed preparation with exact payload required')
    previous, _ = terminal_history(profile)
    start = datetime.strptime(record['startedAt'], '%Y-%m-%dT%H:%M:%S.%f+00:00').replace(tzinfo=timezone.utc)
    root = common(profile)
    stamp = (root/'.test-build-preparation.json').lstat()
    require(previous['preparation']['buildJobId'] != job and previous['preparation']['releaseTag'] != binding['releaseTag']
            and max(stamp.st_ctime, stamp.st_mtime) < start.timestamp()
            and not os.path.lexists(str(root/'.test-build-preparations'/job)),
            'Prior reservation must predate the failed operation without later preparation effects')
    return previous['preparation']


def prepare(profile,payload,api):
    binding=payload['preparation'];validate(profile,binding)
    require(payload.get('workflowJobId')==binding['buildJobId']
            and re.fullmatch(r'OP-[a-f0-9]{20}',payload.get('operationId','')), 'Journalled preparation owner required')
    reservation=common(profile)/'.test-build-preparation.json'
    if reservation.exists():
        previous,previous_root=terminal_history(profile)
        os.rename(reservation,previous_root/'reservation-final.private.json')
    # Only this strictly read-only section can return a no-target-effects
    # receipt. The journal persists it; callers must not infer it from absence.
    try:
        api['check_fence'](profile)
        original={name:api['remote'].inspect(name) for name in names(profile)}
        require(all(row['State']['Running'] for row in original.values()),'Preparation requires healthy running registered services')
        origin=api['observe'](profile)
        validate_origin_identity(origin)
        require(origin.get('backendHealth',{}).get('status')=='UP' and origin.get('frontendHttpStatus')==200
                and origin.get('maintenance') is False,'Healthy open test origin required')
        inventory(profile,api)
        api['check_storage'](profile,images_imported=False)
    except Exception as error:
        return dict(preparation=binding,status='not-started',noTargetEffects=True,errorType=type(error).__name__)
    root=common(profile)/'.test-build-preparations'/binding['buildJobId']/binding['releaseTag']
    root.mkdir(parents=True,mode=0o700,exist_ok=False)
    api['private_json'](root/'original-containers.private.json',original)
    value=dict(schemaVersion='TestBuildPreparationReservation/v1',preparation=binding,status='preparing',
               recordRoot=str(root),profileSha256=profile_digest(profile),operationId=payload['operationId'],
               originalContainersSha256=file_sha(root/'original-containers.private.json'),
               origin={key:origin[key] for key in ('fingerprint','releaseTag','schemaSha256','ledgerSha256','databaseIdentity')},startedAt=now(),
               fenceIntent=False,fenceEstablished=False)
    save(profile,value)
    try:
        api['stop_writers'](profile)
        value['fenceIntent']=True;save(profile,value)
        api['remote'].sql(profile,'SET GLOBAL super_read_only=ON;')
        require(api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')=='1\t1',
                'Preparation database write fence not established')
        value['fenceEstablished']=True;save(profile,value)
        material=capture_materials(profile,root,api,restart_services=False)
        unchanged_containers(profile,original,api)
        record=dict(schemaVersion='TestBuildPreparationRecord/v1',preparation=binding,origin=origin,
                    profileSha256=value['profileSha256'],materials=material,
                    originalContainersSha256=value['originalContainersSha256'])
        api['private_json'](root/'preparation-record.private.json',record)
        value.update(status='prepared',recordSha256=file_sha(root/'preparation-record.private.json'),preparedAt=now(),
                     sealedEvidenceVersion=1,sealedDatabaseArtifactIdentity=material['sealedDatabaseArtifactIdentity'])
        save(profile,value)
        return dict(preparation=binding,status='prepared',origin=origin,recordSha256=value['recordSha256'])
    except Exception:
        value['status']='recovery-required';save(profile,value)
        raise


def verify(profile,binding,api):
    value,root=load(profile,binding)
    require(value['status'] in ('prepared','deploying'),'Preparation is not complete')
    original=read_original(profile,value,root)
    unchanged_containers(profile,original,api)
    require(value.get('fenceEstablished') and
            api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')=='1\t1',
            'Preparation database fence changed')
    path=root/'preparation-record.private.json'
    require(path.is_file() and not path.is_symlink() and file_sha(path)==value.get('recordSha256'),
            'Preparation receipt changed')
    record=json.loads(path.read_text('utf-8'))
    require(record['preparation']==binding and record['profileSha256']==profile_digest(profile),
            'Preparation record binding changed')
    material=record['materials']
    require(file_sha(root/'recovery-containers.private.json')==material['containersSha256'],'Captured containers changed')
    artifacts=[dict(path=material['path'],sha256=material['sha256'])]+[r['artifact'] for r in material['resources']]
    resealed={}
    if value.get('cancelledBindingReceiptSha256'):
        cancellation=root/'binding-cancelled.private.json'
        require(cancellation.is_file() and not cancellation.is_symlink()
                and file_sha(cancellation)==value['cancelledBindingReceiptSha256'],
                'Binding cancellation receipt changed')
        receipt=json.loads(cancellation.read_text('utf-8'))
        require(receipt['recordSha256']==value['recordSha256']
                and receipt['bindingPlanSha256']==value['bindingPlanSha256'],
                'Binding cancellation evidence differs')
        resealed=receipt['sealedArtifactIdentities']
    for index,artifact in enumerate(artifacts):
        path=Path(artifact['path'])
        require(path.parent==root and path.is_file() and not path.is_symlink(),'Preparation data artifact missing')
        if value.get('sealedEvidenceVersion')==1:
            identity=(value['sealedDatabaseArtifactIdentity'] if index==0 else
                      material['resources'][index-1]['artifact']['sealedArtifactIdentity'])
            if resealed:identity=resealed[path.name]
            require(sealed_file_identity(path)==identity,'Preparation data artifact changed: sealed identity mismatch')
        else:
            require(file_sha(path)==artifact['sha256'],'Preparation data artifact changed')
    current=inventory(profile,api)
    require(len(current)==len(material['resources']),'Preparation inventory changed')
    for old,new in zip(material['resources'],current):
        require(old['mount']==new['mount'] and old['containerId']==new['containerId'],'Preparation data mount changed')
        if value.get('sealedEvidenceVersion')==1:
            require(sealed_tree_identity(old['mount']['Source'])==old['artifact']['sealedSourceTreeIdentity'],
                    'Prepared recovery volume changed after capture')
        else:
            verify_data(Path(old['mount']['Source']),old['artifact']['path'])
    if value.get('sealedEvidenceVersion')!=1:
        require(checksums(profile,api)==material['tableChecksums'],'Prepared database contents changed')
    observation=api['observe'](profile)
    validate_origin_identity(record['origin'])
    validate_origin_identity(observation,require_version=False)
    for key in ('fingerprint','schemaSha256','ledgerSha256','databaseIdentity'):
        require(observation.get(key)==record['origin'].get(key),'Prepared origin changed: '+key)
    return dict(preparation=binding,status='prepared',origin=record['origin'],recordSha256=value['recordSha256'])


def claim_deployment(profile,payload,api):
    binding=payload['manifest']['testPreparation']
    verify(profile,binding,api)
    value,_=load(profile,binding)
    job=payload.get('workflowJobId')
    require(isinstance(job,str) and re.fullmatch(r'JOB-[a-f0-9]{10}',job),'Journalled deployment owner required')
    require(not value.get('deploymentJobId') or value['deploymentJobId']==job,'Preparation belongs to another deployment')
    require(re.fullmatch(r'OP-[a-f0-9]{20}',payload.get('operationId','')),'Deployment journal operation required')
    value.update(status='deploying',deploymentJobId=job,deploymentOperationId=payload['operationId'],
                 deploymentStagingRoot=profile['stagingRoot'])
    save(profile,value)


def rollback_incomplete_binding(profile,value,source,api):
    """Cancel a known pre-SQL binding using its immutable exact move plan."""
    require(value.get('bindingPhase') in (None,'moving'), 'Completed binding cannot use preparation cancellation')
    receipt=inspect_operation(dict(profile,stagingRoot=value['deploymentStagingRoot']),
                              value['deploymentOperationId'],value['deploymentJobId'])
    require(receipt.get('action')=='deploy' and receipt.get('worker')=='stopped'
            and receipt.get('status') in ('failed','running'), 'Original deployment worker not confirmed stopped')
    original=read_original(profile,value,source)
    unchanged_containers(profile,original,api)
    require(api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')=='1\t1',
            'Prepared fence changed before binding cancellation')
    observed=api['observe'](profile)
    validate_origin_identity(observed,require_version=False)
    for key in ('fingerprint','schemaSha256','ledgerSha256','databaseIdentity'):
        require(observed[key]==value['origin'][key], 'Origin changed before binding cancellation')
    tag=value['preparation']['releaseTag']
    require(api['remote'].sql(profile,"SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='"+tag+"';")=='0',
            'Migration prevents incomplete binding cancellation')
    if value.get('bindingPhase')=='moving':
        plan_path=source/'binding-plan.private.json'
        require(plan_path.is_file() and not plan_path.is_symlink() and file_sha(plan_path)==value['bindingPlanSha256'],
                'Binding move plan changed')
        plan=json.loads(plan_path.read_text('utf-8'))
        require(plan['deploymentJobId']==value['deploymentJobId'] and plan['preparation']==value['preparation'],
                'Binding move plan owner changed')
        target=Path(plan['targetRoot'])
        require(target==Path(value['deploymentStagingRoot'])/tag and target.resolve()==target and not target.is_symlink(),
                'Binding destination changed')
        require(not (target/'deployment-pending.json').exists()
                and not list(target.glob('backend-before-*.private.json'))
                and not list(target.glob('frontend-before-*.private.json')), 'Candidate replacement prevents binding cancellation')
        # First validate every member, then reverse moves. A cancellation crash
        # remains resumable because each member must exist at exactly one end.
        for item in plan['moves']:
            a,b=source/item['name'],target/item['name']
            require(item['name']==Path(item['name']).name and (a.exists()!=b.exists()), 'Ambiguous binding move location')
            path=a if a.exists() else b
            require(path.is_file() and not path.is_symlink() and file_sha(path)==item['sha256'], 'Binding artifact changed')
        candidate_record=target/'recovery-record.private.json'
        if candidate_record.exists():
            require(not candidate_record.is_symlink() and json.loads(candidate_record.read_text('utf-8'))==plan['recovery'],
                    'Bound recovery record changed')
        for item in reversed(plan['moves']):
            a,b=source/item['name'],target/item['name']
            if b.exists(): os.rename(b,a)
        if candidate_record.exists():candidate_record.unlink()
        # A binding receipt may have been durably written before the final phase
        # transition failed. Keep it as historical evidence; never treat it as active.
        binding_receipt=source/'deployment-binding.private.json'
        if binding_receipt.exists():
            evidence=json.loads(binding_receipt.read_text('utf-8'))
            require(evidence.get('deploymentJobId')==value['deploymentJobId'] and evidence.get('root')==str(target),
                    'Binding receipt differs')
        # Linux rename changes ctime. Rehash after reversing the verified move
        # plan before sealing new identities; retain the original capture record.
        identities={}
        for item in plan['moves']:
            path=source/item['name']
            before=sealed_file_identity(path)
            require(file_sha(path)==item['sha256'],'Returned binding artifact changed')
            require(sealed_file_identity(path)==before,'Returned binding artifact changed during verification')
            identities[item['name']]=before
        cancelled=source/'binding-cancelled.private.json'
        write(cancelled,dict(deploymentJobId=value['deploymentJobId'],recordSha256=value['recordSha256'],
              bindingPlanSha256=value['bindingPlanSha256'],sealedArtifactIdentities=identities,cancelledAt=now()))
        value['cancelledBindingReceiptSha256']=file_sha(cancelled)
    value.update(status='prepared',cancelledDeploymentJobId=value.pop('deploymentJobId'),bindingPhase='cancelled')
    save(profile,value)
    return value


def abort_container_identity(current, old, step, name):
    identity=container_identity(current)
    expected=step.get('identity') if step and step.get('status')=='restored' else container_identity(old)
    if step and step.get('status')=='starting' and current['State']['Running']:
        # A persisted start intent permits observing its exact original container
        # after an RPC response loss. Replacement/config drift is never accepted.
        require(all(identity[k]==expected[k] for k in ('id','image','config','restartCount')),
                'Preparation container identity or restart changed: '+name)
    else:
        require(identity==expected,'Preparation container identity or restart changed: '+name)
    if step and step.get('status')=='restored':
        require(current['State']['Running'] is True,'Restored preparation service stopped: '+name)


def abort(profile,payload,api):
    binding = payload['preparation']
    if payload.get('preparationOperationId'):
        from operation_journal import read_test_preparation
        current = read_test_preparation(common(profile))
        if current and current['preparation'] != binding:
            prior = verify_unstarted(profile, payload)
            api['check_fence'](profile)
            require(all(api['remote'].inspect(n)['State']['Running'] for n in names(profile)),
                    'Original registered services must be running')
            require(api['remote'].sql(profile, "SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='"
                                      +binding['releaseTag']+"';") == '0', 'Unexpected migration effects')
            after = api['observe'](profile)
            validate_origin_identity(after)
            require(after.get('backendHealth', {}).get('status') == 'UP' and after.get('frontendHttpStatus') == 200
                    and after.get('maintenance') is False
                    and after.get('readOnly') == dict(read_only=False, super_read_only=False),
                    'Open writable original test service required')
            return dict(preparation=binding, status='aborted', observation=after, noTargetEffects=True,
                        previousPreparation=prior, preparationOperationId=payload['preparationOperationId'])
    value,root=load(profile,binding)
    deployment_owner=value.get('deploymentJobId') or value.get('cancelledDeploymentJobId')
    original_job=deployment_owner or binding['buildJobId']
    require(payload.get('originalJobId')==original_job or (not deployment_owner and
            (payload.get('workflowJobId')==original_job or payload.get('originalBuildJobId')==original_job)),
            'Original preparation owner required')
    if value.get('deploymentJobId'):
        value=rollback_incomplete_binding(profile,value,root,api)
    require(value['status'] in ('preparing','prepared','recovery-required','aborted') and not value.get('deploymentJobId'),
            'Deployed preparation cannot use no-migration abort')
    original=read_original(profile,value,root)
    # The preparation interface has no migration/replacement capability. Verify
    # original identity and ledger before undoing only its own global fence.
    progress=value.get('abortProgress',{})
    for name,old in original.items():
        current=api['remote'].inspect(name)
        abort_container_identity(current,old,progress.get('containers',{}).get(name),name)
        if name==profile['database']:
            require(current['State']['Running'] is True,'Prepared database stopped')
    observation=api['observe'](profile)
    require(all(value['origin'].get(k) and observation.get(k)==value['origin'][k] for k in
                ('fingerprint','schemaSha256','ledgerSha256','databaseIdentity')),
            'Origin changed before preparation abort')
    require(api['remote'].sql(profile,"SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='"+binding['releaseTag']+"';")=='0',
            'Migration evidence prevents preparation abort')
    readonly=api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')
    fence=progress.get('fence',{})
    if fence.get('status')=='released':
        require(readonly=='0\t0','Released database fence changed')
    elif fence.get('status')=='releasing':
        require(readonly in ('1\t1','1\t0','0\t0'),'Owned database fence changed during release')
    elif value.get('fenceEstablished'):
        require(readonly=='1\t1','Owned database fence changed')
    elif value.get('fenceIntent'):
        require(readonly in ('0\t0','1\t1'),'Fence outcome is uncertain; reconcile original preparation')
    else:
        require(readonly=='0\t0','External database fence changed')
    value['status']='recovery-required';value.setdefault('abortStartedAt',now())
    progress=value.setdefault('abortProgress',dict(containers={}))
    if progress.get('fence',{}).get('status')!='released':
        progress['fence']=dict(status='releasing',observed=readonly);save(profile,value)
        if readonly!='0\t0':
            api['remote'].sql(profile,'SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;')
        api['check_fence'](profile)
        require(api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')=='0\t0',
                'Released database fence not verified')
        progress['fence']=dict(status='released',observed='0\t0');save(profile,value)
    for name in dict.fromkeys([profile['redis'],profile['minio']]+profile['writers']+[profile['frontend']]):
        if not original[name]['State']['Running']: continue
        current=api['remote'].inspect(name)
        step=progress['containers'].get(name)
        abort_container_identity(current,original[name],step,name)
        if not current['State']['Running']:
            progress['containers'][name]=dict(status='starting',identity=container_identity(current))
            save(profile,value)
            api['docker']('POST','/containers/'+quote(original[name]['Id'])+'/start')
            current=api['remote'].inspect(name)
            abort_container_identity(current,original[name],progress['containers'][name],name)
        require(current['State']['Running'] is True,'Original preparation service did not start: '+name)
        progress['containers'][name]=dict(status='restored',identity=container_identity(current))
        save(profile,value)
    api['health'](profile,value['origin']['releaseTag'],False)
    require(api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')=='0\t0',
            'Restored preparation write fence changed')
    for name,old in original.items():
        current=api['remote'].inspect(name)
        abort_container_identity(current,old,progress['containers'].get(name),name)
        require(current['State']['Running'] is old['State']['Running'],'Restored original service state changed: '+name)
    after=api['observe'](profile)
    require(all(after.get(k)==value['origin'].get(k) for k in
                ('fingerprint','releaseTag','schemaSha256','ledgerSha256','databaseIdentity'))
            and after.get('backendHealth',{}).get('status')=='UP' and after.get('frontendHttpStatus')==200
            and after.get('maintenance') is False,
            'Original test service restoration not verified')
    value.update(status='aborted',abortedAt=now());save(profile,value)
    return dict(preparation=binding,status='aborted',observation=after)


def bind(profile,manifest,root,api):
    binding=manifest['testPreparation'];verify(profile,binding,api)
    value,source=load(profile,binding)
    require(manifest['gitCommit']==binding['gitCommit'] and manifest['releaseTag']==binding['releaseTag'],
            'Built package does not match prepared source')
    progress=json.loads((root/'deployment-progress.private.json').read_text('utf-8'))
    staged=json.loads((root/'stage-verified.json').read_text('utf-8'))
    require(staged['manifestSha256']==package_identity(manifest),'Prepared final package identity differs')
    record=json.loads((source/'preparation-record.private.json').read_text('utf-8'))
    recovery=copy.deepcopy(record['materials'])
    paths=[Path(recovery['path']),source/'recovery-containers.private.json']+[Path(r['artifact']['path']) for r in recovery['resources']]
    expected_hashes={Path(recovery['path']):recovery['sha256'],
                     source/'recovery-containers.private.json':recovery['containersSha256']}
    expected_hashes.update({Path(item['artifact']['path']):item['artifact']['sha256']
                            for item in recovery['resources']})
    require(not (root/'recovery-record.private.json').exists() and all(not (root/p.name).exists() for p in paths),
            'Preparation binding already started; reconcile instead of replaying')
    require(source.stat().st_dev==root.stat().st_dev,'Preparation and deployment must share a filesystem')
    recovery['path']=str(root/Path(recovery['path']).name)
    for resource in recovery['resources']:
        resource['artifact']['path']=str(root/Path(resource['artifact']['path']).name)
    recovery.update(version=1,jobId=progress['jobId'],releaseTag=manifest['releaseTag'],origin=record['origin'],
        packageIdentity=package_identity(manifest),packageSha256=staged['archive']['archiveSha256'],
        manifestSha256=staged['archive']['manifestSha256'],preparation=binding)
    claim_deployment(profile,dict(manifest=manifest,workflowJobId=progress['jobId'],
                                 operationId=progress['operationId']),api)
    value,_=load(profile,binding)
    moves=[]
    verified={}
    for path in paths:
        verified[path.name]=sealed_file_identity(path)
        digest=file_sha(path)
        require(digest==expected_hashes[path] and verified[path.name]==sealed_file_identity(path),
                'Prepared recovery artifact changed before binding')
        moves.append(dict(name=path.name,sha256=digest))
    plan=dict(schemaVersion='TestPreparationBindingPlan/v1',preparation=binding,deploymentJobId=progress['jobId'],
              targetRoot=str(root),moves=moves,recovery=recovery)
    plan_path=source/'binding-plan.private.json'
    require(not plan_path.exists(),'Binding move plan already exists; reconcile original attempt')
    api['private_json'](plan_path,plan)
    value.update(status='deploying',bindingPhase='moving',bindingStartedAt=now(),bindingPlanSha256=file_sha(plan_path));save(profile,value)
    # The durable plan permits an explicit cancellation to reverse any prefix.
    bound={}
    for path in paths:
        require(verified[path.name]==sealed_file_identity(path),'Verified preparation changed before move')
        os.rename(path,root/path.name)
        identity=sealed_file_identity(root/path.name)
        require(dict(verified[path.name],ctimeNs=identity['ctimeNs'])==identity,
                'Verified preparation changed during move')
        bound[path.name]=identity
    api['private_json'](root/'recovery-record.private.json',recovery)
    api['private_json'](source/'deployment-binding.private.json',dict(deploymentJobId=progress['jobId'],
        recordSha256=value['recordSha256'],recoveryRecordSha256=file_sha(root/'recovery-record.private.json'),
        root=str(root),sealedArtifactIdentities=bound))
    value['bindingPhase']='bound';value['fenceReleaseIntent']=True;save(profile,value)
    api['remote'].sql(profile,'SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;')
    api['check_fence'](profile)
    for role in ('redis','minio'):
        api['docker']('POST','/containers/'+quote(profile[role])+'/start')
    value['bindingPhase']='ready';save(profile,value)
    return recovery


def release_bound_fence_for_recovery(profile,payload,record,api):
    """Finish only this preparation's pre-SQL fence release for full recovery.

    Called after the existing recovery reader verified the complete bound point.
    It does not restore data or open an application.
    """
    binding=record.get('preparation')
    if not binding:return
    value,source=load(profile,binding)
    require(value.get('deploymentJobId')==payload.get('originalJobId'), 'Bound recovery owner differs')
    if value.get('bindingPhase')!='bound':return
    require(value.get('fenceReleaseIntent') is True,'No owned fence release intent')
    original=read_original(profile,value,source)
    for name in [profile['database'],profile['frontend']]+profile['writers']:
        current=api['remote'].inspect(name)
        require(container_identity(current)==container_identity(original[name]),'Bound preparation origin restarted')
        require(current['State']['Running'] is (name==profile['database']),'Bound preparation writer state changed')
    require(api['remote'].sql(profile,"SELECT COUNT(*) FROM infra_release_migration WHERE release_tag='"+binding['releaseTag']+"';")=='0',
            'Migrations started before bound recovery')
    require(checksums(profile,api)==record['tableChecksums'],'Bound preparation database changed')
    flags=api['remote'].sql(profile,'SELECT @@global.read_only,@@global.super_read_only;')
    require(flags in ('1\t1','1\t0','0\t0'),'Unexpected database fence state')
    if flags!='0\t0':
        api['remote'].sql(profile,'SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;')
    api['check_fence'](profile)
    value.update(recoveryFenceReleasedAt=now());save(profile,value)


def released(profile,binding):
    value,_=load(profile,binding)
    require(value['status'] in ('deploying','released'),'Preparation was not consumed by deployment')
    if value['status']=='released':
        return
    value.update(status='released',releasedAt=now());save(profile,value)


def released_after_recovery(profile, record, receipt):
    """Release only a consumed reservation after its original recovery opened."""
    binding = record.get('preparation')
    if not binding:
        return None
    require(receipt.get('phase') == 'opened' and receipt.get('status') == 'succeeded'
            and receipt.get('originalJobId') == record['jobId']
            and receipt.get('releaseTag') == record['releaseTag']
            and receipt.get('packageSha256') == record['packageSha256']
            and receipt.get('originFingerprint') == record['origin']['fingerprint'],
            'Opened recovery does not match the consumed preparation')
    value, _ = load(profile, binding)
    require(value.get('deploymentJobId') == record['jobId']
            and value.get('status') in ('deploying', 'released')
            and value.get('recoveryJobId') in (None, receipt['jobId']),
            'Recovered preparation reservation belongs to another operation')
    proof = dict(preparation=binding, status='released', originalJobId=record['jobId'],
                 recoveryJobId=receipt['jobId'])
    value.update(status='released', releasedAt=value.get('releasedAt') or now(),
                 recoveryJobId=receipt['jobId'], recoveryRelease=proof)
    save(profile, value)
    return proof
