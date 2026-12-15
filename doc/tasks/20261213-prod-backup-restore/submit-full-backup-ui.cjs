const fs = require('node:fs');
const { chromium } = require('C:/Users/D01021/Documents/ChatGPT/IntRuoyiE2E/node_modules/playwright');
const login = JSON.parse(fs.readFileSync('C:/SpugHandoff/release/private/spug-login.private.json', 'utf8').replace(/^\uFEFF/, ''));
let stage = 'browser-start';
(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(90000);
    const network = [];
    page.on('request', request => {
      if (request.method() === 'POST') {
        let body = null;
        try { const value = request.postDataJSON(); body = { operationId: value?.operationId || null, action: value?.action || null, applicationId: value?.applicationId || null, sourceConfigRef: value?.sourceConfigRef || null }; } catch {}
        network.push({ kind: 'request', path: new URL(request.url()).pathname, body });
      }
    });
    page.on('response', async response => {
      if (response.request().method() !== 'POST') return;
      const item = { kind: 'response', path: new URL(response.url()).pathname, status: response.status() };
      if (item.path === '/backup-entry-api/operations') { try { const body = await response.json(); item.errorCode = body.errorCode || null; item.operationState = body.result?.state || body.state || null; } catch {} }
      network.push(item);
    });
    page.on('requestfailed', request => { if (request.method() === 'POST') network.push({ kind: 'failed', path: new URL(request.url()).pathname, error: request.failure()?.errorText || null }); });
    await page.goto('http://127.0.0.1:18080/', { waitUntil: 'domcontentloaded' });
    stage = 'login-form';
    await page.locator('#username').fill(login.username);
    await page.locator('#password').fill(login.password);
    const authWait = page.waitForResponse(r => r.request().method() === 'POST' && r.url().includes('/account/login/'));
    await page.getByRole('button', { name: /^登\s*录$/ }).click();
    const auth = await authWait;
    if (auth.status() !== 200 || (await auth.json()).error) throw new Error('SPUG_LOGIN_FAILED');
    const warning = page.getByRole('button', { name: '知道了', exact: true });
    if (await warning.isVisible()) await warning.click();
    await page.waitForFunction(() => !!localStorage.getItem('token'));
    stage = 'open-backup-page';
    await page.goto('http://127.0.0.1:18080/backup-restore/', { waitUntil: 'domcontentloaded' });
    stage = 'wait-form-initialized';
    await page.waitForFunction(() => !!document.querySelector('#simple-refresh') && !document.querySelector('#simple-refresh').disabled, null, { timeout: 120000 });
    await page.waitForTimeout(1000);
    stage = 'select-prod-source';
    await page.locator('#simple-server').selectOption('172.30.30.57');
    await page.locator('#simple-mode').selectOption('safe');
    await page.locator('#simple-type').selectOption('FULL');
    stage = 'wait-prod-source-ready';
    await page.waitForFunction(() => document.querySelector('#simple-status').textContent === '已连接 Spug 执行器。', null, { timeout: 90000 });
    const before = await page.evaluate(() => ({
      product: document.querySelector('#simple-product').value,
      server: document.querySelector('#simple-server').value,
      mode: document.querySelector('#simple-mode').value,
      type: document.querySelector('#simple-type').value,
      applicationId: document.querySelector('#application').value,
      sourceConfigRef: document.querySelector('#source').value,
      submitDisabled: document.querySelector('#simple-submit').disabled,
      status: document.querySelector('#simple-status').textContent,
    }));
    if (before.product !== 'intruoyi' || before.server !== '172.30.30.57' || before.mode !== 'safe' || before.type !== 'FULL' || before.applicationId !== 'intruoyi-57-safe-20261024-v1' || before.sourceConfigRef !== before.applicationId || before.submitDisabled) throw new Error('FULL_BACKUP_UI_PREFLIGHT_FAILED');
    await page.locator('#simple-submit').click();
    stage = 'verify-confirmation';
    const confirmation = (await page.locator('#confirm-summary').textContent()).trim();
    if (!confirmation.includes('全量备份') || !confirmation.includes('172.30.30.57') || !confirmation.includes('intruoyi-57-safe-20261024-v1')) throw new Error('FULL_BACKUP_CONFIRMATION_MISMATCH');
    const clickStartedAt = new Date().toISOString();
    stage = 'confirm-full-backup';
    if (await page.locator('#simple-confirm-submit').isDisabled()) throw new Error('FULL_BACKUP_CONFIRMATION_DISABLED');
    await page.locator('#simple-confirm-submit').click();
    await page.waitForTimeout(20000);
    const result = await page.evaluate(() => ({
      problem: document.querySelector('#problem').textContent,
      resultState: document.querySelector('#result-state').textContent,
      operationReference: document.querySelector('#operation-reference').textContent,
      simpleStatus: document.querySelector('#simple-status').textContent,
      progressText: document.querySelector('#simple-progress-panel').innerText.slice(0, 500),
    }));
    const operationId = network.find(item => item.kind === 'request' && item.path === '/backup-entry-api/operations')?.body?.operationId || result.operationReference || null;
    console.log(JSON.stringify({ clickStartedAt, operationId, network, confirmation: 'verified', preflight: before, ui: result }));
  } finally { await browser.close(); }
})().catch(error => { console.error(JSON.stringify({ stage, errorName: error.name, code: /^[A-Z0-9_]+$/.test(error.message) ? error.message : 'UI_SUBMISSION_FAILED' })); process.exitCode = 1; });
