"""TEST58 storage access for controlled online checkpoint builds."""
import json
import os
from pathlib import Path
import re
import secrets
import subprocess


ARCHIVE = 'edhr-protected-storage-20260601'
BUCKETS = {'files': 'yudao', 'archive': ARCHIVE}
FLAG = 'INTRUOYI_RELEASE_CHECKPOINT_TARGET'
FILES = 'INTRUOYI_CHECKPOINT_FILES_'


def require(check):
    if not check:
        raise ValueError('TEST attachment identity or scope mismatch')


def validate(profile):
    require(profile.get('environment') == 'test' and profile.get('host') == '172.30.30.58'
            and profile.get('entryUrl') == 'http://172.30.30.58:8081'
            and profile.get('minio') == 'brlab-prod57-nas-test58-20261020-r3-minio'
            and set(profile.get('minioBuckets', [])) == set(BUCKETS.values())
            and profile.get('acceptanceNetwork') == 'brlab-prod57-nas-test58-20261020-r1-net')


def policies():
    result = {}
    for role, name in BUCKETS.items():
        arn = 'arn:aws:s3:::' + name
        operations = ['GetObject', 'PutObject', 'AbortMultipartUpload', 'ListMultipartUploadParts']
        if role == 'files':
            operations.append('DeleteObject')
        else:
            operations += ['GetObjectVersion', 'PutObjectRetention', 'PutObjectLegalHold',
                           'GetObjectRetention', 'GetObjectLegalHold']
        result[role] = {'Version': '2012-10-17', 'Statement': [
            {'Effect': 'Allow', 'Action': ['s3:GetBucketLocation', 's3:ListBucket'], 'Resource': [arn]},
            {'Effect': 'Allow', 'Action': ['s3:' + x for x in operations], 'Resource': [arn + '/*']}]}
    return result


def new_accounts():
    return {role: dict(user='test58-' + role + '-' + secrets.token_hex(8),
                       secret=secrets.token_hex(20)) for role in BUCKETS}


def bind(values, accounts):
    env = dict(v.split('=', 1) for v in values)
    require(len(env) == len(values) and env.get('EDHR_S3_BUCKET') == ARCHIVE
            and env.get('EDHR_S3_ENDPOINT') == 'http://172.29.235.23:9000'
            and env.get('EDHR_S3_ACCESS_KEY') and env.get('EDHR_S3_SECRET_KEY'))
    for role in BUCKETS:
        require(re.fullmatch('test58-' + role + '-[a-f0-9]{16}', accounts[role]['user'])
                and re.fullmatch('[a-f0-9]{40}', accounts[role]['secret']))
    require(accounts['archive']['secret'] != accounts['files']['secret'])
    desired = {FLAG: 'test58', FILES+'USER': accounts['files']['user'],
               FILES+'SECRET': accounts['files']['secret'],
               'EDHR_S3_ACCESS_KEY': accounts['archive']['user'],
               'EDHR_S3_SECRET_KEY': accounts['archive']['secret']}
    if any(k == FLAG or k.startswith(FILES) for k in env):
        require(all(env.get(k) == v for k, v in desired.items()))
    env.update(desired)
    return [k + '=' + v for k, v in env.items()]


def mc_run(cid, script, inputs):
    require(re.fullmatch('[0-9a-f]{64}', cid))
    # The command text contains no credential values. mc writes only to an owned tmpfs directory.
    prelude = """
set -eu
umask 077
export MC_CONFIG_DIR=$(mktemp -d /dev/shm/test58.XXXXXXXX)
test -n "$MC_CONFIG_DIR"
trap 'rm -rf -- "$MC_CONFIG_DIR"' EXIT
export MC_HOST_admin="http://$(cat /run/recovery/minio-root-user):$(cat /run/recovery/minio-root-password)@127.0.0.1:9000"
"""
    result = subprocess.run(['docker', 'exec', '-i', cid, 'sh', '-ec', prelude + script],
                            input=inputs, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if result.returncode:
        raise ValueError('TEST storage command rejected; inspect provisioning state')
    return result.stdout


def provision(cid, accounts):
    for role, document in policies().items():
        account = accounts[role]
        packet = (account['user'] + '\n' + account['secret'] + '\n' + json.dumps(document)).encode()
        mc_run(cid, """
read -r user
read -r secret
cat > "$MC_CONFIG_DIR/policy.json"
mc admin user list admin --json > "$MC_CONFIG_DIR/users.json"
mc admin policy list admin --json > "$MC_CONFIG_DIR/policies.json"
case "$(cat "$MC_CONFIG_DIR/users.json" "$MC_CONFIG_DIR/policies.json")" in
  *"$user"*) exit 1 ;;
esac
mc admin policy create admin "$user" "$MC_CONFIG_DIR/policy.json"
mc admin user add admin "$user" "$secret"
mc admin policy attach admin "$user" --user "$user"
""", packet)


def verify(cid, accounts):
    for role, document in policies().items():
        account = accounts[role]
        packet = (account['user'] + '\n' + account['secret'] + '\n' + BUCKETS[role] + '\n').encode()
        raw = mc_run(cid, """
read -r user
read -r secret
read -r bucket
export MC_HOST_writer="http://$user:$secret@127.0.0.1:9000"
mc stat writer/"$bucket" >/dev/null
mc admin user info admin "$user" --json
mc admin policy info admin "$user" --policy-file "$MC_CONFIG_DIR/observed.json" >/dev/null
cat "$MC_CONFIG_DIR/observed.json"
""", packet)
        info, content = raw.split(b'\n', 1)
        record = json.loads(info)
        require(record['userStatus'] == 'enabled' and record['policyName'] == account['user']
                and not record.get('memberOf'))
        actual = json.loads(content)
        def scope(doc):
            require(doc['Version'] == '2012-10-17' and len(doc['Statement']) == 2)
            return sorted((r['Effect'], tuple(sorted(r['Resource'])), tuple(sorted(r['Action'])))
                          for r in doc['Statement'] if not r.get('Condition'))
        require(scope(document) == scope(actual))


def enabled(profile, commit):
    approved = profile.get('onlineCheckpointCommits', [])
    if not approved and isinstance(approved, list):
        return False
    validate(profile)
    require(isinstance(approved, list) and all(isinstance(v, str) and
            re.fullmatch('[0-9a-f]{40}', v) for v in approved))
    return commit in approved


def without_checkpoint(values):
    return [v for v in values if v.partition('=')[0] not in (FLAG, FILES+'USER', FILES+'SECRET')]


def accounts_path(profile):
    validate(profile)
    base = Path(profile['stagingRoot']) / '.online-test'
    require(base.is_absolute() and base.resolve() == base and base.stat().st_uid == 0
            and base.stat().st_mode & 0o077 == 0)
    return base / 'storage-accounts.private.json'


def configure(api, profile, candidate, config, *, allow_create=True):
    if not enabled(profile, candidate['gitCommit']):
        config['Env'] = without_checkpoint(config['Env'])
        return
    path = accounts_path(profile)
    info = api['remote'].inspect(profile['minio'])
    cid = info['Id']
    require(info['State']['Running'] and
            info['NetworkSettings']['Networks'][profile['acceptanceNetwork']]['IPAddress'] == '172.29.235.23'
            and info['Config']['Image'].startswith(('quay.io/minio/minio:', 'sha256:')))
    for name in ['user', 'password']:
        require(len([v for v in info['Mounts'] if v['Destination'] == '/run/recovery/minio-root-' + name
                     and not v['RW']]) == 1)
    if not os.path.lexists(str(path)):
        require(allow_create)
        accounts = new_accounts()
        bind(config['Env'], accounts)
        api['private_json'](path, dict(minio=cid, accounts=accounts))
        provision(cid, accounts)
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == 0
            and path.stat().st_nlink == 1 and path.stat().st_mode & 0o777 == 0o600)
    document = json.loads(path.read_text('utf-8'))
    require(document['minio'] == cid)
    accounts = document['accounts']
    private = bind(config['Env'], accounts)
    verify(cid, accounts)
    config['Env'] = private
