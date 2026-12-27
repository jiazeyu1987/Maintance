const assert=require('node:assert/strict')
const {render,liveCommand}=require('./ui/blue-green.js')
const old='2026-12-23-22-03-26',tag='2026-12-24-12-00-00',id='JOB-123456abcd'
const state={application:{capabilities:{blueGreen:true,livePair:true}},jobs:[],packages:[{releaseTag:tag,stage:'built'}],
 environments:{test:{releaseTag:old,maintenance:false,baselineStatus:'registered'}}}
assert.match(render(state),/发布新版/)
state.livePair={previousTag:old,releaseTag:tag,revision:id,deploymentId:id}
state.environments.test.releaseTag=tag
assert.match(render(state),/切回旧版/)
assert.throws(()=>liveCommand(state.livePair,tag,'TEST','a'.repeat(32)))
assert.equal(liveCommand(state.livePair,tag,'TEST '+old,'a'.repeat(32)).sourceTag,tag)
state.environments.test.releaseTag=old
assert.match(render(state),/重新切到新版/)
assert.doesNotMatch(render(state),/promote-prod|mark-tested/)
console.log('live-pair UI PASS')
