import { launchBrowser } from '../lib/browser.mjs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { ANIM_DIR } from '../lib/common.mjs';

const b = await launchBrowser();
const p = await b.newPage(1080, 1920);
await p.goto(pathToFileURL(path.join(ANIM_DIR, 'numero.html')).href);
await p.evaluate(async () => { await window.READY; await document.fonts.ready; });
const res = await p.evaluate(() => {
  const chars = '0123456789%X x+-.,$€₹KkMmLlBbCr~/:'.split('');
  const c = document.createElement('canvas').getContext('2d');
  const cov = {};
  for (const ch of chars) {
    c.font = '381px BancoCifras, monospace'; const a = c.measureText(ch).width;
    c.font = '381px monospace'; const m = c.measureText(ch).width;
    c.font = '381px BancoCifras, serif'; const s = c.measureText(ch).width;
    cov[ch] = Math.abs(a - s) < 0.01 && Math.abs(a - m) > 0.01 ? 'font' : (Math.abs(a - m) < 0.01 ? 'FALLBACK' : 'font?');
  }
  const widths = {};
  for (const t of ['10%', '45%', '100%', '3X', '10X', '100K', '₹5L', '$10K', '2.5X', '99.9%', '1M', '50K+', '₹2Cr', '1000']) {
    n.textContent = t; widths[t] = Math.round(n.scrollWidth) + '/' + Math.round(n.getBoundingClientRect().width) + ' text:' + Math.round((() => { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect().width; })());
  }
  return { cov, widths };
});
console.log(JSON.stringify(res, null, 1));
await b.close();
