"""Test-only frontend drill. This module also runs inside the journalled SSH worker."""
import hashlib
import itertools
import json
import re
import shutil
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

from intruoyi_runtime import require, RuntimeBlocked

ACTION = 'blue-green-drill'
HOST = '172.30.30.58'
PORTS = {'blue': 18001, 'green': 18002}
LABEL = 'spug.bluegreen'
MIN_SAMPLES = 6


def check_target(profile):
    require(profile.get('environment') == 'test' and profile.get('host') == HOST
            and profile.get('url') == 'http://' + HOST + ':8081', '仅允许已登记的 .58 测试服')


def validate_request(payload):
    require(set(payload) == {'applicationId','target','confirmation','requestId','releaseTag'}
            and all(isinstance(v, str) for v in payload.values())
            and payload['applicationId'] == 'intruoyi' and payload['target'] == 'test'
            and payload['confirmation'] == 'TEST'
            and re.fullmatch('[a-f0-9]{32}', payload['requestId'])
            and re.fullmatch(r'\d{4}(-\d{2}){5}', payload['releaseTag']), '测试服演练参数或确认无效')


def baseline(state, tag):
    require(state.get('baselineStatus') == 'registered' and state.get('maintenance') is False
            and state.get('releaseTag') == tag and not any(state.get(k) for k in (
                'maintenanceUnknown','recoveryPending','runtimeOpeningPending','frontendPatchTag','backendPatchTag'))
            and all(state.get('readOnly', {}).get(k) is False for k in ('read_only','super_read_only')),
            '需要已开放、无补丁的测试服完整版本，请核对测试服登记')
    images = {role: state.get('images', {}).get(role) for role in ('frontend','backend')}
    require(all(re.fullmatch('sha256:[0-9a-f]{64}', v or '') for v in images.values()), '缺少登记镜像')
    return images


def check_route(samples):
    phases = [(key, len(list(group))) for key, group in itertools.groupby(samples)]
    require([key for key, count in phases] == ['blue','green','blue']
            and all(count >= MIN_SAMPLES for key, count in phases),
            '连续采样未按蓝、绿、蓝顺序通过')


def owned(info, cid, name, job):
    return (info['Id'] == cid and info['Name'] == '/' + name
            and (info['Config'].get('Labels') or {}).get(LABEL) == job)


def run_job(executor, job):
    check_target(executor.runtime.profile('test'))
    tag = job['releaseTag']
    images = baseline(executor.state['environments']['test'], tag)
    result = executor.runtime.call('test', ACTION, releaseTag=tag, images=images)
    require(result['releaseTag'] == tag and result['images'] == images and result['cleaned'] is True
            and result['liveUnchanged'] is True and result['backendHealth'] == 'UP'
            and result['frontendHttp'] == 200 and result['samples'] >= 3 * MIN_SAMPLES
            and result['route'] == ['blue','green','blue'], '演练结果不完整')
    job['result'] = result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeBlocked('测试服探测出现重定向')


def inspect_live(profile, payload, api):
    status = api['read_versions'](profile)
    version = status.get('version') or {}
    require(status['status'] == 'ok' and status['maintenance'] is False
            and version.get('releaseTag') == payload['releaseTag']
            and not version.get('frontendPatchTag') and not version.get('backendPatchTag')
            and all(status['components'][k]['imageId'] == payload['images'][k] for k in ('frontend','backend')),
            '测试服实际版本、运行状态或镜像与登记不符')
    http = build_opener(ProxyHandler({}), NoRedirect())
    with http.open('http://' + HOST + ':48081/actuator/health', timeout=5) as response:
        require(response.status == 200 and json.load(response).get('status') == 'UP', '后端健康检查失败')
    hashes = {}
    for path in ('/', '/release-info.json'):
        with http.open(profile['url'] + path, timeout=5) as response:
            body = response.read()
            require(response.status == 200 and body, '测试服前端不可用')
            if path != '/':
                require(json.loads(body)['releaseTag'] == payload['releaseTag'], '前端版本不符')
            hashes[path] = hashlib.sha256(body).hexdigest()
    return status['components'], hashes


def nginx(role):
    if role == 'gateway':
        port, body = 18000, 'include /tmp/upstream.conf;'
    else:
        port = PORTS[role]
        body = 'root /usr/share/nginx/html; add_header X-Drill-Slot ' + role + ' always;'
    return ('worker_processes 1; pid /tmp/nginx.pid; error_log stderr; events {} '
            'http { access_log off; client_body_temp_path /tmp/client; proxy_temp_path /tmp/proxy; '
            'fastcgi_temp_path /tmp/fastcgi; uwsgi_temp_path /tmp/uwsgi; scgi_temp_path /tmp/scgi; '
            'server { listen 127.0.0.1:%d; location / { %s } } }' % (port, body))


def upstream(slot):
    return 'proxy_pass http://127.0.0.1:%d;' % PORTS[slot]


class Drill:
    def __init__(self, remote, job, image, hashes):
        self.remote, self.job, self.image, self.hashes = remote, job, image, hashes
        self.resources = []
        self.samples = []

    def docker(self, *args, **kwargs):
        return self.remote.run(['docker', *args], timeout=20, **kwargs)

    def create(self, role):
        name = 'spug-bg-' + self.job.lower() + '-' + role
        network = 'none' if role == 'gateway' else 'container:' + self.gateway
        script = ('set -eu; printf "%s" "$1" >/tmp/nginx.conf; printf "%s" "$2" >/tmp/upstream.conf; '
                  'exec nginx -c /tmp/nginx.conf -g "daemon off;"')
        cid = self.docker('create', '--pull=never', '--name', name, '--network', network,
                          '--label', LABEL + '=' + self.job, '--read-only', '--tmpfs', '/tmp:size=16m',
                          '--memory', '96m', '--cpus', '0.5', '--pids-limit', '32', '--user', '101:101',
                          '--cap-drop=ALL', '--security-opt=no-new-privileges', '--no-healthcheck',
                          '--entrypoint', '/bin/sh', self.image, '-c', script, 'nginx', nginx(role),
                          upstream('blue')).decode().strip()
        require(re.fullmatch('[0-9a-f]{64}', cid), '演练容器编号无效')
        self.resources.append((cid, name))
        info = self.remote.inspect(cid)
        host = info['HostConfig']
        require(owned(info, cid, name, self.job) and info['Image'] == self.image
                and host['NetworkMode'] == network and not host.get('PortBindings')
                and not host['PublishAllPorts'] and not host.get('Binds') and not info['Mounts'],
                '演练容器身份、挂载或网络隔离不符')
        self.docker('start', cid)
        require(self.remote.inspect(cid)['State']['Running'], '演练容器启动失败 · ' + role)
        return cid

    def probe(self, port, path='/'):
        raw = self.docker('exec', self.gateway, 'curl', '--noproxy', '*', '-siS', '--max-time', '3',
                          'http://127.0.0.1:%d%s' % (port, path))
        headers, _, body = raw.partition(b'\r\n\r\n')
        marker = re.search(rb'(?im)^x-drill-slot: (blue|green)\r?$', headers)
        require(headers.startswith(b'HTTP/1.1 200 ') and marker
                and hashlib.sha256(body).hexdigest() == self.hashes[path], 'HTTP 状态、来源或内容摘要不符')
        return marker[1].decode()

    def switch(self, slot):
        start = time.monotonic()
        self.docker('exec', '-i', self.gateway, 'sh', '-ec',
                    'cat >/tmp/upstream.conf; nginx -t -c /tmp/nginx.conf; nginx -s reload -c /tmp/nginx.conf',
                    data=upstream(slot).encode())
        while time.monotonic() - start < 8:
            if self.probe(18000) == slot:
                elapsed = round((time.monotonic() - start) * 1000)
                require(self.probe(18000, '/release-info.json') == slot, '切换版本验证失败')
                return elapsed
        raise RuntimeBlocked('网关切换超时 · ' + slot)

    def exercise(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        self.gateway = self.create('gateway')
        for slot, port in PORTS.items():
            self.create(slot)
            for path in self.hashes:
                require(self.probe(port, path) == slot, '候选站点验证失败 · ' + slot)
        done = Event()

        def sample():
            while not done.is_set():
                self.samples.append(self.probe(18000))
                done.wait(0.08)

        def wait_slot(slot):
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                if worker.done():
                    worker.result()
                if self.samples[-MIN_SAMPLES:] == [slot] * MIN_SAMPLES:
                    return
                time.sleep(0.05)
            raise RuntimeBlocked('连续探测未确认 ' + slot)

        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(sample)
            try:
                wait_slot('blue')
                forward = self.switch('green')
                wait_slot('green')
                back = self.switch('blue')
                wait_slot('blue')
            finally:
                done.set()
                worker.result()
        check_route(self.samples)
        return dict(samples=len(self.samples), route=[k for k,_ in itertools.groupby(self.samples)],
                    phaseSamples=[len(list(group)) for _,group in itertools.groupby(self.samples)],
                    forwardMs=forward, backMs=back, indexSha256=self.hashes['/'])

    def cleanup(self):
        failures = []
        for cid, name in reversed(self.resources):
            try:
                require(owned(self.remote.inspect(cid), cid, name, self.job), '容器归属不符')
                self.docker('rm', '-f', cid)
            except Exception as error:
                failures.append(name + ':' + type(error).__name__)
        require(not failures, '请核对未清理的演练容器 ' + ', '.join(failures))
        require(not self.docker('ps', '-aq', '--filter', 'label=' + LABEL + '=' + self.job).strip(),
                '演练资源仍存在，请核查原任务')


def execute(profile, payload, api):
    check_target(profile)
    job = payload.get('workflowJobId', '')
    require(payload['action'] == ACTION and re.fullmatch('JOB-[0-9a-f]{10}', job)
            and payload.get('operationId'), '缺少演练任务锁绑定')
    remote = api['remote']
    require(not remote.run(['docker','ps','-aq','--filter','label='+LABEL]).strip(),
            '仍有旧演练容器，请核对原任务')
    memory = re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text())
    require(memory and int(memory[1]) >= 1024**2 and shutil.disk_usage('/var/lib/docker').free >= 2**30,
            '演练可用内存或磁盘不足 1 GiB')
    before, hashes = inspect_live(profile, payload, api)
    drill = Drill(remote, job, payload['images']['frontend'], hashes)
    try:
        result = drill.exercise()
    finally:
        drill.cleanup()
    require(inspect_live(profile, payload, api) == (before, hashes), '原服务容器、启动时间或页面发生变化')
    return dict(result, releaseTag=payload['releaseTag'], images=payload['images'], cleaned=True,
                liveUnchanged=True, frontendHttp=200, backendHealth='UP')
