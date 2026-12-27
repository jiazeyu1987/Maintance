const assert = require('node:assert/strict')
const {render, command} = require('./ui/blue-green.js')
const tag = '2026-12-23-22-03-26'
const state = {application:{capabilities:{blueGreen:true}}, environments:{test:{releaseTag:tag,maintenance:false,baselineStatus:'registered'}}, jobs:[]}
assert.throws(() => command(tag,'PROD','a'.repeat(32)))
assert.deepEqual(command(tag,'TEST','a'.repeat(32)), {target:'test',applicationId:'intruoyi',confirmation:'TEST',releaseTag:tag,requestId:'a'.repeat(32)})
assert.match(render(state),/开始演练/)
assert.doesNotMatch(render(state),/promote-prod|publish-test/)
state.jobs.push({id:'abc',action:'blue-green-drill',status:'running'})
assert.match(render(state),/disabled/)
state.jobs[0].status='failed'
state.jobs[0].error='<bad>'
assert.match(render(state), /&lt;bad&gt;/)
assert.match(require('fs').readFileSync('ui/app.js','utf8'),/blue-green.html/)
console.log('Blue-green UI PASS')
