"""Offline tests. Exercise real archives and immutable release predicates."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

import smart_agent as smart
from intruoyi_runtime_agent import clone_config


def sha(content):
    return hashlib.sha256(content).hexdigest()


def index(files):
    return {k: sha(v) for k, v in files.items()}


def put(site, files):
    for name, content in files.items():
        path = site/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def pack(path, files):
    with tarfile.open(path, 'w') as archive:
        for name, data in files:
            item = tarfile.TarInfo(name)
            if data is None:
                item.type = tarfile.SYMTYPE
                item.linkname = '../outside'
                archive.addfile(item)
            else:
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))


class ReadonlyProbe(unittest.TestCase):
    def setUp(self):
        self.original = dict(Config=dict(Env=['ARGS=--spring.profiles.active=dev', 'OTHER=preserved',
                                             'INTRUOYI_RELEASE_MAINTENANCE=false'],
                                         Cmd=['sh','-c','java -jar app.jar ${ARGS}']),
                             HostConfig={}, NetworkSettings={'Networks':{}})
        self.scope = dict(clone_config=clone_config)
        self.profile = dict(environment='test')

    def test_startup_writers_paused_only_in_disposable_probe(self):
        before = json.loads(json.dumps(self.original))
        scoped = smart.backend_deploy_scope(self.profile, self.scope)
        legacy_probe = clone_config(before, 'image', True)
        expected = dict(legacy_probe, Env=legacy_probe['Env'] + [
            'YUDAO_LOCALJOBCONTROL_DCCBATCHRECOGNITIONENABLED=false',
            'YUDAO_LOCALJOBCONTROL_DCCNASTRANSFERENABLED=false',
            'YUDAO_LOCALJOBCONTROL_DCCNASCONTROLAUDITENABLED=false',
            'YUDAO_LOCALJOBCONTROL_SHOWROOMPRODUCTCOVERBATCHRESUMEENABLED=false',
            'YUDAO_LOCALJOBCONTROL_STARTUPSYNCENABLED=false'])
        for maintenance in (True, True, False, None):
            actual = scoped['clone_config'](self.original, 'image', maintenance)
            self.assertEqual(actual, expected if maintenance is True else clone_config(before, 'image', maintenance))
        self.assertIs(self.scope['clone_config'], clone_config)
        self.assertEqual(self.scope['clone_config'](self.original, 'image', True), legacy_probe)
        self.assertEqual(self.original, before)

    def test_fail_closed_on_profile_or_spring_override_conflicts(self):
        for env in ('prod', 'backup', None):
            with self.assertRaisesRegex(ValueError, '测试服'):
                smart.backend_deploy_scope(dict(environment=env), self.scope)
        scoped = smart.backend_deploy_scope(self.profile, self.scope)
        for key, value in (
                ('Env', 'YUDAO_LOCAL_JOB_CONTROL_DCC_NAS_CONTROL_AUDIT_ENABLED=true'),
                ('Env', 'YUDAO_LOCALJOBCONTROL_SHOWROOMPRODUCTCOVERBATCHRESUMEENABLED=true'),
                ('Cmd', '--yudao.local-job-control.startup-sync-enabled=true'),
                ('Env', 'YUDAO_LOCALJOBCONTROL_DCCBATCHRECOGNITIONENABLED=false'),
                ('Env', 'SPRING_APPLICATION_JSON={"yudao":{"local-job-control":{"dcc-nas-transfer-enabled":true}}}'),
                ('Env', 'JAVA_TOOL_OPTIONS=-Dyudao.local-job-control.dcc-nas-transfer-enabled=true'),
                ('Env', 'ARGS=--yudao.localJobControl.dccBatchRecognitionEnabled=true'),
                ('Cmd', '--yudao.local-job-control.dcc-nas-control-audit-enabled=true'),
                ('Entrypoint', '-Dspring.application.json={}')):
            with self.subTest(key=key, value=value):
                source = json.loads(json.dumps(self.original))
                source['Config'].setdefault(key, []).append(value)
                with self.assertRaisesRegex(ValueError, '只读探针'):
                    scoped['clone_config'](source, 'image', True)
                self.assertEqual(scoped['clone_config'](source, 'image', False), clone_config(source, 'image', False))


class Delta(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)/'site'
        self.delta = Path(tmp.name)/'frontend.tar'
        self.old = {'index.html': b'old', 'release-info.json': b'{}',
                    'assets/dep.js': b'shared', 'old.js': b'expired'}
        put(self.site, self.old)
        self.changes = {'index.html': b'new', 'release-info.json': b'{"n":1}',
                        'assets/报工.js': b'fresh'}
        self.target = dict(self.changes, **{'assets/dep.js': b'shared'})

    def apply(self, items):
        pack(self.delta, items)
        smart.apply_delta(self.site, self.delta, index(self.old),
                          {'index': index(self.target), 'metadata': {'n': 1}})

    def test_reuse_unchanged_and_remove_stale(self):
        old = (self.site/'assets/dep.js').stat()
        self.apply(self.changes.items())
        self.assertEqual(smart.site_index(self.site), index(self.target))
        self.assertEqual((self.site/'assets/dep.js').stat().st_ino, old.st_ino)
        self.assertFalse((self.site/'old.js').exists())

    def test_allow_file_to_directory_change(self):
        self.changes['old.js/helper.js'] = self.target['old.js/helper.js'] = b'y'
        self.apply(self.changes.items())
        self.assertEqual(smart.site_index(self.site), index(self.target))

    def test_drift_and_bad_delta(self):
        for items in [[], [('index.html', b'old')], list(self.changes.items())*2,
                      list(self.changes.items())+[('assets/dep.js', b'shared')],
                      list(self.changes.items())+[('../outside', b'escape')],
                      list(dict(self.changes, **{'index.html': None}).items())]:
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.apply(items)
        self.assertFalse((self.site.parent/'outside').exists())
        (self.site/'assets/dep.js').write_bytes(b'drift')
        with self.assertRaises(ValueError):
            self.apply(self.changes.items())

    def test_invalid_site_path(self):
        for p in ('/outside','./index.html','foo/../bar','a//b','a/','.',r'..\secret','C:/a','bad\nname'):
            with self.subTest(path=p), self.assertRaises(ValueError):
                smart.check_path(p)


class Contracts(unittest.TestCase):
    def test_test_only_even_observation(self):
        for env in ('prod','backup','rehearsal',''):
            with self.assertRaisesRegex(ValueError, '测试服'):
                smart.execute({'environment': env}, {'action':'smart-test-observe'}, {})

    def test_reject_unknown_and_traversal_before_filesystem(self):
        for payload in [{'action':'smart-test-delete'},
                        {'action':'smart-test-prepare','workflowJobId':'../xyz'}]:
            with self.assertRaises(ValueError):
                smart.execute({'environment': 'test'}, payload, {})

    def test_identity(self):
        release = '2026-12-12-11-12-13'
        tag = '2026-12-13-11-12-13'
        target = 'f'*40
        origin = dict(releaseTag=release)
        plan = dict(mode='frontend', gitCommit=target, baseGitCommit='a'*40,
                    releaseTag=release, origin=origin,
                    targets={'test':{}}, frontendIndex=index({'index.html':b'x','release-info.json':b'{}'}))
        meta = dict(releaseTag=release,baseReleaseTag=release,frontendPatchTag=tag,sourceCommit=target)
        front = dict(index=index({'index.html':b'y','release-info.json':json.dumps(meta).encode()}), metadata=meta)
        manifest = dict(kind='smart-test',applicationId='intruoyi',plan=plan,
                        gitCommit=target,baseGitCommit='a'*40,baseReleaseTag=release,
                        releaseTag=tag,frontend=front,files=[dict(name='frontend.tar',sha256='4'*64)])
        smart.validate(manifest)
        for change in (dict(plan=dict(plan, mode='joint')), dict(releaseTag='../'),
                       dict(files=[]), dict(frontend=dict(front,metadata=dict(meta,sourceCommit='e'*40))),
                       dict(plan=dict(plan, targets={'prod':{}})), dict(kind='backend-patch'),
                       dict(gitCommit=''),dict(sql=[])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                smart.validate(dict(manifest, **change))

    def test_old_receipt_rejected(self):
        origin=dict(databaseIdentity='db',schemaSha256='schema',ledgerSha256='ledger',
                    components=dict(database=dict(containerId='database',imageId='dbimage')))
        smart.database_unchanged(origin,origin)
        with self.assertRaises(ValueError):
            smart.database_unchanged(origin,dict(origin,ledgerSha256='other'))
        with self.assertRaises(ValueError):
            smart.database_unchanged(origin,dict(origin,components={'database':dict(containerId='new',imageId='dbimage')}))

    def test_journal_required_before_manifest_or_files(self):
        for action in ('prepare','stage','deploy','restore'):
            with self.assertRaisesRegex(ValueError, '操作锁'):
                smart.execute({'environment':'test'}, {'action':'smart-test-'+action,
                              'workflowJobId':'JOB-1234567890'}, {})

    def test_joint_binding_and_preparation_directory(self):
        tag = '2026-12-22-09-00-00'
        base = '2026-12-21-10-10-10'
        common = dict(applicationId='intruoyi', releaseTag=tag, baseReleaseTag=base,
                      gitCommit='a'*40, baseGitCommit='b'*40)
        origin = dict(releaseTag=base)
        site = index({'index.html':b'x','release-info.json':b'{}'})
        plan = dict(mode='joint', gitCommit=common['gitCommit'], baseGitCommit=common['baseGitCommit'],
                    releaseTag=base, origin=origin, targets={'test':{}}, frontendIndex=site)
        meta = dict(releaseTag=base, baseReleaseTag=base, sourceCommit=common['gitCommit'])
        backend = dict(**common,kind='backend-patch', databasePolicy=smart.RUNTIME_POLICY,
                       baseline=dict(origins={'test':origin}),
                       releaseSettings={'gxpAuditMode':'DEVELOPMENT_DISABLED'},
                       metadata=dict(meta, backendPatchTag=tag, backendJarSha256='3'*64),
                       files=[dict(name=n,sha256='3'*64) for n in ('app.jar','release-info.json')])
        frontend = dict(metadata=dict(meta, frontendPatchTag=tag),index=site)
        manifest = dict(**common, kind='smart-test', plan=plan, backend=backend, frontend=frontend,
                        files=backend['files']+[dict(name='frontend.tar',sha256='4'*64)])
        smart.validate(manifest)
        with self.assertRaises(ValueError):
            smart.validate(dict(manifest,backend=dict(backend,baseline=dict(origins={'prod':origin}))))
        with self.assertRaises(ValueError):
            smart.validate(dict(manifest,backend=dict(backend,gitCommit='f'*40)))
        with self.assertRaises(ValueError):
            smart.validate(dict(manifest,backend=dict(backend,databasePolicy='no-migrations-readonly-startup-v1')))
        with tempfile.TemporaryDirectory() as root:
            binding = dict(environment='test',host='test-host',entryUrl='http://example.invalid',
                           frontend='front',backend='back',database='db')
            plan['targets']['test'] = binding
            profile = dict(binding,stagingRoot=root)
            payload=dict(manifest=manifest,archive=dict(bytes=1024,sha256='e'*64,manifestSha256='a'*64),
                         action='smart-test-prepare',workflowJobId='JOB-1234567890',operationId='OP-'+'1'*20)
            with self.assertRaisesRegex(ValueError,'登记'):
                smart.execute(dict(profile,host='another-host'),payload,{})
            ready = smart.execute(profile,payload,{})
            self.assertEqual(Path(ready['directory']),Path(root)/'smart-patches'/tag/'JOB-1234567890')
            with self.assertRaises(FileExistsError):
                smart.execute(profile,payload,{})

    def test_storage_budget_accounts_for_shared_device(self):
        gib = 1024**3
        # Separate devices can both have enough space even if the same amount
        # of free space on a shared device would not fit the combined load.
        smart.check_space(5*gib,5*gib,False,gib,gib)
        with self.assertRaisesRegex(ValueError, '空间'):
            smart.check_space(5*gib,5*gib,True,gib,gib)
        with self.assertRaisesRegex(ValueError, '空间'):
            smart.check_space(gib,5*gib,False,gib,gib)
        with self.assertRaisesRegex(ValueError, '空间'):
            smart.check_space(5*gib,gib,False,gib,gib)
        with self.assertRaises(ValueError):
            smart.check_space(5*gib,5*gib,False,gib,0)

    def test_no_rollback_over_new_frontend(self):
        before = dict(schemaSha256='s',databaseIdentity='db',ledgerSha256='l',backendConfigSha256='c',
                      backendMetadata={},frontendMetadata={},backendJarSha256='x',releaseTag='initial',
                      components={k:dict(containerId=k,imageId=k,startedAt='old') for k in
                                  ('frontend','backend','database')})
        changed = json.loads(json.dumps(before))
        changed['components']['frontend']['startedAt'] = 'new'
        smart.restore_identity(before,changed)
        changed['components']['frontend']['containerId'] = 'other'
        with self.assertRaisesRegex(ValueError,'容器'):
            smart.restore_identity(before,changed)
        with self.assertRaisesRegex(ValueError,'程序'):
            smart.restore_identity(before, dict(before,backendJarSha256='other'))
        with self.assertRaisesRegex(ValueError,'数据库'):
            smart.restore_identity(before, dict(before,schemaSha256='other'))
