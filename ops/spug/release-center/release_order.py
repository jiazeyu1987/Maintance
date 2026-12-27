"""Normal deployment ordering, independent of explicit task recovery."""
import datetime
import hashlib
import json
import re


DEPLOYMENT_TARGETS = {'publish-test': 'test', 'promote-prod': 'prod', 'promote-backup': 'backup'}
TARGET_NAMES = {'test': '测试服', 'prod': '正式服', 'backup': '备用服'}


def _utc_timestamp(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(datetime.timezone.utc)


def _is_sha256(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def production_recovery_digest(proof):
    """Canonical digest used to detect edits to the persisted recovery evidence."""
    material = {key: value for key, value in proof.items() if key != 'evidenceDigest'}
    encoded = json.dumps(material, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def production_recovery_block(package, environments, now=None, max_age_seconds=None):
    """Validate the server-persisted, release-bound pre-promotion restore proof."""
    proof = package.get('productionRecovery')
    def blocked(reason):
        return 'PRODUCTION_RECOVERY_REQUIRED：' + reason

    if not isinstance(proof, dict) or proof.get('version') != 'ProductionRecoveryProof/v1' or proof.get('status') != 'PASSED':
        return blocked('正式服恢复演练证据尚未通过。')
    authenticate=environments.get('productionRecoveryAuthenticator')
    if not callable(authenticate) or not authenticate(proof,package.get('productionRecoverySeal')):
        return blocked('缺少可信工作流配置或正式恢复证明验签失败。')
    if 'workflowId' not in proof:
        return blocked('缺少正式恢复工作流编号。')
    else:
        workflow=package.get('productionRecoveryWorkflow')
        identity=proof.get('workflowId')
        if (not isinstance(workflow,dict) or workflow.get('state')!='PASSED'
                or not isinstance(identity,str) or not re.fullmatch('prod-[a-f0-9]{32}',identity)
                or not environments.get('productionRecoverySource')
                or environments['productionRecoverySource']!=proof.get('sourceConfigRef')
                or any(workflow.get(k)!=proof.get(k) for k in
                       ('releaseTag','packageSha256','manifestSha256','workflowId','targetConfigRef',
                        'sourceConfigRef','targetFingerprint','sourceFingerprint'))):
            return blocked('服务端工作流与晋级证明绑定不一致。')
        for role in ('backup','cleanup','restore'):
            item=proof.get(role)
            expected=identity+'-'+role
            if not isinstance(item,dict) or item.get('operationId')!=expected or workflow.get(role+'OperationId')!=expected:
                return blocked('子操作未绑定同一演练工作流。')
        if workflow.get('backupKind')!=proof['backup'].get('backupKind'):
            return blocked('保护点类型与工作流不一致。')
    if (not _is_sha256(proof.get('evidenceDigest'))
            or production_recovery_digest(proof) != proof.get('evidenceDigest')):
        return blocked('正式服恢复演练证据摘要缺失或不匹配。')
    if type(max_age_seconds) is not int or max_age_seconds <= 0:
        return blocked('正式服恢复演练有效期策略未配置。')
    for key, expected in (('releaseTag', package.get('releaseTag')),
                          ('packageSha256', package.get('packageSha256')),
                          ('manifestSha256', package.get('manifestSha256')),
                          ('sourceFingerprint', environments.get('prod', {}).get('fingerprint')),
                          ('targetFingerprint', environments.get('rehearsal', {}).get('fingerprint'))):
        if key == 'releaseTag':
            valid = isinstance(expected, str) and bool(expected) and proof.get(key) == expected
        else:
            valid = _is_sha256(expected) and proof.get(key) == expected and _is_sha256(proof.get(key))
        if not valid:
            return blocked('发布包、正式来源或隔离目标身份与证据不一致。')
    if not isinstance(proof.get('targetConfigRef'), str) or not proof['targetConfigRef']:
        return blocked('隔离目标必须使用固定注册引用。')
    clock = now or datetime.datetime.now(datetime.timezone.utc)
    created = _utc_timestamp(proof.get('createdAt'))
    expires = _utc_timestamp(proof.get('expiresAt'))
    if (not created or not expires or created > clock or expires <= clock or expires <= created
            or (clock-created).total_seconds() > max_age_seconds
            or (expires-created).total_seconds() > max_age_seconds):
        return blocked('恢复演练证据缺失有效时间或已经过期。')

    backup = proof.get('backup')
    if (not isinstance(backup, dict) or backup.get('state') != 'SUCCEEDED' or not backup.get('operationId')
            or backup.get('sourceFingerprint') != proof.get('sourceFingerprint')):
        return blocked('正式服保护点操作没有成功终态。')
    backup_completed = _utc_timestamp(backup.get('completedAt'))
    if not backup_completed or backup_completed < created or backup_completed > clock:
        return blocked('正式服保护点缺少有效完成时间。')
    if backup.get('backupKind') not in ('FULL', 'INCREMENTAL'):
        return blocked('正式服保护点类型未显式登记。')
    if (not isinstance(backup.get('recoveryPointRef'), str) or not backup['recoveryPointRef']
            or not _is_sha256(backup.get('chainDigest')) or not _is_sha256(backup.get('manifestDigest'))):
        return blocked('正式服保护点或恢复链摘要不完整。')
    if backup['chainDigest'] != proof.get('chainDigest'):
        return blocked('正式服保护点与演练绑定的恢复链不同。')
    if backup['backupKind'] == 'FULL':
        if backup.get('parentChainRef') not in (None, ''):
            return blocked('FULL 保护点不能引用增量父链。')
    elif (not all(isinstance(backup.get(key), str) and backup.get(key)
                  for key in ('baseFullRef', 'parentChainRef', 'generationId'))
          or not _is_sha256(backup.get('planDigest'))):
        return blocked('INCREMENTAL 保护点缺少有效 FULL、父链或服务端计划摘要。')
    archive = backup.get('archiveReadback')
    if (not isinstance(archive, dict) or archive.get('status') != 'PASSED'
            or archive.get('independentAuthenticatedReadback') is not True
            or archive.get('allMembersVerified') is not True
            or archive.get('operationId') != backup.get('operationId')
            or archive.get('chainDigest') != proof['chainDigest']
            or archive.get('manifestDigest') != backup['manifestDigest']):
        return blocked('NAS 独立读回未验证同一完整恢复链。')
    archive_checked = _utc_timestamp(archive.get('checkedAt'))
    if not archive_checked or archive_checked < backup_completed or archive_checked > clock:
        return blocked('NAS 独立读回缺少备份后的有效校验时间。')

    cleanup = proof.get('cleanup')
    if (not isinstance(cleanup, dict) or cleanup.get('confirmed') is not True
            or cleanup.get('protectedResourcesPreserved') is not True
            or cleanup.get('nasAndArchiveExcluded') is not True
            or cleanup.get('sharedMountsExcluded') is not True
            or cleanup.get('unknownOwnershipExcluded') is not True
            or cleanup.get('targetConfigRef') != proof['targetConfigRef']
            or not _is_sha256(cleanup.get('planDigest'))
            or cleanup.get('previewDigest') != cleanup.get('planDigest')
            or cleanup.get('confirmedDigest') != cleanup.get('planDigest')):
        return blocked('隔离目标清理计划未按确认摘要完成或受保护资源未核实。')
    cleanup_confirmed = _utc_timestamp(cleanup.get('confirmedAt'))
    if not cleanup_confirmed or cleanup_confirmed < archive_checked or cleanup_confirmed > clock:
        return blocked('隔离目标清理缺少 NAS 校验后的有效确认时间。')
    restore = proof.get('restore')
    if (not isinstance(restore, dict) or restore.get('state') != 'SUCCEEDED' or not restore.get('operationId')
            or restore.get('recoveryPointRef') != backup['recoveryPointRef']
            or restore.get('chainDigest') != proof['chainDigest']
            or restore.get('targetConfigRef') != proof['targetConfigRef']
            or restore.get('targetFingerprint') != proof.get('targetFingerprint')):
        return blocked('隔离恢复没有使用同一恢复点、链和注册目标成功完成。')
    if restore.get('operationId') == backup.get('operationId'):
        return blocked('备份和恢复必须是各自可追溯的操作。')
    restore_completed = _utc_timestamp(restore.get('completedAt'))
    if not restore_completed or restore_completed < cleanup_confirmed or restore_completed > clock:
        return blocked('隔离恢复缺少清理确认后的有效完成时间。')
    checks = proof.get('checks')
    checked = _utc_timestamp(checks.get('checkedAt')) if isinstance(checks, dict) else None
    if (not checked or checked < restore_completed or checked > clock
            or checks.get('database') != 'PASSED' or checks.get('objects') != 'PASSED'
            or checks.get('versionConfig') != 'PASSED' or checks.get('backendHealth') != 'UP'
            or checks.get('frontendHttpStatus') != 200 or checks.get('keyBusinessPages') != 'PASSED'
            or checks.get('sourceFingerprint') != proof.get('sourceFingerprint')
            or checks.get('targetFingerprint') != proof.get('targetFingerprint')
            or not _is_sha256(checks.get('reportDigest'))
            or (checked-created).total_seconds() > max_age_seconds):
        return blocked('数据库、对象、版本配置、健康或关键业务页面验证证据不完整。')
    if any((stamp-created).total_seconds() > max_age_seconds for stamp in
           (backup_completed, archive_checked, cleanup_confirmed, restore_completed, checked)):
        return blocked('正式服恢复演练时间线超出配置有效期。')
    return None


def release_order(tag):
    if not isinstance(tag, str) or not re.fullmatch(r'\d{4}(?:-\d{2}){5}', tag):
        raise ValueError('版本号必须为北京时间 yyyy-MM-dd-HH-mm-ss')
    return datetime.datetime.strptime(tag, '%Y-%m-%d-%H-%M-%S')


def deployment_block(action, package, environments, *, require_production_recovery=False,
                     max_recovery_age_seconds=None):
    """Return a user-visible reason; missing/invalid ordering evidence blocks."""
    if action not in DEPLOYMENT_TARGETS:
        return None
    if package.get('artifactsPruned'):
        return 'ARTIFACTS_RETIRED：该包产物已退役清理，禁止重新发布，请构建新包。'
    env = DEPLOYMENT_TARGETS[action]
    tag = package.get('releaseTag')
    current = environments.get(env, {}).get('releaseTag')
    try:
        candidate_order, current_order = release_order(tag), release_order(current)
    except ValueError:
        return f'RELEASE_ORDER_UNKNOWN：候选包或{TARGET_NAMES[env]}版本缺失/无效，请先核对版本登记。'
    if candidate_order < current_order:
        return f'STALE_RELEASE：候选包 {tag} 早于{TARGET_NAMES[env]}当前版本 {current}，禁止普通发布覆盖新版本。'
    if candidate_order == current_order:
        return f'RELEASE_ALREADY_DEPLOYED：{TARGET_NAMES[env]}已运行 {tag}；请查看原任务，不要新建重复发布。'
    if env == 'prod' and require_production_recovery:
        recovery = production_recovery_block(package, environments, max_age_seconds=max_recovery_age_seconds)
        if recovery:
            return recovery
    if env == 'backup':
        production = environments.get('prod', {})
        if production.get('releaseTag') != tag:
            return f'PRODUCTION_PACKAGE_CHANGED：备用只能发布正式当前包 {production.get("releaseTag") or "未登记"}，不能发布所选包 {tag}。'
        if production.get('maintenance') is not False or production.get('maintenanceUnknown'):
            return 'PRODUCTION_NOT_OPEN：正式服尚未确认开放业务，不能发布备用服。'
        if package.get('outcomes', {}).get('prod', {}).get('acceptance', {}).get('status') != 'passed':
            return 'PRODUCTION_NOT_ACCEPTED：所选包尚未通过正式业务验收，不能发布备用服。'
    return None


def deployment_blocks(state, *, require_production_recovery=False, max_recovery_age_seconds=None):
    return {package['releaseTag']: {
        action: reason for action in DEPLOYMENT_TARGETS
        if (reason := deployment_block(action, package, state['environments'],
                                       require_production_recovery=require_production_recovery,
                                       max_recovery_age_seconds=max_recovery_age_seconds))
    } for package in state['packages']}
