"""External package identity checks for an app initiated test publish."""
import re

from executor import require


def validate_expected_test_publish(state, payload):
    build_id = payload.get('expectedBuildJobId')
    package_sha = payload.get('expectedExternalPackageSha256')
    manifest_sha = payload.get('expectedExternalManifestSha256')
    require(isinstance(build_id, str) and re.fullmatch(r'JOB-[a-f0-9]{10}', build_id),
            'Expected build job identity required')
    require(isinstance(package_sha, str) and re.fullmatch(r'[a-f0-9]{64}', package_sha),
            'Expected external package SHA required')
    require(isinstance(manifest_sha, str) and re.fullmatch(r'[a-f0-9]{64}', manifest_sha),
            'Expected external manifest SHA required')
    tag = payload.get('releaseTag')
    require(isinstance(tag, str) and re.fullmatch(r'\d{4}(?:-\d{2}){5}', tag),
            'Expected release tag required')
    owners = [row for row in state.get('jobs', []) if row.get('id') == build_id]
    packages = [row for row in state.get('packages', []) if row.get('releaseTag') == tag]
    require(len(owners) == 1 and len(packages) == 1, 'Expected a unique build owner and package')
    owner, package = owners[0], packages[0]
    preparation = owner.get('testPreparation', {})
    binding = preparation.get('binding')
    commit = owner.get('payload', {}).get('commit')
    sync = owner.get('sourceSync')
    require(owner.get('releaseExecutionContract') == 'SpugRuntimeControl/v1'
            and isinstance(commit, str) and re.fullmatch(r'[a-f0-9]{40}', commit)
            and isinstance(sync, dict) and sync.get('status') == 'passed'
            and sync.get('commit') == commit and sync.get('headPreserved') is True,
            'Expected external build with approved source proof')
    require(owner.get('action') == 'build-release' and owner.get('status') == 'succeeded'
            and owner.get('releaseTag') == tag and package.get('stage') == 'built'
            and package.get('baseline') is not True,
            'Expected successful candidate build owner required')
    require(preparation.get('status') == 'prepared' and isinstance(binding, dict)
            and binding.get('version') == 'TestBuildPreparation/v1'
            and binding.get('buildJobId') == build_id and binding.get('releaseTag') == tag
            and binding.get('gitCommit') == commit,
            'Expected build preparation binding is not ready')
    require(package.get('testPreparation') == binding, 'Candidate package preparation binding differs')
    sealed = owner.get('sealedPackage', {})
    require(sealed.get('releaseTag') == tag and sealed.get('gitCommit') == commit
            and sealed.get('packageSha256') == package_sha and sealed.get('manifestSha256') == manifest_sha
            and package.get('packageSha256') == package_sha and package.get('manifestSha256') == manifest_sha
            and package.get('gitCommit') == commit,
            'Candidate package SHA or frozen commit differs')
    return dict(version=binding['version'], buildJobId=build_id, releaseTag=tag,
                gitCommit=commit, packageSha256=package_sha, manifestSha256=manifest_sha)


def validate_publish_request(state, payload, package):
    """Require immutable external binding for packages owned by runtime-control."""
    expected_keys = ('expectedBuildJobId', 'expectedExternalPackageSha256',
                     'expectedExternalManifestSha256')
    has_expected = any(key in payload for key in expected_keys)
    binding = package.get('testPreparation') if isinstance(package, dict) else None
    external_owners = [row for row in state.get('jobs', [])
                       if row.get('action') == 'build-release'
                       and row.get('releaseTag') == package.get('releaseTag')
                       and row.get('releaseExecutionContract') == 'SpugRuntimeControl/v1']
    if external_owners:
        require(len(external_owners) == 1, 'External preparation build owner is ambiguous')
        require(all(key in payload for key in expected_keys),
                'Externally controlled preparation requires complete package binding')
        resolved = validate_expected_test_publish(state, payload)
        require(resolved['buildJobId'] == external_owners[0]['id']
                and resolved['releaseTag'] == package.get('releaseTag')
                and isinstance(binding, dict)
                and external_owners[0].get('testPreparation', {}).get('binding') == binding,
                'Externally controlled preparation owner differs')
        return resolved
    require(not has_expected, 'External publish requires a runtime-control build owner')
    return None


def validate_persisted_publish_binding(state, job):
    """Revalidate a publish job's immutable external identity before worker effects."""
    require(isinstance(job, dict) and job.get('action') == 'publish-test',
            'Persisted publish job required')
    payload = job.get('payload')
    expected = validate_expected_test_publish(state, payload if isinstance(payload, dict) else {})
    persisted = job.get('externalPackageBinding')
    require(isinstance(persisted, dict)
            and persisted == dict(buildJobId=expected['buildJobId'],
                                  packageSha256=expected['packageSha256'],
                                  manifestSha256=expected['manifestSha256'],
                                  releaseTag=expected['releaseTag']),
            'Persisted external publish binding is missing or changed')
    return expected
