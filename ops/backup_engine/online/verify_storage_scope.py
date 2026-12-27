"""Real MinIO, private standalone Docker Desktop network namespace only."""
from pathlib import Path
import sys
import unittest

from verify_isolated_window import MINIO, service, docker, until

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'spug' / 'release-center'))
import online_storage as storage


class ScopeTests(unittest.TestCase):
    def test_dedicated_writers(self):
        with service(MINIO) as cid:
            docker('exec', cid, 'sh', '-ec', '''
umask 077
mkdir /run/recovery
printf %s "$MINIO_ROOT_USER" > /run/recovery/minio-root-user
printf %s "$MINIO_ROOT_PASSWORD" > /run/recovery/minio-root-password
''')
            until(lambda: storage.mc_run(cid, 'if mc ready --help >/dev/null && mc ls admin >/dev/null; then echo ok; fi', b'').strip() == b'ok')
            storage.mc_run(cid, 'mc mb admin/yudao; mc mb --with-lock admin/' + storage.ARCHIVE, b'')
            accounts = storage.new_accounts()
            storage.provision(cid, accounts)
            storage.verify(cid, accounts)
            script = '''
read -r user
read -r secret
read -r bucket
export MC_HOST_app="http://$user:$secret@127.0.0.1:9000"
if output=$(printf marker | mc pipe "app/$bucket/probe" 2>&1); then
    test "$(mc cat "app/$bucket/probe")" = marker
    echo allowed
else
    case "$output" in
        *"Access Denied"*|*"AccessDenied"*|*"Access Denied."*|*"Insufficient permissions"*|*"Access denied"*) echo denied ;;
        *) exit 2 ;;
    esac
fi
'''
            for role, account in accounts.items():
                for scope, bucket in storage.BUCKETS.items():
                    data = ('%s\n%s\n%s\n' % (account['user'], account['secret'], bucket)).encode()
                    outcome = storage.mc_run(cid, script, data).strip()
                    self.assertEqual(outcome, b'allowed' if role == scope else b'denied')
