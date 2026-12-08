"""Bind deployment attempts without overwriting original recovery evidence."""
from executor import require
from pathlib import PurePosixPath


def bind_attempt_roots(executor, job):
    """A retry keeps old recovery files untouched and owns a new staging root."""
    if 'runtimeStagingRoots' in job:
        return
    roots = {}
    original_id = job.get('originalDeploymentJobId') or job.get('originalTaskId') or job.get('payload', {}).get('jobId')
    original = next((j for j in executor.state['jobs'] if j['id'] == original_id), None)
    if original:
        roots.update(original.get('runtimeStagingRoots', {}))
    else:
        package = next((p for p in executor.state['packages'] if p['releaseTag'] == job.get('releaseTag')), None)
        for env in ('test', 'rehearsal', 'prod', 'backup'):
            deployment = (package or {}).get('outcomes', {}).get(env, {}).get('deployment', {})
            owner = next((j for j in executor.state['jobs'] if j['id'] == deployment.get('jobId')), {})
            roots.update(owner.get('runtimeStagingRoots', {}))
    if job['action'] == 'promote-prod':
        # The production workflow can return to its tested package after a
        # verified restoration. Every new deployment owns its receipts, even
        # when the UI does not use an explicit retry action.
        roots['prod'] = str(PurePosixPath(executor.c['targets']['prod']['stagingRoot']) / 'attempts' / job['id'])
    if job['action'] == 'promote-backup' and job.get('payload', {}).get('retryOf'):
        roots['backup'] = str(PurePosixPath(executor.c['targets']['backup']['stagingRoot']) / 'attempts' / job['id'])
    if job['action'] == 'publish-test' and job.get('payload', {}).get('retryOf'):
        roots['test'] = str(PurePosixPath(executor.c['targets']['test']['stagingRoot']) / 'attempts' / job['id'])
    job['runtimeStagingRoots'] = roots
    executor.save()


def validate_retry(executor, package, original_id):
    original = next((j for j in executor.state['jobs'] if j['id'] == original_id), None)
    require(original and original['action'] == 'promote-backup' and original.get('target') == 'backup'
            and original['releaseTag'] == package['releaseTag'] and original['status'] in ('failed', 'interrupted'),
            'Select the original failed backup deployment for this immutable package')
    require(original.get('resolution'), 'Inspect/reconcile or restore the original backup task before retry')
    require(package['stage'] in ('prod-accepted', 'backup-restored'),
            'Backup is installed or awaiting acceptance; do not redeploy it')
    if original.get('effectsStarted'):
        require(original['resolution']['decision'] == 'restored'
                and package.get('outcomes', {}).get('backup', {}).get('recovery', {}).get('status') == 'accepted',
                'Partial backup deployment requires verified recovery and recovery acceptance first')
    require(executor.state['environments']['prod']['releaseTag'] == package['releaseTag']
            and package.get('outcomes', {}).get('prod', {}).get('acceptance', {}).get('status') == 'passed'
            and executor.state['environments']['prod'].get('maintenance') is False,
            'Only the currently accepted open production package can be retried on backup')


def available(state, package):
    for job in state['jobs']:
        if (job['action'] == 'promote-backup' and job.get('target') == 'backup'
                and job.get('releaseTag') == package['releaseTag'] and job['status'] in ('failed', 'interrupted')
                and job.get('resolution') and package['stage'] in ('prod-accepted', 'backup-restored')):
            return job['id']
    return None


def test_retry_available(state, package):
    original = next((j for j in state['jobs'] if j['action'] == 'publish-test' and j.get('target') == 'test'
                     and j.get('releaseTag') == package['releaseTag']), None)
    if (original and original['status'] in ('failed','interrupted') and original.get('resolution')
            and package['stage'] == 'built' and not package.get('abandoned')):
        return original['id']
    return None


def validate_test_retry(executor, package, original_id):
    require(test_retry_available(executor.state, package) == original_id, 'Select the latest reconciled test deployment for this original package')
    original = next(j for j in executor.state['jobs'] if j['id'] == original_id)
    if original.get('effectsStarted'):
        if original['resolution'].get('decision')=='preparation-aborted':
            from intruoyi_executor import validate_origin
            binding=original.get('testPreparationBinding')
            result=original.get('preparationAbortResult',{})
            require(binding and binding==package.get('testPreparation') and result.get('preparation')==binding
                    and result.get('status')=='aborted','Test retry preparation cancellation binding differs')
            owner=executor.test_preparation_owner(binding)
            require(owner['testPreparation'].get('status')=='aborted'
                    and owner['testPreparation'].get('abortResult')==result
                    and owner.get('resolution',{}).get('jobId')==original['resolution'].get('jobId'),
                    'Test retry requires the verified original preparation cancellation')
            observation=validate_origin(result['observation'])
            require(observation.get('maintenance') is False and observation.get('readOnly')==
                    dict(read_only=False,super_read_only=False),'Test retry preparation origin was not reopened')
            return
        evidence = original['resolution'].get('recoveryEvidence', {})
        require(evidence.get('recoveryKind') == 'capture-not-sealed' and evidence.get('restored') is True
                and evidence.get('databaseRestored') is False, 'Test retry requires verified capture-only restoration')
