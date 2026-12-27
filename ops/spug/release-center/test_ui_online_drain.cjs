const assert = require('node:assert/strict')
const {render} = require('./ui/blue-green.js')
const releaseTag='2026-12-24-19-40-08'
const state={application:{capabilities:{backupPreflight:true,blueGreen:true}},
  environments:{test:{releaseTag,baselineStatus:'registered',maintenance:false}},jobs:[]}
assert.doesNotMatch(render(state),/id="online-drain"/)
state.application.capabilities.onlineDrain=true
assert.match(render(state),/id="online-drain"/)
state.jobs.push({id:'JOB-1234567890',action:'online-drain',status:'running',releaseTag})
assert.match(render(state),/id="online-drain"[^>]*disabled/)
state.jobs[0].status='succeeded'
state.jobs[0].result={elapsedMs:1104,drained:true,reopened:true,recoveryPointIssued:false}
assert.match(render(state),/1104/)
assert.match(render(state),/未生成恢复点/)
assert.doesNotMatch(render(state),/id="online-window"/)
state.application.capabilities.onlineWindow=true
assert.match(render(state),/id="online-window"/)
state.jobs.unshift({id:'JOB-0987654321',action:'online-window',releaseTag,status:'succeeded',
  result:{reopened:true,storage:{outcome:'released',elapsedMs:7599},recoveryPointIssued:false}})
assert.match(render(state),/7599/)
state.jobs[1].status='failed'
assert.doesNotMatch(render(state),/id="online-window"/)
console.log('online drain UI PASS')
