"""Opt-in, read-only production-origin drift check concurrent with build.

This is an early warning only. It cannot authorize or replace a package-bound
production prerequisite check.
"""
import threading

from executor import require, stamp
from intruoyi_executor import validate_origin


class EarlyProdOriginCheck:
    def __init__(self, executor, job):
        self.executor, self.job = executor, job
        self.error = None
        self.thread = None

    def start(self):
        require(self.thread is None, 'Early production origin check cannot be replayed')
        require(bool(self.job.get('releaseTag')), 'Early production origin check requires a reserved release tag')
        require(self.executor.state['environments'].get('prod', {}).get('baselineStatus') == 'registered',
                'A registered production baseline is required for early origin check')
        record = dict(status='running', scope='registered-origin-drift-only', target='prod',
                      buildJobId=self.job['id'], gitCommit=self.job['payload']['commit'],
                      releaseTag=self.job['releaseTag'], startedAt=stamp())
        with self.executor.lock:
            self.job['earlyProdOriginCheck'] = record
            self.executor.save()
        self.thread = threading.Thread(target=self.run, name='prod-origin-'+self.job['id'], daemon=False)
        self.thread.start()

    def run(self):
        fields = {}
        try:
            origin = validate_origin(self.executor.runtime.observe('prod'))
            registered = self.executor.state['environments']['prod']
            comparisons = {key: origin.get(key) == registered.get(key)
                           for key in ('releaseTag', 'fingerprint', 'schemaSha256', 'ledgerSha256', 'images')}
            # Validate migration-ledger readability, but without a candidate manifest this
            # cannot assess candidate-specific migration compatibility.
            require(isinstance(origin.get('ledgerRecords'), list), 'Production migration ledger is unavailable')
            result = dict(originFingerprint=origin['fingerprint'], observedAt=origin.get('observedAt'),
                          comparisons=comparisons, drift=sorted(k for k, same in comparisons.items() if not same),
                          limitation='No sealed candidate is available; migration and release-event compatibility are not checked.')
            fields = dict(status='warning' if result['drift'] else 'passed', result=result, finishedAt=stamp())
        except Exception as error:
            self.error = error
            # The opt-in probe is diagnostic. Preserve failure visibly without turning an
            # unavailable remote read into a false green or aborting unrelated build work.
            fields = dict(status='warning', errorType=type(error).__name__, finishedAt=stamp())
        finally:
            with self.executor.lock:
                self.job['earlyProdOriginCheck'].update(fields)
                self.executor.save()

    def finish(self):
        if self.thread is None:
            return
        self.thread.join()


def build_with_early_prod_preflight(executor, job, build_callable):
    enabled = job['payload'].get('earlyProdOriginCheck', False)
    require(type(enabled) is bool, 'earlyProdOriginCheck must be an explicit boolean')
    if not enabled:
        return build_callable(executor, job)
    probe = EarlyProdOriginCheck(executor, job)
    try:
        return build_callable(executor, job, early_prod_check=probe)
    finally:
        probe.finish()
