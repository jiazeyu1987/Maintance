import hashlib,json
from pathlib import Path
task=Path(__file__).resolve().parent;private=Path('C:/SpugHandoff/release/private/final-test-prod-20261208')
records=[]
for env,name in [('test','pages-test-recheck'),('prod','prod/pages-prod-baseline-recheck')]:
    path=private/name/'login-baseline.private.json';raw=path.read_bytes();data=json.loads(raw)
    assert data['checks']==[dict(name='real-login',status='PASS')] and not data.get('error')
    # Reviewed current evidence: exactly the request failure and matching console event.
    events=data['observations'];assert len(events)==2
    assert events[0]==dict(kind='requestfailed',path='https://hm.baidu.com/hm.js',error='net::ERR_CONNECTION_CLOSED')
    assert events[1]['kind']=='console' and events[1]['location']['url'].startswith('https://hm.baidu.com/hm.js?')
    records.append(dict(environment=env,status='PASS_WITH_OBSERVATIONS',checks=data['checks'],receiptSha256=hashlib.sha256(raw).hexdigest(),observations=[dict(index=i,kind=e['kind'],reason='Current request and console identify the analytics script connection closure. Authentication succeeded and the authenticated menu shell was visible in this same observation; this script is not a required login resource. No event was filtered.',owner='External analytics dependency',disposition='nonblocking') for i,e in enumerate(events)]))
(task/'login-baseline-review.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
with (task/'execution-log.md').open('a',encoding='utf-8') as f:f.write('''
REGRESSION: 合并目标35a83ceb -> 后端59类1177项、前端218项、965迁移历史检查全部PASS且无跳过；主线快进同提交，当前93项并发既有改动指纹未变化。
BLOCKER: JOB-10fcab93ee -> capture-saved-gxp-mode真实登录失败，尚无releaseTag、构建worktree或服务器写入。两服独立初次登录同样超时，保留失败原件。
GREEN: 登录恢复观察 -> 两服新浏览器真实登录通过；两条百度统计连接失败分别关联requestfailed/console，不影响本轮登录与菜单壳。发布器原有verify_login单独复验PASS，保存/运行GxP模式一致，无pending restart。未修改超时、凭据、网络策略或产品源码。初次加载原因未证实，不改写失败历史。
GREEN: experience-preflight -> PASS；原构建已终态且无tag/副作用，原登录门禁恢复后允许同提交独立重试；重试仍完整执行原登录与构建门禁。
''')
print(json.dumps(dict(status='PASS_WITH_OBSERVATIONS',targets=len(records))))
