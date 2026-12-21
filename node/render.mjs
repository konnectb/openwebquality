// Render a page with Playwright and return final URL, visible text and HTML size.
// Usage: node render.mjs <url> <allowPrivate:0|1> <timeoutMs>
import { chromium } from 'playwright';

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
    userAgent: 'Mozilla/5.0 (compatible; OpenWebQuality/0.1.0; render check)',
    viewport: { width: 1366, height: 900 },
  });
  const page = await context.newPage();
  await page.route('**/*', (route) => {
    if (blocked(route.request().url())) return route.abort();
    return route.continue();
  });
  let navError = null;
  try {
    await page.goto(url, { waitUntil: 'load', timeout });
    await page.waitForTimeout(750);
  } catch (error) {
    navError = String(error?.message || error).split('\n')[0].slice(0, 300);
  }
  const finalUrl = page.url();
  if (blocked(finalUrl)) throw new Error('Final URL blocked by the browser security guard.');
  const title = await page.title().catch(() => '');
  const text = await page.evaluate(() => (document.body ? document.body.innerText : '')).catch(() => '');
  const html = await page.content().catch(() => '');
  console.log(JSON.stringify({
    ok: Boolean(html),
    finalUrl,
    title,
    text: String(text).slice(0, 400000),
    htmlLength: html.length,
    navError,
  }));
} catch (error) {
  console.log(JSON.stringify({ ok: false, error: String(error?.message || error).slice(0, 500) }));
} finally {
  if (browser) await browser.close().catch(() => {});
}
