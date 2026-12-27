"""Use real Git objects, including renames, deletions and non-ASCII pathnames."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from smart_plan import classify, fetch_tip, source_delta

FRONT = 'IntRuoyiFronted/src/views/mes/报工.vue'
JAVA = 'IntRuoyiBackend/yudao-module-mes/src/main/java/com/Report.java'


class Repository(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        self.c = dict(repo=str(self.repo), sourceRemote='origin')
        self.git('init', '-q', '-b', 'int_main')
        self.git('config', 'user.name', 'Local test')
        self.git('config', 'user.email', 'local@example.invalid')
        self.git('remote', 'add', 'origin', self.repo.as_posix())
        self.base = self.commit({FRONT: 'old', JAVA: 'class Report {}'})

    def run_git(self, args, **kwargs):
        return subprocess.check_output(args, stderr=subprocess.PIPE, **kwargs)

    def git(self, *args):
        return self.run_git(['git', '-C', str(self.repo), *args]).decode().strip()

    def commit(self, files):
        for name, value in files.items():
            p = self.repo / name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_text(value, 'utf-8')
        self.git('add', '.')
        self.git('commit', '-qm', 'test')
        return self.git('rev-parse', 'HEAD')

    def delta(self, front, back, target):
        return source_delta(self.git, front, back, target)

    def fork(self, conflict=False):
        running = self.commit({FRONT: 'deployed'})
        self.git('switch', '-qc', 'upstream', self.base)
        remote = self.commit({FRONT if conflict else JAVA: 'changed'})
        self.git('switch', '-q', 'int_main')
        return running, remote

    def test_exact_merge_from_newer_live_side_only(self):
        running, remote = self.fork()
        self.git('merge', '-q', '--no-edit', remote)
        merged = self.git('rev-parse', 'HEAD')
        (self.repo / FRONT).write_text('uncommitted', 'utf-8')
        plan = self.delta(running, self.base, remote)
        self.assertEqual((running, remote, merged, 'backend', [JAVA]),
                         tuple(plan[k] for k in ('baseGitCommit', 'remoteGitCommit', 'gitCommit', 'mode', 'changedFiles')))
        self.assertEqual('full', self.delta(self.base, running, remote)['mode'])
        self.assertEqual(remote, self.delta(self.base, self.base, remote)['gitCommit'])
        self.assertEqual('uncommitted', (self.repo / FRONT).read_text('utf-8'))

    def test_refuse_wrong_parents_extra_changes_and_conflicts(self):
        running, remote = self.fork()
        tree = self.git('merge-tree', '--write-tree', running, remote)
        extra = self.commit({'docs/extra.md': 'not deployed'})
        for parents, candidate in (((remote, running), tree), ((extra, remote), tree),
                                   ((running, remote, extra), tree), ((running, remote), extra+'^{tree}')):
            args = [arg for parent in parents for arg in ('-p', parent)]
            bad = self.git('commit-tree', candidate, *args, '-m', 'unverified')
            self.git('update-ref', 'refs/heads/int_main', bad)
            with self.assertRaisesRegex(ValueError, '父提交|合并树'):
                self.delta(running, running, remote)
        with self.assertRaisesRegex(ValueError, '落后'):
            self.delta(running, running, self.base)

    def test_conflicting_merge_cannot_be_manually_resolved(self):
        running, remote = self.fork(conflict=True)
        self.git('merge', '-q', '--no-edit', '-Xours', remote)
        with self.assertRaisesRegex(ValueError, '冲突'):
            self.delta(running, running, remote)

    def test_recheck_binds_remote_and_reconstructed_local_tip(self):
        from smart_test import recheck_source
        running, remote = self.fork()
        with tempfile.TemporaryDirectory() as upstream:
            self.git('clone', '-q', '--bare', str(self.repo), upstream)
            self.git('remote', 'set-url', 'origin', Path(upstream).as_posix())
            self.git('--git-dir', upstream, 'update-ref', 'refs/heads/int_main', remote)
            self.git('merge', '-q', '--no-edit', remote)
            origin = dict(frontendMetadata={'sourceCommit':running}, backendMetadata={'sourceCommit':running})
            plan = dict(self.delta(running, running, remote), origin=origin)
            recheck_source(self.c, self.run_git, plan)
            other = self.git('commit-tree', 'HEAD^{tree}', '-p', running, '-p', remote, '-m', 'different')
            self.git('update-ref', 'refs/heads/int_main', other)
            with self.assertRaisesRegex(ValueError, '重新分析'):
                recheck_source(self.c, self.run_git, plan)
            self.git('update-ref', 'refs/heads/int_main', plan['gitCommit'])
            self.git('push', '-q', 'origin', 'int_main')
            with self.assertRaisesRegex(ValueError, '重新分析'):
                recheck_source(self.c, self.run_git, plan)

    def test_real_git_full_range_and_staggered_origin(self):
        front = self.commit({FRONT: 'new'})
        target = self.commit({JAVA: 'class Report { int n; }'})
        self.assertEqual('joint', self.delta(self.base, self.base, target)['mode'])
        self.assertEqual('frontend', self.delta(self.base, self.base, front)['mode'])
        self.assertEqual('backend', self.delta(front, self.base, target)['mode'])
        self.assertEqual('none', self.delta(target, target, target)['mode'])
        self.assertEqual('full', self.delta(self.base, target, target)['mode'])
        (self.repo / FRONT).write_text('dirty', 'utf-8')
        self.git('switch', '-qc', 'other')
        self.assertEqual(target, fetch_tip(self.c, self.run_git))
        self.assertEqual('other', self.git('branch', '--show-current'))
        self.assertEqual('dirty', (self.repo / FRONT).read_text('utf-8'))

    def test_old_sql_cannot_disappear_behind_last_commit(self):
        self.commit({'db/001.sql': 'sql'})
        tip = self.commit({JAVA: 'class R {}'})
        self.assertEqual('full', self.delta(self.base, self.base, tip)['mode'])

    def test_reject_startup_and_rename_from_unsafe_file(self):
        p = self.commit({JAVA: '@Scheduled void go() {}'})
        self.assertEqual('full', self.delta(self.base, self.base, p)['mode'])
        q = self.commit({'IntRuoyiFronted/.env': 'a'})
        self.git('mv', 'IntRuoyiFronted/.env', 'IntRuoyiFronted/src/name.ts')
        t = self.commit({FRONT: 'x'})
        self.assertEqual('full', self.delta(q, q, t)['mode'])

    def test_refuse_configuration_dependency_and_deleted_contract(self):
        for path in ('IntRuoyiFronted/package.json', 'IntRuoyiFronted/vite.config.ts',
                     'IntRuoyiBackend/pom.xml', 'IntRuoyiBackend/src/main/resources/x.yml',
                     JAVA.replace('Report.java', 'dataobject/Report.java'), 'scripts/db.sql'):
            self.assertEqual('full', classify([JAVA, FRONT, path], '')['mode'], path)
        self.assertEqual('full', classify([JAVA], '-@EventListener') ['mode'])
        self.assertEqual('full', classify([JAVA], '+@Configuration') ['mode'])
        self.assertEqual('backend', classify([JAVA, 'docs/request-command-log.md'], '')['mode'])
        self.assertEqual('none', classify([], '')['mode'])
