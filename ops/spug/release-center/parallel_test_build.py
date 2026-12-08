"""One build owner, two joined branches; remote uncertainty never triggers replay."""
from copy import deepcopy
import re
import threading

from executor import require, stamp
from intruoyi_runtime import RuntimeUncertain


class TestPreparation:
    def __init__(self, executor, job):
        self.executor, self.job = executor, job
        self.worker = None
        self.error = None

    def update(self, **fields):
        with self.executor.lock:
            self.job['testPreparation'].update(fields)
            self.executor.save()

    def start(self):
        """Called only after the committed inputs and build tools are validated."""
        require(self.worker is None and 'testPreparation' not in self.job,
                'Test preparation cannot be restarted or replayed')
        binding = dict(version='TestBuildPreparation/v1', buildJobId=self.job['id'],
                       releaseTag=self.job['releaseTag'], gitCommit=self.job['payload']['commit'])
        require(re.fullmatch('JOB-[a-f0-9]{10}', binding['buildJobId'])
                and re.fullmatch(r'\d{4}(-\d{2}){5}', binding['releaseTag'])
                and re.fullmatch('[a-f0-9]{40}', binding['gitCommit']), 'Frozen preparation identity required')
        with self.executor.lock:
            self.job['testPreparation'] = dict(binding=binding, status='preparing', buildStatus='running')
            self.job['testPreparationBinding'] = deepcopy(binding)
            self.job['effectsStarted'] = True
            self.executor.save()  # Durable intent precedes the remote thread.
        self.worker = threading.Thread(target=self.run, name='test-prepare-'+self.job['id'], daemon=False)
        self.worker.start()

    def run(self):
        context = self.executor.runtime.operation_context
        context.binding = (self.job, self.executor.save)
        try:
            result = self.executor.runtime.call('test', 'prepare-test-build',
                       preparation=self.job['testPreparation']['binding'])
            if isinstance(result, dict) and result.get('status') == 'not-started' and \
                    result.get('preparation') == self.job['testPreparation']['binding'] and \
                    result.get('noTargetEffects') is True and \
                    isinstance(result.get('errorType'), str) and re.fullmatch(r'[A-Za-z_]\w{0,127}', result['errorType']):
                self.error = ValueError('Test preparation preflight rejected: '+result['errorType'])
                with self.executor.lock:
                    self.job['testPreparation'].update(status='not-started', result=result,
                                                       preparationErrorType=result['errorType'])
                    self.job['resolution'] = dict(decision='preparation-not-started',
                        jobId=self.job['id'], actor=self.job.get('actor', 'system'), time=stamp(), noTargetEffects=True,
                        note='Remote read-only preflight rejected before target effects: '+result['errorType'],
                        preparation=deepcopy(result['preparation']))
                    self.executor.save()
                return
            if not isinstance(result, dict) or result.get('status') != 'prepared' or \
                    result.get('preparation') != self.job['testPreparation']['binding']:
                raise RuntimeUncertain('Preparation response identity or terminal status differs; inspect original operation')
            self.update(status='prepared', result=result)
        except Exception as error:
            self.error = error
            self.update(status='recovery-required', preparationErrorType=type(error).__name__)
        finally:
            context.binding = None

    def finish(self, build_error):
        if self.worker is None:
            if build_error:
                raise build_error
            raise ValueError('Requested test preparation was never started')
        try:
            self.update(buildStatus='failed' if build_error else 'succeeded',
                        **({'buildErrorType':type(build_error).__name__} if build_error else {}))
        finally:
            self.worker.join()  # Persistence failure must not abandon the remote owner.
        failure = self.error or build_error
        if failure:
            if self.job['testPreparation']['status'] == 'not-started':
                raise failure
            if getattr(self.error, 'remoteStatusUnknown', False):
                raise self.error
            try:
                result = self.executor.runtime.call('test', 'abort-test-preparation',
                         preparation=self.job['testPreparation']['binding'], originalJobId=self.job['id'])
                if not isinstance(result, dict) or result.get('status') != 'aborted' or \
                        result.get('preparation') != self.job['testPreparation']['binding']:
                    raise RuntimeUncertain('Preparation abort did not confirm original identity and restored state')
                from intruoyi_executor import validate_aborted_preparation
                with self.executor.lock:
                    validate_aborted_preparation(self.executor, self.job, result)
                    self.executor.save()
            except Exception as abort_error:
                self.update(status='recovery-required', abortErrorType=type(abort_error).__name__)
                raise abort_error from failure
            raise failure
        with self.executor.lock:
            candidates = [p for p in self.executor.state['packages'] if p['releaseTag'] == self.job['releaseTag']]
            require(len(candidates) == 1, 'One sealed registered package required before preparation is publishable')
            candidates[0]['testPreparation'] = deepcopy(self.job['testPreparation']['binding'])
            self.executor.save()


def build_with_preparation(executor, job, build_callable):
    enabled = job['payload'].get('prepareTest', False)
    require(type(enabled) is bool, 'prepareTest must be an explicit boolean')
    if not enabled:
        return build_callable(executor, job)
    preparation = TestPreparation(executor, job)
    failure = None
    try:
        build_callable(executor, job, preparation=preparation)
    except BaseException as error:
        failure = error
    preparation.finish(failure)
