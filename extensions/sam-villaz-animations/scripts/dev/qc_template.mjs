// Quality Control verifier for EditBro animation templates.
// Checks: interface (LETRA, READY, DUR, seek), zero JS errors, deterministic seek(t),
// custom parameters, element clipping, and transparency (for overlay templates).
// Usage: node scripts/dev/qc_template.mjs <template.html> [--test-params "..."] [--expect-alpha]
import crypto from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launchBrowser } from '../lib/browser.mjs';
import { parseFlags, W, H } from '../lib/common.mjs';

const { pos, flags } = parseFlags(process.argv.slice(2), ['test-params']);
const [tpl] = pos;
if (!tpl) { console.error('Usage: node qc_template.mjs <template.html> [--test-params "..."] [--expect-alpha]'); process.exit(1); }

const sha = buf => crypto.createHash('sha256').update(buf).digest('hex');
const templatePath = path.resolve(tpl);
const issues = [];
const checks = {};

const browser = await launchBrowser();
try {
  const page = await browser.newPage(W, H);
  await page.goto(pathToFileURL(templatePath).href);
  const iface = await page.evaluate(async () => {
    const hasLetra = window.LETRA !== undefined;
    const hasReady = window.READY !== undefined;
    const hasSeek = typeof window.seek === 'function';
    await window.LETRA;
    await window.READY;
    await document.fonts.ready;
    return { hasLetra, hasReady, hasSeek, dur: window.DUR };
  });
  checks.interface = iface;
  if (!iface.hasLetra) issues.push('Missing window.LETRA');
  if (!iface.hasReady) issues.push('Missing window.READY');
  if (!iface.hasSeek) issues.push('Missing window.seek(t) function');
  if (!(iface.dur > 0 && Number.isFinite(iface.dur))) issues.push(`Invalid window.DUR (${iface.dur})`);

  if (iface.hasSeek && iface.dur > 0) {
    const tMid = +(iface.dur * 0.5).toFixed(3);
    const tEnd = +Math.max(0, iface.dur - 0.1).toFixed(3);
    const stateSnap = () => page.evaluate(() => {
      const nodes = [...document.querySelectorAll('body *')].filter(e => e.tagName !== 'SCRIPT' && e.tagName !== 'STYLE');
      return nodes.map(e => {
        const cs = getComputedStyle(e);
        return `${e.tagName}#${e.id}|${e.textContent.slice(0, 40)}|${cs.opacity}|${cs.transform}|${cs.filter}|${cs.color}|${cs.backgroundColor}|${cs.left}|${cs.top}`;
      }).join('\n');
    });
    await page.evaluate(t => window.seek(t), 0);
    const png0 = await page.screenshot();
    await page.evaluate(t => window.seek(t), tMid);
    const snapMid1 = await stateSnap();
    const pngMid1 = await page.screenshot();
    const clipInfo = await page.evaluate(() => {
      const clipped = [];
      for (const el of document.querySelectorAll('*')) {
        const cs = getComputedStyle(el);
        if (cs.opacity === '0' || cs.visibility === 'hidden' || cs.display === 'none') continue;
        if (el.children.length > 0 && !el.textContent?.trim()) continue;
        if (el.tagName === 'HTML' || el.tagName === 'BODY' || el.id === 'm' || el.id === 'fl') continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) continue;
        // Flag significant text/element overflow past the 1080px horizontal frame
        if (el.textContent?.trim() && el.children.length === 0 && (r.left < -30 || r.right > 1110)) {
          clipped.push({ tag: el.tagName, id: el.id, text: el.textContent.trim().slice(0, 30), left: Math.round(r.left), right: Math.round(r.right) });
        }
      }
      return clipped.slice(0, 5);
    });
    checks.clipped_elements = clipInfo;
    if (clipInfo.length) issues.push(`Text elements clipped horizontally: ${JSON.stringify(clipInfo)}`);

    await page.evaluate(t => window.seek(t), tEnd);
    const pngEnd = await page.screenshot();
    // Determinism: jump back to tMid and verify identical DOM + computed style state
    await page.evaluate(t => window.seek(t), tMid);
    const snapMid2 = await stateSnap();
    const detOk = snapMid1 === snapMid2;
    checks.deterministic_seek = detOk;
    if (!detOk) issues.push(`Non-deterministic window.seek(${tMid}): seeking backward produced different DOM/style state`);

    const motionDetected = sha(png0) !== sha(pngMid1) || sha(pngMid1) !== sha(pngEnd);
    checks.motion_detected = motionDetected;
    if (!motionDetected) issues.push('No visual change detected across t=0, mid, and end frames');

    if (flags['expect-alpha']) {
      // Check background style is transparent
      const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      checks.body_background = bg;
      if (bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') {
        issues.push(`Expected transparent background for overlay, got '${bg}'`);
      }
    }
  }

  if (page.errors.length) {
    checks.page_errors = page.errors;
    issues.push(`Runtime JS errors: ${page.errors.join(' | ')}`);
  }

  // Test custom parameters if provided
  if (flags['test-params']) {
    const p2 = await browser.newPage(W, H);
    await p2.goto(pathToFileURL(templatePath).href + '?' + flags['test-params']);
    await p2.evaluate(async () => { await window.LETRA; await window.READY; await document.fonts.ready; window.seek(window.DUR * 0.5); });
    const txt = await p2.evaluate(() => document.body.innerText.trim());
    checks.custom_params_text = txt.slice(0, 120);
    if (p2.errors.length) issues.push(`Custom params JS errors: ${p2.errors.join(' | ')}`);
  }

  const passed = issues.length === 0;
  console.log(JSON.stringify({ status: passed ? 'ok' : 'failed', passed, template: templatePath, checks, issues }, null, 2));
  process.exitCode = passed ? 0 : 1;
} catch (e) {
  console.log(JSON.stringify({ status: 'error', passed: false, issues: [e.message] }));
  process.exitCode = 1;
} finally {
  await browser.close();
}
