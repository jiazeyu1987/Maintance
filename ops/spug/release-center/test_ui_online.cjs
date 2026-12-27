const assert=require('node:assert/strict')
const {render}=require('./ui/blue-green.js')
const old='2026-12-23-22-03-26',tag='2026-12-24-14-37-17'
const state={application:{capabilities:{blueGreen:true,livePair:true,online:true}},jobs:[],
 environments:{test:{releaseTag:tag,baselineStatus:'registered',maintenance:false}},
 online:{source:tag,target:old,ready:false,revision:'JOB-65b71d0853'}}
assert.match(render(state),/预热旧版/)
state.online.ready=true
assert.match(render(state),/在线切回旧版/)
state.jobs.push({id:'JOB-a',action:'online-prepare',status:'running'})
assert.match(render(state),/id="online-switch"[^>]*disabled/)
console.log('online UI PASS')
