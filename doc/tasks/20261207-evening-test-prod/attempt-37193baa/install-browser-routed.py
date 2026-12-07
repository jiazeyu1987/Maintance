"""Install the exact Playwright browser through its bundled official installer."""
import json
import os
from pathlib import Path
import subprocess
import time

task = Path(__file__).resolve().parent
private = Path('C:/SpugHandoff/release/private/repaired-test-prod-20261207')
node = 'C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
frontend = Path('C:/SpugHandoff/release/app-evening-1207/IntRuoyiFronted')
cmd = [node, str(frontend / 'node_modules/playwright/cli.js'), 'install', 'chromium', '--only-shell']
env = os.environ.copy()
for key in list(env):
    if key.upper() in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'PLAYWRIGHT_DOWNLOAD_HOST', 'PLAYWRIGHT_CHROMIUM_DOWNLOAD_HOST'):
        del env[key]
env['PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT'] = '120000'
env["HTTPS_PROXY"] = "http://127.0.0.1:7890"
env["HTTP_PROXY"] = "http://127.0.0.1:7890"
env["NO_PROXY"] = "cdn.playwright.dev,localhost,127.0.0.1"
env["no_proxy"] = env["NO_PROXY"]
log = private / 'browser-install-routed.log'
started = time.time()
with log.open('xb') as output:
    process = subprocess.Popen(cmd, cwd=frontend, env=env, stdout=output, stderr=subprocess.STDOUT)
    receipt = {'command': cmd, 'cwd': str(frontend), 'pid': process.pid, 'startedAtEpoch': started, 'log': str(log), 'transport': 'official installer: CDN direct, official redirect target through local proxy'}
    (task / 'browser-install-routed-process.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(receipt), flush=True)
    receipt['exitCode'] = process.wait()
receipt['elapsedSeconds'] = round(time.time() - started, 2)
receipt['executableExists'] = Path('C:/Users/D01021/AppData/Local/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-win64/chrome-headless-shell.exe').is_file()
(task / 'browser-install-routed-result.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(receipt), flush=True)
raise SystemExit(receipt['exitCode'])
