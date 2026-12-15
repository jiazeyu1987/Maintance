const test=require('node:test');
const assert=require('node:assert/strict');
const {sameCommittedSource}=require('./committed_source_identity.cjs');

test('accepts a Windows CRLF checkout of committed LF source',()=>{
 assert.equal(sameCommittedSource(Buffer.from('one\ntwo\n'),Buffer.from('one\r\ntwo\r\n')),true);
});

test('rejects source content edits',()=>{
 assert.equal(sameCommittedSource(Buffer.from('one\ntwo\n'),Buffer.from('one\r\nchanged\r\n')),false);
});

test('does not normalize bare carriage returns',()=>{
 assert.equal(sameCommittedSource(Buffer.from('one\ntwo\n'),Buffer.from('one\rtwo\r')),false);
});
