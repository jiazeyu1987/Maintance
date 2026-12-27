"""Authenticated release executor client for the Spug protection workflow."""
import datetime as dt
import hashlib
import hmac
import json
import re
import secrets
import threading
import time

from release_http import read_response
from release_order import deployment_block, production_recovery_block


def require(ok, code):
    if not ok:
        raise ValueError(code)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False,
                      ensure_ascii=False).encode('utf-8')


def mac(key, direction, data):
    return hmac.new(bytes.fromhex(key), direction + b'\0' + raw(data), hashlib.sha256).hexdigest()


def sign(payload, key):
    body = dict(payload=payload, nonce=secrets.token_hex(24), issuedAt=int(time.time()))
    return dict(body, signature=mac(key, b'production-request-v1', body))


def settings(config):
    policy = config.get('productionRecoveryBridge')
    age = config.get('productionRecoveryProofMaxAgeSeconds')
    require(type(policy) is dict and set(policy) == {'origin', 'bridgeKey', 'sourceConfigRef', 'targetFingerprint'}
            and type(age) is int and age > 0, 'PRODUCTION_RECOVERY_CONFIGURATION_REQUIRED')
    require(all(isinstance(policy[k], str) and re.fullmatch('[0-9a-f]{64}', policy[k])
                for k in ('bridgeKey','targetFingerprint'))
            and re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}', str(policy['origin']))
            and 1024 <= int(policy['origin'].rsplit(':',1)[1]) <= 65535
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}', str(policy['sourceConfigRef']))
            and isinstance(policy['sourceConfigRef'],str), 'PRODUCTION_RECOVERY_CONFIGURATION_INVALID')
    return policy


def exchange(policy, payload):
    envelope = sign(payload, policy['bridgeKey'])
    code, data = read_response(policy['origin'], '/internal/production-recovery', 'POST',
        raw(envelope), {'Content-Type':'application/json'}, time.monotonic()+20, 512*1024)
    require(code == 200, 'PRODUCTION_RECOVERY_BRIDGE_REFUSED')
    response = json.loads(data)
    signature = response.pop('signature')
    require(hmac.compare_digest(signature, mac(policy['bridgeKey'], b'production-response-v1', response))
            and response['requestSignature'] == envelope['signature'], 'PRODUCTION_RECOVERY_RESPONSE_INVALID')
    if response.get('errorCode'):
        raise ValueError(response['errorCode'])
    return response['result']


def environments(config, registered):
    """The preparation host is distinct from any upgrade rehearsal registered in state."""
    try:
        policy=settings(config)
    except ValueError:
        return registered
    def authenticate(proof,seal):
        return isinstance(seal,str) and hmac.compare_digest(seal,mac(policy['bridgeKey'], b'production-proof-v1',proof))
    return dict(registered, rehearsal=dict(fingerprint=policy['targetFingerprint']),
                productionRecoverySource=policy['sourceConfigRef'],productionRecoveryAuthenticator=authenticate)


def rejected(row):
    return row.get('state')=='FAILED' and row.get('admissionRejected') is True


def active(state):
    for package in state['packages']:
        row = package.get('productionRecoveryWorkflow')
        if row and row.get('state') != 'PASSED' and not rejected(row):
            return row
    return None


def admission(config, state, package, observed=None):
    """Return (block, selection). Only local operator config can select optional checks."""
    from intruoyi_runtime import release_workflow
    registered = state['environments'] if observed is None else observed
    prod = registered.get('prod') or {}
    choice = config.get('productionRecoverySelection')
    if isinstance(choice, dict) and choice.get('mode') == 'skip-validation':
        policy = release_workflow(config)
        expected = dict(mode='skip-validation', releaseTag=package.get('releaseTag'),
                        packageSha256=package.get('packageSha256'), manifestSha256=package.get('manifestSha256'),
                        sourceReleaseTag=prod.get('releaseTag'), sourceFingerprint=prod.get('fingerprint'),
                        normalBackupRef=choice.get('normalBackupRef'))
        if (choice == expected and policy and policy['productionRecovery'] == 'external'
                and all(isinstance(value, str) and value.strip() for value in expected.values())
                and all(re.fullmatch('[0-9a-f]{64}', expected[k])
                        for k in ('packageSha256', 'manifestSha256', 'sourceFingerprint'))
                and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', expected['normalBackupRef'])
                and package.get('stage') == 'tested' and not package.get('baseline') and not package.get('abandoned')
                and (registered.get('test') or {}).get('releaseTag') == package['releaseTag']
                and prod.get('maintenance') is False and not prod.get('maintenanceUnknown')
                and not package.get('productionRecovery') and not package.get('productionRecoveryWorkflow')
                and not active(state)):
            return None, expected
    return production_recovery_block(package, environments(config, registered),
        max_age_seconds=config.get('productionRecoveryProofMaxAgeSeconds')), None


def check_candidate(executor, package):
    registered = executor.state['environments']
    reason = deployment_block('promote-prod', package, registered)
    require(not reason, reason)
    require(not package.get('baseline') and not package.get('abandoned')
            and package['stage'] in ('tested','rehearsal-passed')
            and registered['test']['releaseTag'] == package['releaseTag']
            and executor.technical_passed(package,'test'), 'PRODUCTION_TESTED_CANDIDATE_REQUIRED')
    prod = registered['prod']
    require(prod.get('maintenance') is False and not prod.get('maintenanceUnknown')
            and re.fullmatch('[a-f0-9]{64}', prod.get('fingerprint') or '')
            and not any(env.get('recoveryPending') for env in registered.values()),
            'PRODUCTION_ORIGIN_NOT_READY')


def submit(executor, payload, actor):
    from executor import stamp
    policy = settings(executor.c)
    require(isinstance(actor,str) and re.fullmatch('[1-9][0-9]{0,15}',actor), 'SPUG_ACTOR_REQUIRED')
    step = payload.get('step')
    fields = {'start':{'backupKind'},'refresh':{'workflowId'},'confirm':{'workflowId','planDigest'}}
    require(step in fields and set(payload) == {'requestId','applicationId','releaseTag','step'} | fields[step],
            'PRODUCTION_RECOVERY_REQUEST_INVALID')
    with executor.lock:
        existing = next((j for j in executor.state['jobs'] if j.get('requestId')==payload['requestId']),None)
        if existing:
            require(existing['payload']==payload and existing['action']=='production-recovery',
                    'Request ID binding mismatch')
            return existing
        def syncing(j):
            return (step=='refresh' and j['action']=='production-recovery'
                    and j.get('workflowId')==payload['workflowId'] and j.get('releaseTag')==payload['releaseTag'])
        require(not any(j['status']=='running' or (j['status']=='interrupted' and not j.get('resolution') and not syncing(j))
                        for j in executor.state['jobs']), 'RELEASE_OPERATION_PENDING')
        package,_ = executor.manifest(payload['releaseTag'])
        check_candidate(executor, package)
        require(not any(executor.failed_task_blocks(j,'promote-prod',payload,package)
                        for j in executor.state['jobs']), 'RELEASE_UNRESOLVED_FAILURE')
        current = package.get('productionRecoveryWorkflow')
        if step == 'start':
            require(payload['backupKind'] in ('FULL','INCREMENTAL') and not active(executor.state),
                    'PRODUCTION_WORKFLOW_CONFLICT')
            if current and not rejected(current):
                require(dt.datetime.fromisoformat(package['productionRecovery']['expiresAt'].replace('Z','+00:00'))
                        <= dt.datetime.now(dt.timezone.utc), 'PRODUCTION_PROOF_STILL_VALID')
            identity = 'prod-'+secrets.token_hex(16)
        else:
            require(current and current['workflowId']==payload['workflowId']
                    and current['state']!='PASSED', 'PRODUCTION_WORKFLOW_CHANGED')
            identity = current['workflowId']
            if step == 'confirm':
                require(current['state']=='AWAITING_CONFIRMATION'
                        and current['preview']['planDigest']==payload['planDigest'],
                        'PRODUCTION_PREVIEW_CHANGED')
        job = dict(id='JOB-'+secrets.token_hex(5), requestId=payload['requestId'],
                   action='production-recovery', payload=payload, releaseTag=package['releaseTag'],
                   actor=actor, status='running', createdAt=stamp(), logs=[], workflowId=identity)
        executor.state['jobs'].insert(0,job)
        executor.save()
        executor.worker=threading.Thread(target=executor.execute,args=(job,),daemon=True)
        executor.worker.start()
        return job


def execute(executor, job):
    from executor import stamp
    policy = settings(executor.c)
    payload = job['payload']
    package,_ = (executor.package if payload['step']=='start' else executor.manifest)(job['releaseTag'])
    check_candidate(executor, package)
    source = executor.state['environments']['prod']['fingerprint']
    if payload['step'] != 'refresh':
        require(executor.fingerprint('prod')==source,'PRODUCTION_BASELINE_CHANGED')
    binding = dict(workflowId=job['workflowId'],sourceConfigRef=policy['sourceConfigRef'],
                   sourceFingerprint=source,targetFingerprint=policy['targetFingerprint'],
                   **{k:package[k] for k in ('releaseTag','packageSha256','manifestSha256')})
    body = dict(binding,applicationId=executor.c['applicationId'],actor=int(job['actor']),
                maxAgeSeconds=executor.c['productionRecoveryProofMaxAgeSeconds'],step=payload['step'])
    if payload['step']=='start':
        body['backupKind']=payload['backupKind']
        previous=package.get('productionRecoveryWorkflow')
        if previous:
            package.setdefault('productionRecoveryHistory',[]).append(
                dict(workflow=previous,proof=package.get('productionRecovery'),seal=package.get('productionRecoverySeal')))
        package.pop('productionRecoverySeal',None)
        package.pop('productionRecovery',None)
        package['productionRecoveryWorkflow']=dict(binding,state='STARTING',backupKind=payload['backupKind'])
        executor.save()
    elif payload['step']=='confirm':
        body['planDigest']=payload['planDigest']
    row = package['productionRecoveryWorkflow']
    require(all(row[k]==v for k,v in binding.items()),'PRODUCTION_WORKFLOW_BINDING_CHANGED')
    try:
        result=exchange(policy,body)
        view=result['workflow']
        require(all(view[k]==v for k,v in binding.items()) and view['backupKind']==row['backupKind'],
                'PRODUCTION_WORKFLOW_RESPONSE_CHANGED')
        verified = view['state']=='PASSED'
        if verified:
            proof=result['proof']
            require(all(proof[k]==v for k,v in binding.items())
                    and proof['targetConfigRef']==view['targetConfigRef']
                    and proof['backup']['backupKind']==row['backupKind']
                    and proof['backup']['operationId']==view['backupOperationId']
                    and proof['restore']['operationId']==view['restoreOperationId'],
                    'PRODUCTION_PROOF_BINDING_CHANGED')
            seal=mac(policy['bridgeKey'], b'production-proof-v1',proof)
            reason=production_recovery_block(dict(package,productionRecovery=proof,productionRecoveryWorkflow=view,productionRecoverySeal=seal),
                environments(executor.c,executor.state['environments']),max_age_seconds=body['maxAgeSeconds'])
            require(reason is None,reason)
            require(executor.fingerprint('prod')==source,'PRODUCTION_BASELINE_CHANGED')
        with executor.lock:
            if verified:
                package['productionRecovery']=proof
                package['productionRecoverySeal']=seal
            package['productionRecoveryWorkflow']=view
            failed=view['state'] in ('FAILED','UNKNOWN')
            job.update(status='failed' if failed else 'succeeded',finishedAt=stamp(),
                       result=dict(workflowId=view['workflowId'], state=view['state']))
            if failed:
                job['error']=view['errorCode']
                if rejected(view):
                    job['resolution']=dict(decision='rejected-before-reservation',time=stamp())
            else:
                for previous in executor.state['jobs']:
                    if (previous.get('workflowId')==job['workflowId'] and previous['action']==job['action']
                            and previous['status'] in ('failed','interrupted')
                            and previous.get('releaseTag')==job['releaseTag'] and not previous.get('resolution')):
                        previous['resolution']=dict(decision='original-workflow-read',jobId=job['id'],time=stamp())
            executor.save()
    except Exception:
        row.update(state='UNKNOWN',errorCode='PRODUCTION_RECOVERY_SYNC_REQUIRED')
        executor.save()
        raise
