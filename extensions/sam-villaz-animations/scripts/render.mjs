// Banco Sam Villaz · render.mjs (EditBro adaptation) — turns one animation (.html) into a transparent video.
// Original usage still works:   node render.mjs animaciones/<nombre>.html "texto=Mi método&color=#3B82F6"
// Extra (optional) flags:        --out-dir <dir>  --marca <marca.json>  --fps 30  --no-preview  --json
// Behaviour kept from the original kit:
//   · marca.json (colour + font) is applied automatically; subtitles stay white; paleta= keeps exact colours.
//   · macOS → .mov HEVC with alpha (VideoToolbox) · Windows/Linux → .mov ProRes 4444 with alpha (premultiplied alpha).
//   · a .mp4 preview over black is written to <out>/vista previa (the alpha .mov shows white in chat apps).
// Paths are resolved dynamically: templates fall back to this skill's assets/animations/ folder.
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { launchBrowser } from './lib/browser.mjs';
import { parseFlags, loadMarca, resolveTemplate, applyMarca, alphaMovArgs, spawnFfmpeg, openTemplate, captureFrames, TAG709, W, H } from './lib/common.mjs';

const { pos, flags } = parseFlags(process.argv.slice(2), ['out-dir', 'marca', 'fps', 'name']);
const [archivo, params = ''] = pos;
if (!archivo) { console.log('Uso: node render.mjs animaciones/<nombre>.html "texto=...&color=#..." [--out-dir DIR] [--marca marca.json]'); process.exit(1); }

const baseDir = process.cwd();
const template = resolveTemplate(archivo, baseDir);
const nombre = path.basename(template, '.html');
const { marca, dir: marcaDir } = loadMarca(flags.marca, baseDir);
const query = applyMarca(params, template, marca, marcaDir, baseDir);
const datos = Object.fromEntries(new URLSearchParams(params));
const FPS = Number(flags.fps || 30);

const outDir = path.resolve(flags['out-dir'] || path.join(baseDir, 'MIS ANIMACIONES'));
const VISTA = path.join(outDir, 'vista previa');
mkdirSync(VISTA, { recursive: true });
const sufijo = (datos.texto || datos.palabra || datos.numero || datos.titulo || '').replace(/[^\p{L}\p{N}]+/gu, '_').slice(0, 30);
const base = flags.name || `${nombre}${sufijo ? '_' + sufijo : ''}`;
const salida = path.join(outDir, `${base}.mov`), vista = path.join(VISTA, `${base}.mp4`);

const navegador = await launchBrowser();
let ok = false;
try {
  const pagina = await navegador.newPage(W, H);
  const DUR = await openTemplate(pagina, template, query);
  if (!(DUR > 0)) throw new Error(`${nombre}: template did not expose window.DUR`);
  const enc = alphaMovArgs();
  const ff = spawnFfmpeg(['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
    '-vf', enc.vf, ...enc.codec, ...TAG709, salida], 'alpha mov');
  const sinks = [ff];
  let fv = null;
  if (!flags['no-preview']) {
    fv = spawnFfmpeg(['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-f', 'lavfi', '-i', `color=c=black:s=${W}x${H}:r=${FPS}`, '-filter_complex', '[0:v]format=gbrap,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[o];[1:v][o]overlay=shortest=1,scale=540:960,format=yuv420p',
      '-c:v', 'libx264', '-crf', '22', ...TAG709, '-movflags', '+faststart', vista], 'preview mp4');
    sinks.push(fv);
  }
  const N = await captureFrames(pagina, DUR, FPS, sinks, (i, n) => { if (!flags.json) process.stdout.write(`\r${nombre}: ${Math.round(i / n * 100)} %`); });
  sinks.forEach(s => s.stdin.end());
  await Promise.all(sinks.map(s => s.done));
  if (pagina.errors.length) console.warn(`\n${nombre}: page warnings: ${pagina.errors.join(' | ')}`);
  ok = true;
  const res = { status: 'ok', animation: nombre, mov: salida, preview: fv ? vista : null, duration: DUR, frames: N, fps: FPS, encoder: enc.kind, engine: navegador.engine };
  if (flags.json) console.log(JSON.stringify(res));
  else console.log(`\r${nombre}: listo → ${salida}  ·  vista previa → ${fv ? vista : '(off)'}`);
} catch (e) {
  console.error(`\nrender.mjs error: ${e.message}`);
} finally {
  await navegador.close();
  process.exitCode = ok ? 0 : 1;
}
