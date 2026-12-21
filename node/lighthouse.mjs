// Run a single-page mobile Lighthouse performance audit and output trimmed JSON.
// Uses Playwright's Chromium binary to avoid depending on a system Chrome install.
// Usage: node lighthouse.mjs <url>
import { createRequire } from 'node:module';
import { chromium } from 'playwright';

const require = createRequire(import.meta.url);
const chromeLauncher = require('chrome-launcher');
const url = process.argv[2];
let chrome;

function pick(audits, id) {
  const audit = (audits && audits[id]) || {};
  return {
    score: audit.score ?? null,
    numericValue: audit.numericValue ?? null,
    displayValue: audit.displayValue ?? null,
  };
}

try {
  const lighthouseModule = await import('lighthouse');
  const lighthouse = lighthouseModule.default || lighthouseModule;
  const chromePath = process.env.CHROME_PATH || chromium.executablePath();
  chrome = await chromeLauncher.launch({
    chromePath,
    chromeFlags: ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage'],
    logLevel: 'error',
  });
  const result = await lighthouse(url, {
    port: chrome.port,
    output: 'json',
    logLevel: 'error',
    onlyCategories: ['performance'],
    formFactor: 'mobile',
    screenEmulation: {
      mobile: true,
      width: 412,
      height: 823,
      deviceScaleFactor: 1.75,
      disabled: false,
    },
  });
  const lhr = result.lhr;
  const category = (lhr.categories && lhr.categories.performance) || {};
  console.log(JSON.stringify({
    ok: true,
    finalUrl: lhr.finalDisplayedUrl || lhr.finalUrl || lhr.requestedUrl || url,
    performanceScore: typeof category.score === 'number' ? Math.round(category.score * 100) : null,
    audits: {
      lcp: pick(lhr.audits, 'largest-contentful-paint'),
      cls: pick(lhr.audits, 'cumulative-layout-shift'),
      tbt: pick(lhr.audits, 'total-blocking-time'),
      fcp: pick(lhr.audits, 'first-contentful-paint'),
      si: pick(lhr.audits, 'speed-index'),
      weight: pick(lhr.audits, 'total-byte-weight'),
    },
  }));
} catch (error) {
  console.log(JSON.stringify({ ok: false, error: String(error?.message || error).slice(0, 500) }));
} finally {
  if (chrome) {
    try {
      await chrome.kill();
    } catch {
      // Ignore shutdown errors.
    }
  }
}
