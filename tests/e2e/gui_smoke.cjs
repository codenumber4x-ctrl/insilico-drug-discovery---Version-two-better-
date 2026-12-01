const { chromium } = require('playwright');
const { mkdirSync } = require('fs');
const OUT = process.env.SHOTS_DIR || '/tmp/openforge-shots';
const BASE = process.env.BASE_URL || 'http://127.0.0.1:5173';
(async () => {
  mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text().slice(0,200)); });
  page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message.slice(0,200)));
  async function go(path, name, waitMs = 2500) {
    await page.goto(BASE + path, { waitUntil: 'networkidle' }).catch(()=>{});
    await page.waitForTimeout(waitMs);
    await page.screenshot({ path: `${OUT}/${name}.png` });
  }
  await go('/', 'target-studio', 3500);
  const online = await page.locator('text=online').count();
  const tabs = await page.locator('nav a').count();
  const searchBox = await page.locator('input[placeholder*="Gene"]').count();
  const exampleChips = await page.locator('button:has-text("ABL1")').count();
  await go('/triage', 'hit-triage', 3500);
  const tableRows = await page.locator('table tbody tr').count();
  const firstName = await page.locator('table tbody tr td').nth(1).textContent().catch(()=>null);
  await go('/design', 'design', 2500);
  const evalBtn = await page.locator('button:has-text("Evaluate Analog")').count();
  await go('/pipelines', 'pipelines', 2500);
  const presetBtn = await page.locator('button:has-text("Run")').count();
  await page.goto(BASE + '/', { waitUntil: 'networkidle' }).catch(()=>{});
  await page.waitForTimeout(1500);
  await page.locator('button[title="Help"]').click().catch(()=>{});
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/help.png` });
  const helpText = await page.locator('text=four tabs').count();
  console.log(JSON.stringify({
    online_badge: online, tabs, searchBox, exampleChips,
    triage_rows: tableRows, first_mol: firstName && firstName.trim(),
    eval_btn: evalBtn, preset_run_btns: presetBtn, help_opened: helpText,
    console_errors: errors.slice(0, 12),
  }, null, 2));
  const ok = online === 1 && tabs === 4 && tableRows >= 1 && helpText === 1;
  await browser.close();
  if (!ok) { console.error('GUI smoke FAILED'); process.exit(1); }
  console.log('GUI smoke PASSED');
})();
