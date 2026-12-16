// sam-villaz-animations · headless browser adapter.
// The original Banco Sam Villaz kit uses Puppeteer. EditBro already ships playwright-core
// (~/.editbro/motion-runtime) + system Chrome/Edge, so we reuse that when Puppeteer is absent.
// Both expose the same tiny surface used by render.mjs / componer.mjs:
//   const b = await launchBrowser(); const p = await b.newPage(1080, 1920);
//   await p.goto(url); await p.evaluate(fn, arg); const png = await p.screenshot(); await b.close();
import { existsSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
export const SKILL_ROOT = path.resolve(__dirname, '..', '..');

// Same flags as the original render.mjs / componer.mjs
export const CHROME_ARGS = ['--force-color-profile=srgb', '--font-render-hinting=none', '--allow-file-access-from-files'];

function browserCandidates() {
  const env = [process.env.SAM_VILLAZ_CHROME, process.env.EDITBRO_CHROME].filter(Boolean);
  const plat = os.platform();
  const pf = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean);
  const list = plat === 'win32'
    ? pf.flatMap(b => [path.join(b, 'Google', 'Chrome', 'Application', 'chrome.exe'), path.join(b, 'Microsoft', 'Edge', 'Application', 'msedge.exe'), path.join(b, 'Chromium', 'Application', 'chrome.exe')])
    : plat === 'darwin'
      ? ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', '/Applications/Chromium.app/Contents/MacOS/Chromium']
      : ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium', '/usr/bin/microsoft-edge'];
  return [...env, ...list];
}

export function findBrowserExecutable() {
  return browserCandidates().find(p => p && existsSync(p));
}

async function tryImport(spec) {
  try { return await import(spec); } catch { return null; }
}

async function loadPuppeteer() {
  if (process.env.SAM_VILLAZ_ENGINE === 'playwright') return null;
  // 1) skill-local node_modules (npm i puppeteer inside the skill), 2) normal resolution
  const req = createRequire(path.join(SKILL_ROOT, 'package.json'));
  try { const p = req.resolve('puppeteer'); const m = await import(pathToFileURL(p).href); return m.default || m; } catch { /* not installed */ }
  const m = await tryImport('puppeteer');
  return m ? (m.default || m) : null;
}

async function loadPlaywright() {
  const home = os.homedir();
  const cands = [
    process.env.EDITBRO_PW_PATH,
    path.join(home, '.editbro', 'motion-runtime', 'node_modules', 'playwright-core', 'index.mjs'),
    path.join(SKILL_ROOT, 'node_modules', 'playwright-core', 'index.mjs'),
    path.join(SKILL_ROOT, '..', '..', 'node_modules', 'playwright-core', 'index.mjs'),
  ].filter(Boolean);
  for (const c of cands) if (existsSync(c)) { const m = await tryImport(pathToFileURL(c).href); if (m?.chromium) return m; }
  const m = await tryImport('playwright-core');
  return m?.chromium ? m : null;
}

export async function detectEngine() {
  const pup = await loadPuppeteer();
  if (pup) return { name: 'puppeteer', mod: pup };
  const pw = await loadPlaywright();
  if (pw) return { name: 'playwright-core', mod: pw, executable: findBrowserExecutable() };
  return null;
}

export async function launchBrowser() {
  const eng = await detectEngine();
  if (!eng) {
    throw new Error('No headless browser engine found. Run: python scripts/setup.py  (needs Puppeteer, or EditBro motion-runtime playwright-core + Chrome/Edge).');
  }
  if (eng.name === 'puppeteer') {
    const exe = process.env.SAM_VILLAZ_CHROME;
    const browser = await eng.mod.launch({ headless: true, args: CHROME_ARGS, ...(exe ? { executablePath: exe } : {}) });
    return {
      engine: 'puppeteer',
      async newPage(w, h) {
        const page = await browser.newPage();
        await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
        return wrapPage(page);
      },
      close: () => browser.close(),
    };
  }
  if (!eng.executable) throw new Error('playwright-core found but no Chrome/Edge/Chromium executable. Install Chrome or set SAM_VILLAZ_CHROME.');
  const browser = await eng.mod.chromium.launch({ headless: true, executablePath: eng.executable, args: CHROME_ARGS });
  return {
    engine: `playwright-core (${path.basename(eng.executable)})`,
    async newPage(w, h) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
      return wrapPage(await ctx.newPage());
    },
    close: () => browser.close(),
  };
}

function wrapPage(page) {
  const errors = [];
  page.on('pageerror', e => errors.push(String(e?.message || e)));
  return {
    errors,
    goto: (url) => page.goto(url, { waitUntil: 'load', timeout: 60000 }),
    evaluate: (fn, arg) => page.evaluate(fn, arg),
    screenshot: async () => Buffer.from(await page.screenshot({ type: 'png', omitBackground: true })),
  };
}
