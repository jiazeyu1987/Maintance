import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest

from intruoyi_executor import IntRuoyiExecutor
from smart_test import validate_request, plan_record, load_plan, smart_gate, smart_view, live_match
from smart_plan import classify

TAG = '2026-12-20-11-22-33'
COMMIT = 'a'*40
BASE = dict(applicationId='intruoyi', target='test', requestId='request-1234')
DEPLOY = dict(BASE, releaseTag=TAG, note='兼容性评审已通过', confirmation='TEST')


class SmartScope(unittest.TestCase):
    def test_superseded_failure_needs_a_proven_newer_test_deployment(self):
        with TemporaryDirectory() as folder:
            import hashlib
            app = object.__new__(IntRuoyiExecutor)
            path = Path(folder)/'manifest.json'
            images = {'backend':'id1','frontend':'id2'}
            path.write_text(json.dumps(dict(releaseTag=TAG,images={k:dict(id=v) for k,v in images.items()})), 'utf8')
            current = dict(releaseTag=TAG, baselineStatus='registered', maintenance=False, images=images)
            owner = dict(id='new',action='publish-test',target='test',status='succeeded',
                         releaseTag=TAG, createdAt=TAG)
            old = dict(id='old',action='publish-test',target='test',status='failed',effectsStarted=True,
                       releaseTag='2026-10-01-00-00-00',finishedAt='2026-10-01-01-00-00')
            checks = {k:dict(status='passed') for k in ('version','upgrade','login')}
            technical = dict(status='passed', jobId='new', checks=checks, releaseTag=TAG, packageSha256=COMMIT, env='test')
            deployment = dict(status='succeeded',jobId='new')
            full = dict(releaseTag=TAG,stage='prod-accepted',directory=folder, packageSha256=COMMIT,
                        manifestSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        outcomes=dict(test=dict(deployment=deployment,technical=technical)))
            app.state = dict(environments=dict(test=current), packages=[full], jobs=[owner,old])
            self.assertTrue(app.frontend_failure_blocks(old,'test'))
            self.assertFalse(app.smart_failure_blocks(old))
            for record,key,value in (
                (old,'releaseTag',TAG),(old,'finishedAt',TAG),(old,'action','smart-test-deploy'),
                (owner,'status','failed'),(owner,'target','prod'),(owner,'action','verify-test'),
                (deployment,'status','failed'),(technical,'packageSha256','other'),(checks['login'],'status','failed'),
                (current,'maintenance',True),(current,'recoveryPending',True),(current,'runtimeOpeningPending',True),
                (current,'readOnly',{'super_read_only':True}),(current,'baselineStatus','unknown'),
                (images,'backend','other')):
                with self.subTest(key=key):
                    prior = record.get(key)
                    record[key] = value
                    self.assertTrue(app.smart_failure_blocks(old))
                    if prior is None:
                        del record[key]
                    else:
                        record[key] = prior
            self.assertTrue(app.frontend_failure_blocks(old,'test'))

            from intruoyi_runtime import package_identity
            original = dict(id='first', action='publish-test', status='failed', releaseTag=TAG,
                            createdAt=TAG, target='test', effectsStarted=True)
            receipt = dict(originalJobId='first', completedByJobId='new', phase='complete',
                           status='completed', packageIdentity=package_identity(json.loads(path.read_bytes())),
                           packageSha256=COMMIT, manifestSha256=full['manifestSha256'], releaseTag=TAG)
            original['resolution'] = dict(jobId='new', originalDeploymentJobId='first',
                                          decision='retry', resumeReceipt=receipt.copy())
            app.state['jobs'].append(original)
            owner.update(action='resolve-task', originalDeploymentJobId='first', payload=dict(decision='retry'),
                         result=dict(originalDeploymentJobId='first', resumeReceipt=receipt))
            deployment.update(originalDeploymentJobId='first')
            self.assertFalse(app.smart_failure_blocks(old))
            for record, key in [(original, 'target'), (original, 'releaseTag'), (original, 'status'),
                                (deployment, 'originalDeploymentJobId'), (owner['payload'], 'decision'),
                                (original['resolution'], 'jobId'), (original['resolution'], 'resumeReceipt'),
                                (technical, 'jobId'), (images, 'frontend')]:
                prior = record[key]
                record[key] = 'invalid'
                self.assertTrue(app.smart_failure_blocks(old), key)
                record[key] = prior
            for key in receipt:
                prior = receipt[key]
                receipt[key] = original['resolution']['resumeReceipt'][key] = 'invalid'
                self.assertTrue(app.smart_failure_blocks(old), key)
                receipt[key] = original['resolution']['resumeReceipt'][key] = prior
            self.assertFalse(app.smart_failure_blocks(old))

    def test_scope_and_action_schema(self):
        for bad in (dict(target='prod'), dict(target='backup'), dict(confirmation='PROD'),
                    dict(note='yes'), dict(prepareTest=True), dict(commit=COMMIT), dict(releaseTag='../dir')):
            with self.assertRaises(ValueError):
                validate_request('deploy', dict(DEPLOY, **bad))
        validate_request('deploy', DEPLOY)
        with self.assertRaises(ValueError):
            validate_request('promote', BASE)

    def test_shared_lock_and_replay(self):
        e = IntRuoyiExecutor.__new__(IntRuoyiExecutor)
        e.lock = threading.RLock()
        e.c = dict(applicationId='intruoyi')
        e.state = dict(jobs=[dict(id='JOB-123456abcd', status='running', action='publish-test')],packages=[],environments={})
        with self.assertRaisesRegex(ValueError, '任务'):
            e.submit('smart-test-analyze', BASE, 'operator')
        e.state['jobs'][0].update(action='smart-test-analyze',payload=BASE,requestId=BASE['requestId'])
        self.assertEqual(e.submit('smart-test-analyze', BASE, 'operator')['id'], 'JOB-123456abcd')
        with self.assertRaises(ValueError):
            e.submit('smart-test-deploy', DEPLOY, 'operator')
        with self.assertRaises(ValueError):
            e.submit('smart-test-analyze', BASE, 'runtime-control-service')

    def test_latest_successful_review(self):
        plan = dict(id='JOB-123456abcd',gitCommit=COMMIT, mode='joint')
        job = dict(action='smart-test-analyze',id=plan['id'],status='succeeded')
        state = dict(smartPlans=[plan], jobs=[job])
        payload = dict(BASE, commit=COMMIT,planId=plan['id'],note='评审确认全兼容')
        smart_gate(state, 'build', payload)
        with self.assertRaises(ValueError):
            smart_gate(state, 'build', dict(payload,commit='1'*40))
        plan['mode']='full'
        with self.assertRaises(ValueError):
            smart_gate(state, 'build', payload)
        plan['mode']='joint'
        state['jobs'].insert(0,dict(job,id='JOB-aaaabbbbcc',status='failed'))
        with self.assertRaises(ValueError):
            smart_gate(state, 'build', payload)

    def test_restore_requires_effects_and_disallows_replay(self):
        original = dict(action='smart-test-deploy',id='JOB-123456abcd',target='test',releaseTag=TAG,status='failed')
        state = dict(smartPatches=[dict(releaseTag=TAG,stage='built')],jobs=[original])
        restore = dict(DEPLOY, originalJobId=original['id'])
        with self.assertRaises(ValueError):
            smart_gate(state,'restore',restore)
        with self.assertRaises(ValueError):
            smart_gate(state,'accept',dict(BASE,releaseTag=TAG,note='实际页面验证通过'))
        original['effectsStarted']=True
        smart_gate(state,'restore',restore)
        with self.assertRaises(ValueError):
            smart_gate(state,'deploy',DEPLOY)
        original['smartRestoredBy']='JOB-1234567890'
        with self.assertRaises(ValueError):
            smart_gate(state,'restore',restore)

    def test_plan_digest_and_view_privacy(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            plan = dict(id='JOB-123456abcd',gitCommit=COMMIT,mode='joint',origin={},frontendIndex={'x':'1'})
            item = plan_record(root,plan)
            self.assertNotIn('frontendIndex',item)
            self.assertEqual(load_plan(root,item),plan)
            with self.assertRaises(ValueError):
                load_plan(root,dict(item,gitCommit='b'*40))
            next(root.rglob('*.json')).write_text('{}','utf-8')
            with self.assertRaises(ValueError):
                load_plan(root,item)
        state = dict(smartPlans=[item],smartPatches=[dict(directory='local',releaseTag=TAG)],
                     jobs=[dict(action='smart-test-build',status='failed',sealedPackage={'directory':'secret'})],
                     application={'capabilities':{}})
        view = smart_view(state)
        self.assertTrue(view['application']['capabilities']['smartTest'])
        self.assertNotIn('secret',json.dumps(view))
        self.assertNotIn('local',json.dumps(view))
        self.assertTrue(view['jobs'][0]['smartSealed'])

    def test_no_unreviewed_drift(self):
        plan=dict(origin={'releaseTag':TAG},frontendIndex={'a':'1'})
        live_match(plan,dict(plan))
        with self.assertRaises(ValueError):
            live_match(plan,dict(plan,frontendIndex={'a':'2'}))
        with self.assertRaises(ValueError):
            live_match(plan,dict(plan,origin={'releaseTag':'different'}))

    def test_docs_do_not_become_artifacts(self):
        doc='doc/tasks/123/task.md'
        plan=classify(['IntRuoyiFronted/src/x.vue',doc],'')
        self.assertEqual(plan['ignoredDocumentation'],[doc])
        self.assertNotIn(doc,plan['changedFiles'])
