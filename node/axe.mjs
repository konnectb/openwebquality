// Run axe-core accessibility checks in Chromium via Playwright.
// Usage: node axe.mjs <url> <allowPrivate:0|1> <timeoutMs>
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';

const require = createRequire(import.meta.url);
const axePath = require.resolve('axe-core/axe.min.js');
const axeSource = readFileSync(axePath, 'utf8');
const [url, allowFlag, timeoutArg] = process.argv.slice(2);
const allowPrivate = allowFlag === '1';
const timeout = Number(timeoutArg) || 30000;

function blocked(raw) {
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return true;
    if (allowPrivate) return false;
    const host = parsed.hostname.toLowerCase();
    if (host === 'localhost' || host === '::1' || host === '[::1]' || host.endsWith('.local')) return true;
    if (/^127\./.test(host) || /^10\./.test(host) || /^192\.168\./.test(host) || /^169\.254\./.test(host)) return true;
    if (/^172\.(1[6-9]|2\d|3[01])\./.test(host)) return true;
    if (host.startsWith('[') || /^0\./.test(host)) return true;
    return false;
  } catch {
    return true;
  }
}

let browser;
try {
  browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--disable-gpu'] });
  const context = await browser.newContext({
    userAgent: 'Mozilla/5.0 (compatible; OpenWebQuality/0.1.0; accessibility check)',
    viewport: { width: 1366, height: 900 },
  });
  const page = await context.newPage();
  await page.route('**/*', (route) => {
    if (blocked(route.request().url())) return route.abort();
    return route.continue();
  });
  await page.goto(url, { waitUntil: 'load', timeout });
  await page.waitForTimeout(500);
  const finalUrl = page.url();
  if (blocked(finalUrl)) throw new Error('Final URL blocked by the browser security guard.');
  await page.addScriptTag({ content: axeSource });
  const results = await page.evaluate(async () => {
    // eslint-disable-next-line no-undef
    return await axe.run(document, {
      runOnly: {
        type: 'tag',
        values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'],
      },
    });
  });
  const violations = (results.violations || []).map((item) => ({
    id: item.id,
    impact: item.impact,
    help: item.help,
    description: item.description,
    helpUrl: item.helpUrl,
    nodeCount: item.nodes ? item.nodes.length : 0,
    nodes: (item.nodes || []).slice(0, 5).map((node) => ({
      target: node.target,
      html: String(node.html || '').slice(0, 240),
      failureSummary: String(node.failureSummary || '').slice(0, 400),
    })),
  }));
  console.log(JSON.stringify({ ok: true, finalUrl, violations }));
} catch (error) {
  console.log(JSON.stringify({ ok: false, error: String(error?.message || error).slice(0, 500) }));
} finally {
  if (browser) await browser.close().catch(() => {});
}
