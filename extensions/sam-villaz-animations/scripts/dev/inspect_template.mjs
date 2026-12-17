// Dev/test helper: open one template with params at time t, print diagnostics JSON and optionally save a PNG.
// node scripts/dev/inspect_template.mjs <template.html> "<params>" <t> [out.png]
import { writeFileSync } from 'node:fs';
import path from 'node:path';
import { launchBrowser } from '../lib/browser.mjs';
import { applyMarca, loadMarca, openTemplate, resolveTemplate, W, H } from '../lib/common.mjs';

const [tpl, params = '', t = '1', out] = process.argv.slice(2);
const template = resolveTemplate(tpl, process.cwd());
const { marca, dir } = loadMarca(process.env.SV_MARCA || null, process.cwd());
const query = applyMarca(params, template, process.env.SV_MARCA ? marca : {}, dir, process.cwd());
const b = await launchBrowser();
try {
  const p = await b.newPage(W, H);
  const dur = await openTemplate(p, template, query);
  const info = await p.evaluate((tt) => {
    window.seek(tt);
    const q = new URLSearchParams(location.search);
    const fam = q.get('fuente');
    const el = document.querySelector('#g span, #tx, #nom, #ti, .l span, #n') || document.body;
    return {
      fuente: fam, fontLoaded: fam ? document.fonts.check(`40px "${fam}"`) : null,
      computedFont: getComputedStyle(el).fontFamily, text: document.body.innerText.slice(0, 300),
    };
  }, Number(t));
  if (out) writeFileSync(out, await p.screenshot());
  console.log(JSON.stringify({ status: 'ok', dur, query, engine: b.engine, errors: p.errors, ...info }));
} catch (e) {
  console.log(JSON.stringify({ status: 'error', error: e.message }));
  process.exitCode = 1;
} finally { await b.close(); }
