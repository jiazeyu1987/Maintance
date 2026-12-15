const test=require('node:test');
const assert=require('node:assert/strict');
const {remoteFailureSummary}=require('./remote_failure_summary.cjs');

test('keeps stable engine failure codes',()=>{
 assert.deepEqual(remoteFailureSummary('ValueError: ENGINE_SUCCESSOR_ACTIVE_WORKER'),{stderrCode:'ENGINE_SUCCESSOR_ACTIVE_WORKER'});
});

test('reports only the exception type for an unhandled Python failure',()=>{
 assert.deepEqual(remoteFailureSummary("Traceback\n  File '/private/path', line 1\nKeyError: 'secret-value'"),{stderrCode:'REMOTE_PYTHON_EXCEPTION',remoteExceptionType:'KeyError'});
});

test('classifies SSH transport errors without returning their text',()=>{
 assert.deepEqual(remoteFailureSummary('ssh: connect to host example port 22: Connection timed out'),{stderrCode:'SSH_TIMEOUT'});
});

test('does not mistake a local HTTP readiness refusal for an SSH failure',()=>{
 assert.deepEqual(remoteFailureSummary('Traceback\nurllib.error.URLError: <urlopen error [Errno 111] Connection refused>'),{stderrCode:'REMOTE_PYTHON_EXCEPTION',remoteExceptionType:'URLError'});
});

test('does not return arbitrary stderr',()=>{
 assert.deepEqual(remoteFailureSummary('sensitive diagnostic payload'),{stderrCode:'REMOTE_EXECUTION_FAILED'});
});
