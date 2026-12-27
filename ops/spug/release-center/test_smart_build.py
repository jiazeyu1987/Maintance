"""Local artifact tests. No release executor, credentials or remote services."""
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
import zipfile

from smart_build import frontend_delta, seal, verify_sealed, selected_roles
from smart_maven import module_selection, check_libraries, seed_repository, collect_modules
from smart_agent import apply_delta


def sha(b):
    return hashlib.sha256(b).hexdigest()


class SmartBuild(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dist = self.root/'dist'
        self.dist.mkdir()
        (self.dist/'index.html').write_bytes(b'index')
        (self.dist/'assets').mkdir()
        (self.dist/'assets'/'unchanged.js').write_bytes(b'same')
        (self.dist/'assets'/'changed.js').write_bytes(b'new')
        self.origin = {'index.html': sha(b'old index'), 'release-info.json':sha(b'old metadata'),
                       'assets/unchanged.js': sha(b'same'), 'assets/changed.js':sha(b'old'),
                       'obsolete.css':sha(b'expired')}
        self.tag = '2026-12-22-10-00-00'
        self.plan = dict(mode='frontend',gitCommit='a'*40,baseGitCommit='b'*40,targets={'test':{}},
                         releaseTag='2026-12-21-10-00-00',frontendIndex=self.origin,
                         origin={'releaseTag':'2026-12-21-10-00-00'},
                         changedFiles=['IntRuoyiFronted/src/views/sample.vue'])

    def test_skip_untouched_side_and_block_invalid_scope(self):
        self.assertEqual(selected_roles(self.plan), {'frontend'})
        self.plan.update(mode='joint')
        with self.assertRaises(ValueError):
            selected_roles(self.plan)
        self.plan['changedFiles'].append('IntRuoyiBackend/yudao-module-mes/src/main/java/X.java')
        self.assertEqual(selected_roles(self.plan), {'frontend','backend'})
        self.plan.update(mode='backend', changedFiles=self.plan['changedFiles'][1:])
        self.assertEqual(selected_roles(self.plan), {'backend'})
        with self.assertRaises(ValueError):
            selected_roles(dict(self.plan, targets={'prod':{}}))
        with self.assertRaises(ValueError):
            selected_roles(dict(self.plan, changedFiles=['IntRuoyiBackend/sql/x.sql']))

    def test_only_changed_assets_sent_but_target_is_complete(self):
        data = frontend_delta(self.dist, self.root, self.tag, self.plan)
        self.assertEqual(data['index']['assets/unchanged.js'], sha(b'same'))
        self.assertNotIn('obsolete.css', data['index'])
        with tarfile.open(self.root/'frontend.tar','r:') as f:
            self.assertEqual(set(f.getnames()), {'index.html','assets/changed.js','release-info.json'})
            self.assertTrue(all(member.isfile() for member in f))
            self.assertEqual(json.load(f.extractfile('release-info.json')), data['metadata'])
        self.assertEqual(data['metadata']['frontendPatchTag'], self.tag)
        self.assertEqual(data['metadata']['baseReleaseTag'], self.plan['releaseTag'])
        self.assertEqual(data['metadata']['sourceCommit'], self.plan['gitCommit'])

    def test_missing_entry_stops_before_packaging(self):
        (self.dist/'index.html').unlink()
        with self.assertRaises(ValueError):
            frontend_delta(self.dist, self.root, self.tag, self.plan)

    def test_frontend_roundtrip_reuses_and_removes(self):
        site = self.root/'site'
        (site/'assets').mkdir(parents=True)
        for name,content in [('index.html',b'old index'),('release-info.json',b'old metadata'),
                             ('assets/changed.js',b'old'),('assets/unchanged.js',b'same'),('obsolete.css',b'expired')]:
            (site/name).write_bytes(content)
        retained = (site/'assets/unchanged.js').stat().st_ino
        data = frontend_delta(self.dist, self.root, self.tag, self.plan)
        apply_delta(site,self.root/'frontend.tar',self.origin,data)
        self.assertEqual((site/'assets/unchanged.js').stat().st_ino, retained)
        self.assertEqual((site/'assets/changed.js').read_bytes(), b'new')
        self.assertFalse((site/'obsolete.css').exists())

    def test_module_cache_must_match_fresh_output_and_coordinates(self):
        changes = ['IntRuoyiBackend/yudao-module-mes/src/main/java/X.java']
        name = 'yudao-module-mes-2026.04-SNAPSHOT.jar'
        module = self.root/'yudao-module-mes'
        (module/'target').mkdir(parents=True)
        (module/'.flattened-pom.xml').write_text('<project><groupId>cn.iocoder.boot</groupId>'
            '<artifactId>yudao-module-mes</artifactId><version>2026.04-SNAPSHOT</version></project>',encoding='utf-8')
        jar = self.root/'app.jar'
        with zipfile.ZipFile(jar,'w') as z:
            z.writestr('BOOT-INF/lib/'+name,b'compiled')
        with self.assertRaises(ValueError):
            collect_modules(self.root,changes,jar,{})
        (module/'target'/name).write_bytes(b'compiled')
        cache = {}
        collect_modules(self.root,changes,jar,cache)
        poms = self.root/'maven-cache.json'
        poms.write_text(json.dumps(cache),encoding='utf-8')
        seed_repository(self.root/'m2',self.root)
        seeded = self.root/'m2/cn/iocoder/boot/yudao-module-mes/2026.04-SNAPSHOT'
        self.assertEqual((seeded/name).read_bytes(),b'compiled')
        poms.write_text(json.dumps(cache).replace('<artifactId>yudao-module-mes','<artifactId>yudao-module-other'),encoding='utf-8')
        with self.assertRaises(ValueError):
            seed_repository(self.root/'m2-other',self.root)

    def test_original_archive_tamper_blocks_retry(self):
        data = frontend_delta(self.dist, self.root, self.tag, self.plan)
        package = seal(self.root, self.tag, self.plan, {'frontend':data})
        manifest = verify_sealed(package)
        self.assertEqual(manifest['kind'],'smart-test')
        self.assertNotIn('backend',manifest)
        self.assertEqual(manifest['frontend'],data)
        with tarfile.open(self.root/'release.tar','r:') as f:
            self.assertEqual(set(f.getnames()),{'manifest.json','frontend.tar'})
        (self.root/'release.tar').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            verify_sealed(package)

    def test_cold_and_warm_module_selection(self):
        changes = self.plan['changedFiles'] + ['IntRuoyiBackend/yudao-module-mes/src/main/java/X.java']
        self.assertEqual(module_selection(changes,False),['-pl','yudao-server','-am'])
        self.assertEqual(module_selection(changes,True),['-pl','yudao-module-mes,yudao-server','-amd'])

    def test_library_identity_and_rebuilt_modules(self):
        jar=self.root/'app.jar'
        with zipfile.ZipFile(jar,'w') as z:
            z.writestr('BOOT-INF/lib/system.jar',b'unchanged')
            z.writestr('BOOT-INF/lib/mes.jar',b'new')
        before={'system.jar':sha(b'unchanged'),'mes.jar':sha(b'old')}
        check_libraries(jar,before,{'mes.jar':sha(b'new')})
        for rebuilt in ({}, {'mes.jar':sha(b'wrong')}, {'alien.jar':sha(b'new')}):
            with self.assertRaises(ValueError):
                check_libraries(jar,before,rebuilt)
        with self.assertRaises(ValueError):
            check_libraries(jar,dict(before,extra=sha(b'extra')),{'mes.jar':sha(b'new')})

    def test_test_scoped_reactor_jar_is_pinned_without_entering_runtime(self):
        jar = self.root/'app.jar'
        with zipfile.ZipFile(jar,'w') as z:
            z.writestr('BOOT-INF/lib/yudao-module-mes-1.jar',b'mes')
        for name, content in [('yudao-module-mes',b'mes'),('yudao-spring-boot-starter-test',b'test')]:
            module=self.root/name
            (module/'target').mkdir(parents=True)
            (module/'target'/(name+'-1.jar')).write_bytes(content)
            (module/'.flattened-pom.xml').write_text('<project><groupId>cn.iocoder.boot</groupId>'
                '<artifactId>'+name+'</artifactId><version>1</version></project>',encoding='utf-8')
        cache = {}
        changes = ['IntRuoyiBackend/yudao-module-mes/src/main/java/X.java']
        rebuilt = collect_modules(self.root,changes,jar,cache)
        self.assertEqual(rebuilt,{'yudao-module-mes-1.jar':sha(b'mes')})
        (self.root/'maven-cache.json').write_text(json.dumps(cache),encoding='utf-8')
        seed_repository(self.root/'m2',self.root)
        pinned=self.root/'m2/cn/iocoder/boot/yudao-spring-boot-starter-test/1'
        self.assertEqual((pinned/'yudao-spring-boot-starter-test-1.jar').read_bytes(),b'test')
