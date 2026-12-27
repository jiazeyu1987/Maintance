"""Read-only display contract; operational evidence stays in state and job detail."""


def pick(value, keys):
    return {key: value[key] for key in keys if key in value}


def project(state):
    view = dict(state)
    view['jobs'] = []
    for original in state.get('jobs', []):
        job = dict(original)
        job['detailPath'] = 'jobs/' + job['id']
        if isinstance(job.get('originState'), dict):
            job['originState'] = pick(job['originState'], ('releaseTag',))
        if isinstance(job.get('interruptionInspection'), dict):
            job['interruptionInspection'] = pick(job['interruptionInspection'], ('disposition', 'detail', 'observedAt'))
        preparation = job.get('testPreparation')
        if isinstance(preparation, dict):
            receipt = preparation.get('result')
            if isinstance(receipt, dict) and isinstance(receipt.get('origin'), dict):
                # The full origin remains available through the job detail endpoint.
                summary = dict(receipt, origin=pick(receipt['origin'], ('releaseTag',)),
                               originDetailsAvailable=True)
                job['testPreparation'] = dict(preparation, result=summary)
        plan = job.get('migrationPlan')
        if isinstance(plan, dict) and isinstance(plan.get('items'), list):
            job['migrationPlan'] = dict(pick(plan, ('targetEnvironment', 'publishScope')),
                itemCount=len(plan['items']), excludedCount=sum(item.get('action') == 'SKIP_SCOPE_EXCLUDED' for item in plan['items']),
                detailsAvailable=True)
        result = job.get('result')
        if isinstance(result, dict) and job['action'] == 'check-prerequisites':
            job['result'] = dict(pick(result, ('operation', 'commit', 'releaseTag', 'status', 'finishedAt',
                'startedAt', 'packageSha256', 'limits')), checks=[pick(row, ('label', 'status', 'detail')) for row in result.get('checks', [])])
        elif isinstance(result, dict) and job['action'] in ('inspect-interruption', 'reconcile-interruption'):
            job['result'] = pick(result, ('detail',))
            job['resultDetailsAvailable'] = True
        view['jobs'].append(job)
    return view
