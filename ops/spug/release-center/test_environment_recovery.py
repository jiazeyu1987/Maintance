"""Verified recovery proof for a failed test publish, bound to its source job."""
from executor import require


def make_test_environment_recovery_proof(original, recovery_job, observed, receipt):
    require(isinstance(original, dict) and original.get('action') == 'publish-test'
            and original.get('target') == 'test'
            and original.get('status') in ('failed', 'interrupted')
            and not original.get('resolution'),
            'Unresolved failed test publish job required for recovery proof')
    require(isinstance(recovery_job, dict) and recovery_job.get('action') == 'accept-recovery'
            and recovery_job.get('target') == 'test'
            and recovery_job.get('releaseTag') == original.get('releaseTag')
            and recovery_job.get('originalDeploymentJobId') == original.get('id')
            and recovery_job.get('originalRequestId') == original.get('requestId')
            and recovery_job.get('payload', {}).get('jobId') == original.get('id'),
            'Recovery acceptance is not bound to the original test publish job')
    origin = original.get('originState')
    require(isinstance(origin, dict) and all(origin.get(key) is not None for key in
            ('releaseTag', 'images', 'schemaSha256', 'ledgerSha256', 'fingerprint')),
            'Recorded pre-publish test origin is incomplete')
    require(isinstance(observed, dict)
            and observed.get('releaseTag') == origin['releaseTag']
            and observed.get('images') == origin['images']
            and observed.get('schemaSha256') == origin['schemaSha256']
            and observed.get('ledgerSha256') == origin['ledgerSha256']
            and observed.get('fingerprint') == origin['fingerprint']
            and observed.get('maintenance') is False
            and observed.get('backendHealth', {}).get('status') == 'UP'
            and observed.get('frontendHttpStatus') == 200,
            'Observed test environment does not match the open pre-publish baseline')
    expected_recovery_id = recovery_job.get('recoveryJobId') or recovery_job.get('payload', {}).get('recoveryJobId')
    opening_job_id = receipt.get('confirmedByJobId') or receipt.get('openingJobId')
    require(isinstance(expected_recovery_id, str) and expected_recovery_id == receipt.get('jobId')
            and receipt.get('originalJobId') == original.get('id')
            and receipt.get('phase') == 'opened'
            and opening_job_id == recovery_job.get('id'),
            'Recovery receipt does not confirm opening the original test baseline')
    require(isinstance(original.get('requestId'), str) and original.get('requestId')
            and isinstance(original.get('releaseTag'), str) and original.get('releaseTag'),
            'Original publish request and release identities required')
    receipt_summary = {key: receipt[key] for key in ('jobId', 'originalJobId', 'phase')}
    receipt_summary['confirmedByJobId'] = opening_job_id
    return dict(version='TestEnvironmentRecovery/v1', status='recovered', target='test',
                releaseTag=original['releaseTag'], requestId=original['requestId'],
                baselineRestored=True, recoveryJobId=recovery_job['id'],
                receipt=receipt_summary)
