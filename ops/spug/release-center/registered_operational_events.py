"""Exact, release-scoped retention of pre-existing environment events.

This never executes or edits an event. Pending events retain the original
zero-migration contract. Completed disabled events permit audited migrations,
with the expected complete schema derived from the same-package tested source.
"""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import json
import re


VERSION='registered-operational-events-v1'
COMPLETED_VERSION='completed-operational-events-v2'


def require(value,message):
    if not value:raise ValueError('Operational event contract: '+message)


def digest(value):
    # Keep the inspector's existing schema serialization, including whitespace.
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def instant(value):
    require(isinstance(value,str) and re.fullmatch(
        r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}',value),
        'explicit timestamp with numeric timezone required')
    # Registered remote runtimes include Python 3.6. Use its strict strptime
    # contract, with the numeric offset normalized before parsing.
    value=datetime.strptime(value[:-3]+value[-2:],'%Y-%m-%dT%H:%M:%S%z')
    return value.astimezone(timezone.utc)


def read_contract(profile):
    contract=profile.get('registeredOperationalEvents')
    if contract is None:return None
    require(isinstance(contract,dict) and contract.get('version') in (VERSION,COMPLETED_VERSION),'version differs')
    require(contract.get('environment')==profile.get('environment') in ('prod','backup'),'target differs')
    require(re.fullmatch(r'\d{4}(?:-\d{2}){5}',contract.get('releaseTag','')),'candidate missing')
    require(isinstance(contract.get('approvalReference'),str) and contract['approvalReference'].strip(),'approval reference missing')
    require(re.fullmatch('[a-f0-9]{64}',contract.get('databaseIdentitySha256','')),'database identity missing')
    if contract['version']==VERSION:instant(contract.get('releaseNotAfter'))
    entries=contract.get('events')
    require(isinstance(entries,list) and entries,'explicit event inventory required')
    require(all(isinstance(x,dict) and re.fullmatch('[A-Za-z0-9_]+',x.get('name',''))
                and re.fullmatch('[a-f0-9]{64}',x.get('sha256','')) for x in entries),'event identity malformed')
    require(len({x['name'] for x in entries})==len(entries),'duplicate registration')
    if contract['version']==COMPLETED_VERSION:
        source=contract.get('verifiedSourceSchema')
        require(isinstance(source,dict) and set(source)=={'tables','columns','indexes','options','triggers','routines','events'}
                and isinstance(source['tables'],list) and all(isinstance(x,str) for x in source['tables'])
                and all(isinstance(source[k],str) for k in source if k!='tables')
                and source['events']=='','complete event-free verified source schema required')
        for entry in entries:
            event=entry.get('metadata')
            require(isinstance(event,dict) and event.get('name')==entry['name'] and digest(event)==entry['sha256'],
                    'completed event metadata differs')
            require(event.get('status')=='DISABLED' and event.get('eventType')=='ONE TIME'
                    and event.get('onCompletion')=='PRESERVE' and isinstance(event.get('lastExecuted'),str)
                    and re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{1,6})?',event['lastExecuted'])
                    and isinstance(event.get('definition'),str) and event['definition'],
                    'only completed disabled preserved one-time events are supported')
    return contract


def completed_proof(contract):
    """Project the tested full schema plus the exact retained, inactive events."""
    expected=deepcopy(contract['verifiedSourceSchema'])
    events=[entry['metadata'] for entry in contract['events']]
    expected['events']='\n'.join(x['name']+'\t'+x['status']+'\t'+x['definition'] for x in sorted(events,key=lambda x:x['name']))
    return dict(version=COMPLETED_VERSION,contractSha256=digest(contract),environment=contract['environment'],
                releaseTag=contract['releaseTag'],databaseIdentitySha256=contract['databaseIdentitySha256'],
                eventNames=sorted(x['name'] for x in events),
                sourceVerifiedSchemaSha256=digest(contract['verifiedSourceSchema']),
                expectedFullSchemaSha256=digest(expected))


def inspect_events(raw,profile,events):
    contract=read_contract(profile)
    if contract is None:return None
    require(digest(raw['databaseIdentity'])==contract['databaseIdentitySha256'],'database differs')
    require(digest(raw['schema'])==raw['schemaSha256'],'full schema snapshot differs')
    require(isinstance(events,list) and all(isinstance(x,dict) for x in events),'metadata inventory missing')
    require(len({x.get('name') for x in events})==len(events),'duplicate observed event')
    expected={x['name']:x['sha256'] for x in contract['events']}
    observed={x.get('name'):x for x in events}
    # First version accepts an entirely explicit inventory. Unknown existing
    # events must be reviewed, never implicitly excluded from the comparison.
    require(set(observed)==set(expected),'unknown or missing event')
    for name,event in observed.items():
        require(digest(event)==expected[name],'metadata changed: '+name)
        if contract['version']==VERSION:
            require(event.get('status')=='ENABLED' and event.get('eventType')=='ONE TIME'
                    and event.get('onCompletion')=='PRESERVE' and event.get('lastExecuted') is None,
                    'only pending preserved one-time events are supported')
            require(instant(event.get('executeAtUtc'))>instant(contract['releaseNotAfter']),
                    'scheduled execution overlaps the release window')
    serialized='\n'.join(x['name']+'\t'+x['status']+'\t'+x['definition'] for x in sorted(events,key=lambda x:x['name']))
    require(serialized==raw['schema']['events'],'event inventory differs from full schema')
    if contract['version']==COMPLETED_VERSION:return completed_proof(contract)
    application=deepcopy(raw['schema']);application['events']=''
    return dict(version=VERSION,contractSha256=digest(contract),environment=contract['environment'],
                releaseTag=contract['releaseTag'],databaseIdentitySha256=contract['databaseIdentitySha256'],
                fullSchemaSha256=raw['schemaSha256'],applicationSchemaSha256=digest(application),
                eventNames=sorted(expected),releaseNotAfter=contract['releaseNotAfter'])


def bind_event_basis(proof,source_schema,plan,profile,release_tag):
    contract=read_contract(profile)
    require(contract is not None and isinstance(proof,dict),'registered observation required')
    require(proof.get('version')==contract['version'] and proof.get('contractSha256')==digest(contract),'proof registration differs')
    require(release_tag==proof.get('releaseTag')==contract['releaseTag'],'candidate differs')
    require(proof.get('environment')==contract['environment'] and
            proof.get('databaseIdentitySha256')==contract['databaseIdentitySha256'],'proof target differs')
    require(plan.get('status')=='passed' and isinstance(plan.get('items'),list),'audited migration plan required')
    if contract['version']==COMPLETED_VERSION:
        require(proof==completed_proof(contract),'completed event projection differs')
        require(proof['sourceVerifiedSchemaSha256']==source_schema,'schema is not the same-package tested source')
        return dict(version=COMPLETED_VERSION,observation=deepcopy(proof),sourceVerifiedSchemaSha256=source_schema,
                    expectedFullSchemaSha256=proof['expectedFullSchemaSha256'])
    require(not any(item.get('action')=='APPLY' for item in plan['items']),'zero-migration plan required')
    require(proof.get('applicationSchemaSha256')==source_schema,'application schema differs from tested package')
    require(re.fullmatch('[a-f0-9]{64}',proof.get('fullSchemaSha256','')),'full target schema missing')
    return dict(version=VERSION,observation=deepcopy(proof),sourceVerifiedSchemaSha256=source_schema,
                expectedFullSchemaSha256=proof['fullSchemaSha256'])


def require_release_window(proof,operation_seconds,now=None):
    require(type(operation_seconds) is int and operation_seconds>0,'positive operation budget required')
    if proof.get('version')==COMPLETED_VERSION:return
    now=now or datetime.now(timezone.utc)
    require(now.tzinfo is not None,'current time timezone required')
    require(now+timedelta(seconds=operation_seconds)<instant(proof['releaseNotAfter']),
            'insufficient release window before scheduled execution')
