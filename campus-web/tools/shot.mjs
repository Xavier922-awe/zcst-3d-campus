import { chromium } from 'playwright-core';

const url = process.argv[2] || 'http://127.0.0.1:8123/index.html';
const out = process.argv[3] || 'shots/shot.png';
const waitMs = parseInt(process.argv[4] || '60000', 10);
const evalJs = process.argv[5] || '';

const browser = await chromium.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: [
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
    '--disable-gpu-sandbox',
    '--hide-scrollbars',
    '--force-device-scale-factor=1'
  ]
});
const page = await browser.newPage({ viewport: { width: 1440, height: 810 } });
page.setDefaultTimeout(120000);
const logs = [];
page.on('console', m => logs.push(`[${m.type()}] ${m.text()}`));
page.on('pageerror', e => logs.push(`[pageerror] ${e.message}\n${(e.stack || '').split('\n').slice(0, 4).join('\n')}`));

await page.goto(url, { waitUntil: 'domcontentloaded' });
let ready = false;
try {
  await page.waitForFunction(() => document.body.classList.contains('ready'), { timeout: waitMs });
  ready = true;
} catch (e) { logs.push('[timeout] body not ready'); }

const status = await page.evaluate(() => ({
  status: document.querySelector('#status')?.textContent,
  ready: document.body.classList.contains('ready')
}));
console.log('STATUS', JSON.stringify(status), 'ready=' + ready);
console.log(logs.slice(0, 30).join('\n'));

await page.waitForTimeout(3000);
if (evalJs) {
  try {
    const r = await page.evaluate(evalJs);
    console.log('[eval]', JSON.stringify(r));
  } catch (e) { console.log('[eval-error]', e.message); }
  await page.waitForTimeout(6000);
}

try {
  await page.screenshot({ path: out, timeout: 120000, animations: 'disabled' });
  console.log('SHOT', out);
} catch (e) {
  console.log('SHOT-FAIL', e.message);
}

try {
  const info = await page.evaluate(() => {
    const s = window.__scene;
    if (!s) return { noScene: true };
    return {
      calls: s.renderer.info.render.calls,
      tris: s.renderer.info.render.triangles,
      fps: document.querySelector('#fps')?.textContent
    };
  });
  console.log('INFO', JSON.stringify(info));
} catch (e) { console.log('INFO-FAIL', e.message); }

await browser.close();
