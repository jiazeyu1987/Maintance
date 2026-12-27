'use strict'

const action = 'blue-green-drill'
const escapeText = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]))
const field = (label, value) => `<div class="kv"><span>${label}</span><b class="mono">${escapeText(value)}</b></div>`
const card = (title, html) => `<section class="card"><div class="cardhead"><h2>${title}</h2></div><div class="pad">${html}</div></section>`
const status = {running:'演练中', succeeded:'通过', failed:'失败', interrupted:'中断待核对'}

function command(releaseTag, confirmation, requestId) {
  if (confirmation !== 'TEST') throw Error('请输入 TEST 确认，仅限测试服')
  return {applicationId:'intruoyi',target:'test',releaseTag,confirmation,requestId}
}

function liveCommand(pair, current, confirmation, requestId) {
  const {previousTag, releaseTag} = pair
  const target = current === releaseTag ? previousTag : releaseTag
  if (![previousTag,releaseTag].includes(current) || confirmation !== 'TEST '+target) {
    throw Error('请核对当前版本并按提示输入完整确认文字')
  }
  return {applicationId:'intruoyi',target:'test',blueGreen:true,requestId,confirmation,releaseTag,previousTag,
    ...(pair.deploymentId ? {sourceTag:current,deploymentId:pair.deploymentId,revision:pair.revision} : {})}
}

function candidate(state) {
  const previousTag = state.environments.test?.releaseTag
  const pkg = state.packages?.find(p => p.stage === 'built' && p.releaseTag > previousTag &&
    !p.abandoned && !p.artifactsPruned && !p.portableLocalOmission)
  return pkg && {previousTag, releaseTag:pkg.releaseTag}
}

function onlinePanel(state, disabled) {
  const pair=state.online
  if (!state.application.capabilities.online || !pair) return ''
  const {source,target,ready,publish,loginFailed}=pair
  const build=candidate(state)
  const button=(id,text) => `<button id="online-${id}" class="${id==='cancel' || (id==='switch' && target<source)?'danger':'primary'}" ${disabled?'disabled':''}>${text}</button>`
  const details=field('当前版本',source)+field('目标版本',target)+
    field('备用状态',loginFailed?'登录失败，需释放':ready?'预热及登录通过':'尚未预热')+
    field('待发布完整包',build?.releaseTag || '暂无')
  const links='<a href="./?app=intruoyi&amp;page=1&amp;online=1">在线构建</a> <a href="./?app=intruoyi&amp;page=3">发布前检查</a>'
  const controls=ready ? (loginFailed?'':button('switch',publish?'在线发布新版':target<source?'在线切回旧版':'在线切到新版'))+
    button('cancel','释放备用实例') : button('prepare',target<source?'预热旧版':'预热新版')+
    (build && build.releaseTag!==target ? button('new','预热待发布包') : '')
  const rows=state.jobs.filter(j=>j.action.startsWith('online-') || j.payload?.online).slice(0,10).map(j=>
    '<tr>'+[j.id,{'online-prepare':'预热','online-cancel':'释放','publish-test':'在线发布','online-switch':'在线切换'}[j.action],
      j.releaseTag,j.status==='running'?'执行中':status[j.status],j.result?.routeMs!=null?j.result.routeMs+' ms':'—',
      j.error || (j.result?.login==='passed'?'登录通过':j.currentStep)].map(v=>'<td>'+escapeText(v)+'</td>').join('')+'</tr>').join('')
  const rules='<p>从在线构建进入，保持提前停写关闭。通过发布前检查后预热新包，验证通过再切换。原地址对所有用户生效，已打开页面请刷新。</p>'+
    '<p>仅用于数据兼容且无待执行迁移的完整版本。不会新建停机备份，回退只切程序，保留已写入的数据。释放备用实例后须重新预热。</p>'
  return '<div class="grid two">'+card('测试服在线蓝绿',details+'<div class="actions">'+links+controls+'</div>')+
    card('在线发布与手动回退',rules)+'</div>'+(rows?card('在线记录','<div class="database-scroll"><table><thead><tr><th>任务</th><th>操作</th><th>版本</th><th>状态</th><th>入口切换</th><th>进度或错误</th></tr></thead><tbody>'+rows+'</tbody></table></div>'):'')
}

function archiveReviewHtml(rows) {
  if (!rows?.length) return ''
  const labels = {
    PENDING:'历史测试归档，已登记待审核',
    HISTORICAL_TEST:'已审核确认历史测试用途',
    REJECTED:'审核驳回，按业务风险处理',
    INVALID:'审核材料无效，按业务风险处理',
    CHANGED:'登记事实变化，按业务风险处理',
    BUSINESS:'未登记，按业务风险处理'
  }
  let body = '<p>缺件分类仅用于追查。所有缺件均阻止封存，归档和审计记录保留。</p>'
  const bindings = []
  for (const row of rows) {
    const parts = [labels[row.status] || labels.BUSINESS]
    if (row.caseId) parts.push(row.caseId)
    if (row.binding) {
      parts.push('缺件原因未查明')
      bindings.push(row.binding)
    }
    if (row.ticket) parts.push('审核单 '+row.ticket)
    body += field('档案 '+escapeText(row.archiveId)+' 分类',parts.join(' · '))
  }
  if (bindings.length) {
    const raw = encodeURIComponent(JSON.stringify(bindings,null,2))
    body += '<p><a download="TEST58-archive-review.json" href="data:application/json;charset=utf-8,'+
      raw+'">下载归档异常审核清单</a>　请由独立审核人逐项核实并签署。</p>'
  }
  return body
}

function applicationDrill(state,disabled,restore) {
  const r=restore.result
  if (!state.application.capabilities.isolatedApp || r?.scope!=='TEST58_DATA_ONLY' || !r.isolated ||
      r.state!=='DATA_VERIFIED'||r.job!==restore.id||r.recoveryPointIssued!==false) return ''
  const job=state.jobs.find(j=>j.action.startsWith('app-')&&j.payload?.restoreJobId===restore.id)
  let body='<p>用同一在线备份在 .59 建立独立应用副本。保留原恢复库、附件和备份，副本仅供隔离验收。</p>'+
    field('已核对的数据恢复',restore.id)
  if (job) body+=field('应用任务',job.id+' · '+(job.error||status[job.status]))
  const m=job?.result?.manifest
  const preview=job?.action==='app-preview'&&job.status==='succeeded'&&
    m?.scope==='TEST58_APP_COPY'&&m.restoreJobId===restore.id
  if (preview) body+=field('空目标','.59 · '+job.id)+field('数据盘','可用 '+(m.freeBytes/2**30).toFixed(1)+
    ' GiB，预计需 '+(m.requiredBytes/2**30).toFixed(1)+' GiB')+field('目标指纹',m.targetFingerprint)+
    field('有效至',new Date(m.expiresAt*1000).toLocaleString())
  const button=(id,text)=>'<button id="'+id+'" '+(disabled?'disabled':'')+'>'+text+'</button>'
  if (!job||job.action==='app-preview') {
    body+='<div class="actions">'+button('app-preview','预览应用副本')+
      (preview&&m.expiresAt*1000>Date.now()?button('app-copy','创建独立应用副本'):'')+'</div>'
  } else if (job.action==='app-copy'&&job.status==='succeeded') {
    body+=field('独立副本',job.result.tables+' 张表 · '+job.result.rows+' 行 · '+job.result.versions+' 个对象版本')
    if (job.result.scope==='TEST58_APP_COPY'&&job.result.isolated&&job.id===job.result.job&&job.result.state==='DATA_VERIFIED') {
      body+='<p>仅切换本次副本的三个存储容器，使用独立凭据启动同版前后端。无外部网络，登录记录写入副本。</p>'+
        '<div class="actions">'+button('app-start','启动隔离应用')+'</div>'
    }
  } else if (job.action==='app-start'&&job.status==='failed'&&job.error==='APP_BACKEND_EXIT'&&!job.resolution) {
    body+='<p>仅在确认旧副本表名大小写规则与源库不一致、应用从未开放时，允许新建数据库。保留旧库与原备份，复用本副本附件和缓存。</p>'+
      '<div class="actions">'+button('app-rebuild','按源库设置重建并启动')+'</div>'
  } else if (job.action==='app-rebuild'&&job.status==='failed'&&job.error==='REPLICA_DISK'&&!job.resolution) {
    body+='<p>仅当新库完整、只读且未启用时，重新核对每张表和可用容量后继续。保留失败记录，不重复导入。</p>'+
      '<div class="actions">'+button('app-resume','核对已导入的新库并继续')+'</div>'
  } else if (job.action==='app-resume'&&job.status==='failed'&&job.error==='APP_BACKEND_EXIT'&&!job.resolution) {
    body+='<p>仅重试未开放的应用进程，保留现有副本数据和原失败记录。</p>'+
      '<div class="actions">'+button('app-retry','重试隔离应用启动')+'</div>'
  } else if (['app-start','app-rebuild','app-resume','app-retry'].includes(job.action)&&job.status==='succeeded'&&job.result?.state==='APP_READY') {
    body+=field('隔离应用',job.result.releaseTag+' · 仅本机隧道访问')+
      field('启动检查','前端 '+job.result.frontend+' · 后端 '+job.result.backend+' · 对外端口 '+job.result.publishedPorts)+
      field('副本任务',job.result.copyJobId)+'<p>应用健康检查已通过，登录、业务和附件须在隔离页面单独验证。</p>'
  }
  return card('在线备份 · 隔离应用验收',body)
}

function dataPanel(state,disabled) {
  if (!state.application.capabilities.onlineData) return ''
  const tag=state.environments.test.releaseTag
  const full=state.jobs.find(j=>j.action==='online-acquire' && j.releaseTag===tag)
  if (full?.status!=='succeeded' || full.result?.state!=='UNSEALED' || full.result?.recoveryPointIssued!==false) return ''
  const last=state.jobs.find(j=>['data-preview','data-restore'].includes(j.action) &&
    j.releaseTag===tag && j.payload?.captureJobId===full.id)
  let body=field('在线采集',full.id+' · '+tag)+
    '<p>从 .59 原包恢复到新建的隔离目录。仅运行 MySQL、Redis 和 MinIO，使用新凭据，不开放外部端口，不停写 .58。保留原环境和备份。</p>'+
    '<p>受保护对象继续法律保留，合规保留期至少一小时。此演练不启动应用、不处理历史差异、不签发业务恢复点。</p>'
  if (last) body+=field('最近任务',last.id+' · '+(last.createdAt || '')+' · '+
    (last.status==='succeeded'?'已完成':last.error || last.currentStep || status[last.status]))
  const m=last?.result?.manifest
  const preview=last?.action==='data-preview' && last.status==='succeeded' &&
    m?.scope==='TEST58_DATA_ONLY' && m.captureJobId===full.id
  if (preview) {
    body+=field('空目标','172.30.30.59 · '+last.id)+
      field('恢复范围',m.tables+' 张表 · '+m.keys+' 个缓存键 · '+m.versions+' 个对象版本')+
      field('数据盘','可用 '+(m.freeBytes/2**30).toFixed(1)+' GiB，预计需 '+(m.requiredBytes/2**30).toFixed(1)+' GiB')+
      field('清单摘要',m.manifestDigest)+field('目标指纹',m.targetFingerprint)+
      field('签名预览有效至',new Date(m.expiresAt*1000).toLocaleString())
  }
  if (last?.action==='data-restore' && last.status==='succeeded') {
    const r=last.result
    body+=field('隔离数据核对',r.tables+' 张表，'+r.rows+' 行，'+r.keys+' 个缓存键，'+r.versions+' 个对象版本')+
      field('演练用时',(r.elapsedMs/1000).toFixed(1)+' 秒')
  } else if (last?.action!=='data-restore' || last.status==='failed') {
    body+='<div class="actions"><button id="data-preview" '+(disabled?'disabled':'')+'>预览隔离数据恢复</button>'
    if (preview && m.expiresAt*1000>Date.now()) {
      body+='<button id="data-restore" '+(disabled?'disabled':'')+'>执行隔离数据恢复</button>'
    }
    body+='</div>'
  }
  return card('在线备份 · 隔离数据恢复',body)+
    (last?.action==='data-restore'&&last.status==='succeeded'?applicationDrill(state,disabled,last):'')
}

function reviewPanel(state,disabled) {
  if (!state.application.capabilities.onlineReview) return ''
  const tag=state.environments.test?.releaseTag
  const full=state.jobs.find(j=>j.action==='online-acquire' && j.releaseTag===tag)
  if (full?.status!=='succeeded' || full.result?.state!=='UNSEALED' ||
      full.result?.recoveryPointIssued!==false || !(full.result.verifiedFiles>0)) return ''
  const job=state.jobs.find(j=>j.action==='online-review' && j.releaseTag===tag && j.payload?.captureJobId===full.id)
  const result=job?.result
  let body=field('原采集',full.id+' · '+tag)+
    '<p>只读比对 .58 当前登记和 .59 采集文件。不会再次限写或导入数据。尚未签发完整业务恢复点，业务系统恢复未开放。</p>'
  if (job) body+=field('最近核对',job.id+' · '+(job.createdAt || '')+' · '+
    (job.status==='succeeded'?'核对结束':job.error || job.currentStep || status[job.status]))
  if (job?.status==='succeeded') {
    if (result?.captureJobId!==full.id || result.state!=='BLOCKED' || result.recoveryPointIssued!==false) {
      body+='<p role="alert">核对结果与原采集不符，请检查任务记录。</p>'
    } else {
      body+=field('核对用时',(result.elapsedMs/1000).toFixed(3)+' 秒')+
        field('历史签名',result.signatureCount+' 条有效记录，涉及 '+result.versionCount+' 个密钥版本')+
        field('验签报告',result.attestation.state==='SIGNED' ?
          (result.attestation.expiresAt*1000>Date.now()?'报告签名通过，需复核托管及验签记录':'报告已过期，请重新核对') :
          '缺少独立托管及隔离验签报告')
      for (const row of result.missing) {
        body+=field('档案 '+escapeText(row.archiveId),(row.state==='DELETED'?'登记已删除':'缺少文件登记')+
          '，应为 '+row.expectedBytes+' 字节，内容匹配 '+row.matches+' 个版本')
      }
      body += archiveReviewHtml(result.archiveReview)
      if (result.signatureFiles) {
        const f=result.signatureFiles
        body+=field('签名关联文件','源文件 '+f.source+'，签名图片 '+f.image+'，受控副本 '+f.copy+
          '，三项齐全 '+f.complete+' / '+f.signatures+'。仅核对长度和摘要，仍需独立验签。')
      }
      if (result.waveInventory) {
        const w=result.waveInventory
        body+=field('采集内 WAV 结构',w.total+' 个对象，容器长度一致 '+w.consistent+'，结构异常 '+w.invalid+
          '，其中声明偏长 '+w.headerLonger+'，未识别 '+w.notWave)+
          field('WAV 与当前登记','有登记且结构异常 '+w.registeredInvalid+'，未关联当前登记 '+w.unregistered)+
          '<p>以下仅列出登记大小不匹配或找不到文件的路径。文件头声明偏长无法证明讲解缺失。</p>'
      }
      const formats={CONSISTENT:'WAV 容器长度一致',NOT_WAVE:'未识别为标准 WAV',INVALID:'WAV 结构异常',MISSING:'未找到对象'}
      body+=field('展厅 WAV',result.wavePaths+' 个路径，所有登记均不匹配或缺失 '+result.waveIssues.length+' 个')
      for (const row of result.waveIssues) {
        body+=field('文件登记 '+escapeText(row.fileIds.join('、')),formats[row.status]+
          (row.bytes==null?'':'，实际 '+row.bytes+' 字节，登记 '+(row.registeredBytes || []).join('、')+' 字节'))
      }
      if (result.binding) {
        const raw=encodeURIComponent(JSON.stringify(result.binding,null,2))
        body+='<p><a download="'+escapeText(full.id)+'-binding.json" href="data:application/json;charset=utf-8,'+raw+
          '">下载验签范围清单</a>　请由独立保管方核对并提供签署报告。清单不含密钥。</p>'
      }
    }
  }
  return card('封存与隔离恢复',body+'<div class="actions"><button id="online-review" '+
    (disabled?'disabled':'')+'>核对封存与恢复材料</button></div>')
}

function backupPanel(state, disabled) {
  if (!state.application.capabilities.backupPreflight) return ''
  const current = state.environments.test?.releaseTag
  const job = state.jobs.find(j => j.action === 'backup-preflight' && j.releaseTag === current)
  const result = job?.result
  const reasons = {
    COMMON_SNAPSHOT_UNPROVEN:'无法确认数据库、缓存与附件能恢复到同一时点',
    CLIENT_SCOPE:'有未登记的数据库连接来源', BUCKET_SCOPE:'实际附件桶与登记清单不一致',
    UNVERSIONED_BUCKET:'有附件桶未启用版本控制', NON_INNODB:'有非 InnoDB 业务表',
    ACTIVE_TRANSACTIONS:'检测到活动事务', MISSING_OBJECTS:'部分引用找不到附件',
    SOURCE_SIZE_MISMATCH:'源文件大小与登记不符', TARGET_OCCUPIED:'隔离目录已占用',
    BATCH_ARCHIVE:'封存批记录的文件核对未通过', CONTROLLED_COPY:'受控副本文件核对未通过',
    ARCHIVE_PROTECTION:'部分归档版本没有生效中的保留期或法律保留',
    ARCHIVE_REPLICA_UNPROVEN:'本次检查未验证独立归档副本',
    SIGNATURE_RECOVERY_UNPROVEN:'本次检查未验证恢复后的历史签名验签'
  }
  let info = '<p>本次检查会读取测试服 .58 当前数据和备份服 .59 数据盘状态，不停写、不复制数据。</p>'
  if (job) info += field('最近检查',job.id + ' · ' + (job.createdAt || ''))
  if (job?.status === 'succeeded' && result?.source?.releaseTag === current) {
    const refs = result.source.references
    info += field('检查结果','无法确认可恢复，未生成恢复点') +
      field('测试服版本',current) + field('业务表',result.source.tables) +
      field('已登记附件路径',refs.paths+' 个，缺失 '+refs.missing+' 个，大小不符 '+refs.unmatchedSizes+' 个') +
      (refs.differentRows !== undefined ? field('大小差异',
        refs.differentRows+' 条登记与当前对象大小不同，其中 '+refs.unmatchedRows+
        ' 条所在路径没有任何匹配的大小记录') : '') +
      (result.source.documents ? ['batch','copies'].map(key => {
        const item = result.source.documents[key]
        return field(key === 'batch' ? '封存批记录' : '签名关联副本',
          '文件核对通过 '+item.verified+' / '+item.total+'，缺少文件登记 '+item.missingRegistration+' 条')
      }).join('') : '') +
      archiveReviewHtml(result.archiveReview) +
      (result.source.protected ? field('受保护桶实读',result.source.protected.versions+' 个版本，'+
        '法律保留 '+result.source.protected.held+' 个，无有效保护 '+result.source.protected.unprotected+' 个') : '') +
      (result.archiveReadback ? field('隔离副本复核',result.archiveReadback.jobId+' · '+
         result.archiveReadback.checked+' 个版本与当前源一致') : '') +
      field('备份服数据盘可用空间',(result.destination.freeBytes/2**30).toFixed(1)+' GiB') +
      '<ul>'+result.blockers.map(code => '<li>'+escapeText(reasons[code] || code)+'</li>').join('')+'</ul>'
  } else if (job) {
    info += field('检查状态', job.status === 'running' ? '正在检查' : job.error || '未取得有效结果')
  }
  let exercise = ''
  if (state.application.capabilities.onlineDrain) {
    const last = state.jobs.find(j => j.action === 'online-drain' && j.releaseTag === current)
    info += '<p>应用限写演练会让新写入短暂等待，最长 8 秒。仅适用于已启用限写的测试版，不复制数据。</p>'
    if (last) info += field('限写演练', last.id + ' · ' + (last.status === 'succeeded' &&
      last.result?.drained && last.result?.reopened ? '已排空并恢复，核验用时 '+last.result.elapsedMs+' 毫秒，未生成恢复点' :
      last.status === 'running' ? '正在核验' : last.error || '未通过'))
    exercise = '<button id="online-drain" '+(disabled ? 'disabled' : '')+'>验证应用限写</button>'
    if (state.application.capabilities.onlineWindow) {
      const trial = state.jobs.find(j => j.action === 'online-window' && j.releaseTag === current)
      if (trial) info += field('联合限写',trial.id+' · '+(trial.status === 'succeeded' &&
        trial.result?.storage?.outcome === 'released' && trial.result.reopened &&
        trial.result.recoveryPointIssued === false ? '已解除联合限写，存储检查耗时 '+
        trial.result.storage.elapsedMs+' 毫秒，未生成恢复点' :
        trial.status === 'running' ? '正在核验' : trial.error || '未通过'))
      if (last?.status === 'succeeded' && last.result?.drained && last.result?.reopened &&
        last.result.recoveryPointIssued === false) {
        info += '<p>联合验证会暂时限制应用、数据库、缓存及 5 个附件账号写入，最长 29 秒。请在测试服空闲时执行。</p>'
        exercise += '<button id="online-window" '+(disabled ? 'disabled' : '')+'>验证联合限写</button>'
      }
    }
  }
  if (state.application.capabilities.archiveReplica) {
    const copy = state.jobs.find(j => j.action === 'archive-replica' && j.releaseTag === current)
    if (copy) {
      const ok = copy.status === 'succeeded' && copy.result?.versions > 0 &&
        copy.result.checked === copy.result.versions && copy.result.recoveryPointIssued === false
      if (copy.canResumeArchive && copy.status==='failed') {
        exercise += '<button id="archive-replica" '+(disabled ? 'disabled' : '')+'>续传原归档副本</button>'
      }
      info += field('审查服隔离归档副本',copy.id+' · '+(ok ?
        copy.result.checked+' 个版本已逐一回读，用时 '+(copy.result.elapsedMs/1000).toFixed(1)+' 秒，未生成完整恢复点' :
        copy.status === 'running' ? '正在复制和校验' : copy.error || '请核对原任务'))
    } else {
      info += '<p>仅复制 .58 的受保护归档到 .59 独立存储，保留全部版本与法律保留。不会切换读取地址。</p>'
      exercise += '<button id="archive-replica" '+(disabled ? 'disabled' : '')+'>建立隔离归档副本</button>'
    }
  }
  if (state.application.capabilities.onlineAcquisition) {
    const full = state.jobs.find(j => j.action==='online-acquire' && j.releaseTag===current)
    if (full) {
      const proof=full.result
      const checked=full.status==='succeeded' && proof?.state==='UNSEALED' &&
        proof.recoveryPointIssued===false && proof.verifiedFiles>0
      info += field('全量采集',full.id+' · '+(checked ?
        proof.verifiedFiles+' 个文件已核对，未封存，不能恢复' :
        full.status==='running' ? full.currentStep || '执行中' : full.error || '请核对原任务'))
      if (checked && proof.window) info += field('采集用时',(proof.elapsedMs/1000).toFixed(1)+
        ' 秒，应用限写 '+(proof.window.elapsedMs/1000).toFixed(3)+' 秒')
    } else if (job?.status==='succeeded' && result?.source?.releaseTag===current &&
        result.archiveReadback && result.recoveryPointIssued===false) {
      info += '<p>全量采集期间测试服会短暂限写，最长 29 秒。采集结果保留在独立目录，未封存前不能用于恢复。</p>'
      exercise += '<button id="online-acquire" '+(disabled?'disabled':'')+'>采集全量数据到 .59</button>'
    }
  }
  return card('测试服在线备份预检',info+'<div class="actions"><button id="backup-check" '+
    (disabled ? 'disabled' : '')+'>检查备份条件</button>'+exercise+'</div>')
}

function livePanel(state, disabled) {
  if (state.online?.active || state.online?.ready) return ''
  if (!state.application.capabilities.livePair) return ''
  const current = state.environments.test?.releaseTag
  const pair = state.livePair
  const build = candidate(state)
  const back = current === pair?.releaseTag
  const history = state.jobs.filter(j => j.action === 'blue-green-switch' ||
    (j.action === 'publish-test' && j.payload?.blueGreen)).slice(0,8)
  const button = (id,label) => `<button id="${id}" class="${id==='switch' && back?'danger':'primary'}"
    ${disabled?'disabled':''}>${label}</button>`
  const info = field('当前版本',current || '未登记') + field('待发布完整包',build?.releaseTag || '暂无') +
    (pair ? field('可切换版本',back ? pair.previousTag : pair.releaseTag) : '')
  const actions = '<div class="actions"><a href="./?app=intruoyi&amp;page=1">构建完整包</a>'+
    '<a href="./?app=intruoyi&amp;page=3">发布前检查</a>'+
    (build ? button('publish','发布新版') : '')+
    (pair ? button('switch',back?'切回旧版':'重新切到新版') : '')+'</div>'
  const records = history.map(j => `<tr><td>${escapeText(j.id)}</td>
    <td>${j.action==='publish-test'?'发布新版':j.payload.sourceTag===j.releaseTag?'切回旧版':'重新切到新版'}</td>
    <td>${escapeText(j.activatedTag || (j.action==='publish-test'?j.releaseTag:'—'))}</td>
    <td>${escapeText(j.status==='running'?'执行中':status[j.status])}</td>
    <td>${escapeText(j.error || j.currentStep || '—')}</td></tr>`).join('')
  return `<div class="grid two">${card('测试服全员切换',info+actions)}
    ${card('发布与回退范围','<p>原地址 172.30.30.58:8081 对所有用户生效。前后端成对切换，停写和启动期间暂时不可用。</p><p>仅支持无需执行迁移的完整包。发现业务问题时可手动切回上一版，已写入的数据保留。</p>')}</div>
    ${records ? card('全员切换记录','<div class="database-scroll"><table><thead><tr><th>任务</th><th>操作</th><th>版本</th><th>状态</th><th>进度或错误</th></tr></thead><tbody>'+records+'</tbody></table></div>'):''}`
}

function render(state, view={}) {
  if (!state.application?.capabilities?.blueGreen) throw Error('当前执行器尚未启用蓝绿演练')
  const test = state.environments.test
  const busy = state.jobs.find(j => j.status === 'running' || j.status === 'interrupted' && !j.resolution)
  const jobs = state.jobs.filter(j => j.action === action)
  const last = jobs[0]
  const ready = test?.releaseTag && test.baselineStatus === 'registered' && test.maintenance === false &&
    !test.maintenanceUnknown && !test.recoveryPending && !test.runtimeOpeningPending &&
    !test.frontendPatchTag && !test.backendPatchTag && !Object.values(test.readOnly || {}).some(Boolean)
  const disabled = !ready || busy || view.submitting
  const result = last?.result
  const stats = result ? field('蓝 → 绿',result.forwardMs+' ms') + field('绿 → 蓝',result.backMs+' ms') +
    field('网关连续采样',result.samples+' 次通过') +
    field('原服务复核',result.liveUnchanged ? '首页 200 · 后端 UP · 容器未变' : '待核对') +
    field('演练容器',result.cleaned ? '已清理' : '待核对') :
    escapeText(last?.error || (last ? status[last.status] : '尚无演练记录'))
  const rows = jobs.map(j => `<tr><td>${escapeText(j.createdAt)}</td><td>${escapeText(j.id)}</td>
    <td>${escapeText(j.releaseTag)}</td><td>${escapeText(status[j.status])}</td>
    <td>${j.result ? escapeText(j.result.forwardMs+' / '+j.result.backMs+' ms · '+j.result.samples+' 次') : escapeText(j.error || '—')}</td></tr>`).join('')
  return `<div class="heading"><div><h1>测试服蓝绿演练</h1>
    <div class="sub">IntRuoyi · 测试服发布与回退</div></div>
    <div class="actions"><button id="refresh">刷新状态</button></div></div>
    ${view.error ? '<div role="alert" class="errorbox">'+escapeText(view.error)+'</div>' : ''}
    ${view.message ? '<div class="notice" role="status">'+escapeText(view.message)+'</div>' : ''}
    ${busy ? '<div class="notice warn">任务占用或待核对　'+escapeText(busy.id)+'</div>' : ''}
    ${!ready ? '<div class="notice warn">需要已登记、开放且无补丁的测试服完整版本。</div>' : ''}
    ${onlinePanel(state,disabled)}
    ${backupPanel(state,disabled)}
    ${dataPanel(state,disabled)}
    ${reviewPanel(state,disabled)}
    ${livePanel(state,disabled)}
    <div class="heading"><div><h1>同版前端隔离演练</h1></div>
    <div class="actions"><button id="start" ${disabled ? 'disabled' : ''}>开始演练</button></div></div>
    <div class="grid two">
    ${card('演练范围',field('目标','172.30.30.58') + field('当前版本',test?.releaseTag || '未登记') +
      '<p>复制两份当前前端，在独立网关内切换并回切。每次核对首页摘要和版本文件。</p><p class="sub">不接管用户流量，不启动第二个后端。仅探测原后端健康，不验证登录或业务写入。</p>')}
    ${card('最近一次演练'+(last ? ' · '+status[last.status] : ''),stats)}
    </div>
    ${card('演练记录',rows ? '<div class="database-scroll"><table><thead><tr><th>时间</th><th>任务编号</th><th>版本</th><th>结果</th><th>切换 / 回切耗时及采样</th></tr></thead><tbody>'+rows+'</tbody></table></div>' : '执行后将在此保留任务编号和结果。')}`
}

async function api(path, payload) {
  const token = localStorage.getItem('token')
  if (!token) throw Error('请先登录 Spug')
  const response = await fetch('/release-center/api/applications/intruoyi/'+path, {
    method: payload ? 'POST' : 'GET', cache:'no-store',
    headers:{'Content-Type':'application/json','X-Token':token},body:JSON.stringify(payload)
  })
  const data = await response.json()
  if (!response.ok || data.error) throw Error(data.error || '请求失败 '+response.status)
  return data
}

function start() {
  const app = document.getElementById('app')
  const view = {}
  let state, reading = false
  async function refresh() {
    if (reading || view.submitting) return
    reading = true
    try {
      state = await api('ui-state')
      app.innerHTML = render(state,view)
    } catch (error) {
      state = null
      app.innerHTML = '<div class="errorbox" role="alert">'+escapeText(error.message)+'</div><button id="refresh">重新读取</button>'
    } finally {
      reading = false
    }
  }
  app.addEventListener('click', async event => {
    if (reading || view.submitting) return
    if (event.target.id === 'refresh') return refresh()
    const id = event.target.id
    if (['online-drain','online-window'].includes(id) && !event.target.disabled) {
      const joint = id === 'online-window'
      const prefix = joint ? 'WINDOW ' : 'DRAIN '
      const releaseTag = state.environments.test.releaseTag
      const confirmation = window.prompt((joint ? '测试服 .58 联合限写最多 29 秒，涉及 5 个附件账号。' :
        '测试服 .58 应用写入最多等待 8 秒。')+'不生成备份。确认请输入 '+prefix+releaseTag)
      if (confirmation === null) return
      view.submitting = true
      view.message = view.error = ''
      const requestId = crypto.randomUUID().replaceAll('-', '')
      app.innerHTML = render(state,view)
      try {
        if (confirmation !== prefix+releaseTag) throw Error('确认文字与当前版本不符')
        const job = await api('actions/'+id,{applicationId:'intruoyi',target:'test',
          online:true,releaseTag,confirmation,requestId})
        view.message = (joint ? '已提交联合限写演练 ' : '已提交应用限写演练 ')+job.id
      } catch (error) {
        view.error = error.message+'。请先核对演练记录。请求编号 '+requestId
      } finally {
        view.submitting = false
      }
      return refresh()
    }
    if (['app-preview','app-copy','app-start','app-rebuild','app-resume','app-retry'].includes(id) && !event.target.disabled) {
      const releaseTag=state.environments.test.releaseTag
      const restore=state.jobs.find(j=>j.action==='data-restore'&&j.releaseTag===releaseTag&&j.status==='succeeded')
      const payload={applicationId:'intruoyi',target:'test',releaseTag,captureJobId:restore.payload.captureJobId,
        restoreJobId:restore.id,backupKind:'FULL',requestId:crypto.randomUUID().replaceAll('-','')}
      if (id==='app-retry') {
        const failed=state.jobs.find(j=>j.action==='app-resume'&&j.payload?.restoreJobId===restore.id)
        const confirmation=window.prompt('仅重试 .59 未开放的隔离应用。请输入 RETRY '+failed.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:failed.payload.previewJobId,copyJobId:failed.payload.copyJobId,
          originalJobId:failed.payload.originalJobId,rebuildJobId:failed.payload.rebuildJobId,resumeJobId:failed.id})
      }
      if (id==='app-resume') {
        const failed=state.jobs.find(j=>j.action==='app-rebuild'&&j.payload?.restoreJobId===restore.id)
        const confirmation=window.prompt('仅复核 .59 新库并续启隔离应用。请输入 RESUME '+failed.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:failed.payload.previewJobId,
          copyJobId:failed.payload.copyJobId,originalJobId:failed.payload.originalJobId,rebuildJobId:failed.id})
      }
      if (id==='app-rebuild') {
        const failed=state.jobs.find(j=>j.action==='app-start'&&j.payload?.restoreJobId===restore.id)
        const confirmation=window.prompt('仅重建 .59 应用副本的数据库，保留旧库。请输入 REBUILD '+failed.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:failed.payload.previewJobId,
          copyJobId:failed.payload.copyJobId,originalJobId:failed.id})
      }
      if (id==='app-start') {
        const copy=state.jobs.find(j=>j.action==='app-copy'&&j.payload?.restoreJobId===restore.id)
        const confirmation=window.prompt('仅在 .59 启动已核对的应用副本，保留原数据。请输入 START '+copy.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:copy.result.previewJobId,copyJobId:copy.id})
      }
      if (id==='app-copy') {
        const preview=state.jobs.find(j=>j.action==='app-preview'&&j.payload?.restoreJobId===restore.id)
        const confirmation=window.prompt('只在 .59 新目录创建应用副本，保留原恢复库。请输入 COPY '+preview.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:preview.id,candidateId:preview.result.manifest.candidateId})
      }
      view.submitting=true
      view.error=view.message=''
      app.innerHTML=render(state,view)
      try {
        const job=await api('actions/'+id,payload)
        view.message='已提交 '+job.id
      } catch (error) {
        view.error=error.message+'。请核对任务编号，避免重复提交。请求编号 '+payload.requestId
      } finally {
        view.submitting=false
      }
      return refresh()
    }
    if (['data-preview','data-restore'].includes(id) && !event.target.disabled) {
      const releaseTag=state.environments.test.releaseTag
      const captureJobId=state.jobs.find(j=>j.action==='online-acquire' && j.releaseTag===releaseTag).id
      const payload={applicationId:'intruoyi',target:'test',releaseTag,captureJobId,
        backupKind:'FULL',requestId:crypto.randomUUID().replaceAll('-','')}
      if (id==='data-restore') {
        const preview=state.jobs.find(j=>j.action==='data-preview' && j.payload?.captureJobId===captureJobId)
        const confirmation=window.prompt('仅向 .59 新建空目录恢复三项数据，保留原环境。请输入 RESTORE '+preview.id)
        if (confirmation===null) return
        Object.assign(payload,{confirmation,previewJobId:preview.id,candidateId:preview.result.manifest.candidateId})
      }
      view.submitting=true
      view.error=view.message=''
      app.innerHTML=render(state,view)
      try {
        const job=await api('actions/'+id,payload)
        view.message='已提交 '+job.id
      } catch (error) {
        view.error=error.message+'。请核对任务编号，避免重复提交。请求编号 '+payload.requestId
      } finally {
        view.submitting=false
      }
      return refresh()
    }
    if (id==='online-review' && !event.target.disabled) {
      const releaseTag=state.environments.test.releaseTag
      const captureJobId=state.jobs.find(j=>j.action==='online-acquire' && j.releaseTag===releaseTag)?.id
      const requestId=crypto.randomUUID().replaceAll('-','')
      view.submitting=true
      view.error=view.message=''
      app.innerHTML=render(state,view)
      try {
        const job=await api('actions/online-review',{applicationId:'intruoyi',target:'test',
          releaseTag,backupKind:'FULL',captureJobId,requestId})
        view.message='已提交材料核对 '+job.id
      } catch (error) {
        view.error=error.message+'。请先核对任务记录。请求编号 '+requestId
      } finally {
        view.submitting=false
      }
      return refresh()
    }
    if (id === 'online-acquire' && !event.target.disabled) {
      const releaseTag = state.environments.test.releaseTag
      const preflightJobId = state.jobs.find(j=>j.action==='backup-preflight' && j.releaseTag===releaseTag)?.id
      const confirmation = window.prompt('采集 .58 数据库、缓存及全部附件到 .59，最多限写 29 秒，未封存，不能恢复。确认请输入 FULL '+releaseTag)
      if (confirmation === null) return
      view.submitting = true
      view.message = view.error = ''
      const requestId = crypto.randomUUID().replaceAll('-', '')
      app.innerHTML = render(state,view)
      try {
        if (!preflightJobId || confirmation!=='FULL '+releaseTag) throw Error('请核对版本及预检')
        const job = await api('actions/online-acquire',{target:'test',applicationId:'intruoyi',releaseTag,
          backupKind:'FULL',preflightJobId,requestId,confirmation})
        view.message='已提交全量采集任务 '+job.id
      } catch (error) {
        view.error=error.message+'。请核对原任务。请求编号 '+requestId
      } finally {
        view.submitting=false
      }
      return refresh()
    }
    if (id === 'archive-replica' && !event.target.disabled) {
      const releaseTag = state.environments.test.releaseTag
      const prior = state.jobs.find(j => j.action==='archive-replica' && j.releaseTag===releaseTag && j.canResumeArchive)
      const confirmation = window.prompt((prior ? '续传 '+prior.id+'。' : '')+'将归档版本复制到 .59 独立存储，法律保留继续生效，合规保留期至少 1 小时。确认请输入 ARCHIVE '+releaseTag)
      if (confirmation === null) return
      const requestId = crypto.randomUUID().replaceAll('-', '')
      view.submitting = true
      view.message = view.error = ''
      app.innerHTML = render(state,view)
      try {
        if (confirmation !== 'ARCHIVE '+releaseTag) throw Error('确认文字与当前版本不符')
        const job = await api('actions/archive-replica',{applicationId:'intruoyi',target:'test',
          releaseTag,confirmation,requestId,...(prior ? {originalJobId:prior.id} : {})})
        view.message = '已提交隔离归档副本任务 '+job.id
      } catch (error) {
        view.error = error.message+'。请核对原任务。请求编号 '+requestId
      } finally {
        view.submitting = false
      }
      return refresh()
    }
    if (id === 'backup-check' && !event.target.disabled) {
      const requestId = crypto.randomUUID().replaceAll('-', '')
      view.submitting = true
      view.message = view.error = ''
      app.innerHTML = render(state,view)
      try {
        const job = await api('actions/backup-preflight',{applicationId:'intruoyi',target:'test',
          releaseTag:state.environments.test.releaseTag,confirmation:'CHECK',requestId})
        view.message = '已提交只读预检 '+job.id
      } catch (error) {
        view.error = error.message+'。请核对预检记录。请求编号 '+requestId
      } finally {
        view.submitting = false
      }
      return refresh()
    }
    const hot=['online-prepare','online-new','online-switch','online-cancel'].includes(id)
    if ((!hot && !['start','publish','switch'].includes(id)) || event.target.disabled) return
    const tag = state.environments.test.releaseTag
    const pair = id==='publish' ? candidate(state) : id==='switch' ? state.livePair : null
    if (!hot && id!=='start' && !pair) return
    const next = hot ? (id==='online-new'?candidate(state).releaseTag:state.online.target) :
      pair && (tag===pair.releaseTag ? pair.previousTag : pair.releaseTag)
    const onlinePrompt=id==='online-switch'?'测试服全员从 '+tag+' 切换至 '+next+'，确认数据兼容，仅切程序，保留已写数据。':
      id==='online-cancel'?'释放未接管流量的备用实例，保持当前版本。':'预热并登录验证备用实例，不切换流量。'
    const confirmation = window.prompt(hot ? onlinePrompt+'确认请输入 TEST '+next : pair ?
      '测试服所有人将从 '+tag+' 切换至 '+next+'。切换期间暂停服务，保留业务数据。确认请输入 TEST '+next :
      '在测试服隔离网关演练 '+tag+'，确认请输入 TEST')
    if (confirmation === null) return
    const requestId = Array.from(crypto.getRandomValues(new Uint8Array(16)), v=>v.toString(16).padStart(2,'0')).join('')
    view.message = view.error = ''
    view.submitting = true
    app.innerHTML = render(state,view)
    try {
      if (hot && confirmation!=='TEST '+next) throw Error('确认文字与目标版本不符')
      const op = hot ? (id==='online-new'?'online-prepare':id==='online-switch' && state.online.publish?'publish-test':id) :
        id==='publish' ? 'publish-test' : id==='switch' ? 'blue-green-switch' : action
      const payload = hot ? {applicationId:'intruoyi',target:'test',online:true,sourceTag:tag,
        releaseTag:next,revision:state.online.revision,requestId,confirmation} :
        pair ? liveCommand(pair,tag,confirmation,requestId) : command(tag,confirmation,requestId)
      const job = await api('actions/'+op,payload)
      view.message = '已提交任务 '+job.id
    } catch (error) {
      view.error = error.message+'。请先核对任务记录。请求编号 '+requestId
    } finally {
      view.submitting = false
    }
    await refresh()
  })
  refresh()
  setInterval(() => {
    if (state?.jobs.some(j => j.status === 'running')) refresh()
  },2500)
}

if (typeof module === 'object' && module.exports) module.exports = {render,command,liveCommand}
else start()
