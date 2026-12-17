// Banco Sam Villaz · componer.mjs (EditBro adaptation) — builds the COMPLETE video:
// your video + every animation at its second + thin subtitles, in one H.264 .mp4 with the original audio.
// Original usage still works:  node componer.mjs "<tu video>" plan.json        ·  node componer.mjs --otra-vez
// plan.json = { "animaciones": [ { "archivo": "animaciones/numero.html", "params": "numero=10%&linea1=...", "inicio": 3.2 } ], "subtitulos": true }
// Extra (optional) flags: --out <file.mp4> --out-dir <dir> --marca <marca.json> --palabras <palabras.js> --fps 30 --fit crop|pad --keep-temp --json
// Template paths like "animaciones/numero.html" resolve next to plan.json, then the cwd, then this skill's assets/animations/.
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { launchBrowser } from './lib/browser.mjs';
import { fileURLToPath } from 'node:url';
import { parseFlags, readJson, loadMarca, resolveTemplate, applyMarca, spawnFfmpeg, openTemplate, captureFrames, A709, TAG709, FFMPEG, W, H } from './lib/common.mjs';

const FFPROBE = process.env.SAM_VILLAZ_FFPROBE || (FFMPEG === 'ffmpeg' ? 'ffprobe' : FFMPEG.replace(/ffmpeg(\.exe)?$/i, 'ffprobe$1'));
const { pos, flags } = parseFlags(process.argv.slice(2), ['out', 'out-dir', 'marca', 'palabras', 'fps', 'fit', 'state-dir']);
let [video, planArchivo] = pos;
const stateDir = path.resolve(flags['state-dir'] || flags['out-dir'] || process.cwd());
const ultimo = path.join(stateDir, 'ultimo.json');

function fail(msg) { console.error(`componer.mjs error: ${msg}`); if (flags.json) console.log(JSON.stringify({ status: 'error', error: msg })); process.exit(1); }

if (video === '--otra-vez' || flags['otra-vez']) {
  if (!existsSync(ultimo)) fail('Todavía no hay un video completo hecho (no ultimo.json).');
  const u = readJson(ultimo);
  video = u.video; planArchivo = u.plan;
  for (const [k, v] of Object.entries(u.flags || {})) if (flags[k] === undefined) flags[k] = v;
}
if (!video || !planArchivo) { console.log('Uso: node componer.mjs "<tu video>" plan.json [--out final.mp4]'); process.exit(1); }
video = path.resolve(video); planArchivo = path.resolve(planArchivo);
if (!existsSync(video)) fail(`Source video not found: ${video}`);
if (!existsSync(planArchivo)) fail(`Plan not found: ${planArchivo}`);

const probe = spawnSync(FFPROBE, ['-v', 'error', '-show_entries', 'format=duration:stream=codec_type', '-of', 'json', video], { encoding: 'utf8' });
if (probe.error) fail(`ffprobe not available (${probe.error.message})`);
const info = (() => { try { return JSON.parse(probe.stdout); } catch { return {}; } })();
if (!(info.streams || []).some(s => s.codec_type === 'video')) fail(`No video stream in ${video} (corrupt or not a video?)`);
const hasAudio = (info.streams || []).some(s => s.codec_type === 'audio');
const videoDur = Number(info.format?.duration || 0);

const plan = readJson(planArchivo, null);
if (!plan || typeof plan !== 'object') fail(`plan.json is not valid JSON: ${planArchivo}`);
const planDir = path.dirname(planArchivo);
const { marca, dir: marcaDir } = loadMarca(flags.marca, planDir);
const FPS = Number(flags.fps || plan.fps || 30);
const capas = (plan.animaciones || []).map(c => ({ ...c }));
for (const c of capas) {
  const ini = Number(c.inicio || 0);
  if (!Number.isFinite(ini) || ini < 0) fail(`Invalid inicio ${c.inicio} for ${c.archivo}`);
  if (videoDur && ini >= videoDur) fail(`Animation ${c.archivo} starts at ${ini}s but the video is only ${videoDur.toFixed(2)}s`);
}
// subtitles go first (underneath) so white letters never sit on top of a white-background animation (original rule)
const outDir = path.resolve(flags['out-dir'] || path.join(process.cwd(), 'MIS ANIMACIONES'));
mkdirSync(outDir, { recursive: true }); mkdirSync(stateDir, { recursive: true });
const TMP = path.join(outDir, `temp_componer_${process.pid}`);
const cleanup = () => { if (!flags['keep-temp']) rmSync(TMP, { recursive: true, force: true }); };
process.on('exit', () => { if (!flags['keep-temp']) try { rmSync(TMP, { recursive: true, force: true }); } catch { /* ignore */ } });
if (plan.subtitulos) {
  const sub = typeof plan.subtitulos === 'object' ? plan.subtitulos : {};
  const datos = flags.palabras || sub.datos || plan.palabras || '../palabras.js';
  const base = { ...(sub.y ? { y: sub.y } : {}), ...(sub.tam ? { tam: sub.tam } : {}), ...(sub.color ? { color: sub.color } : {}) };
  const probeRef = applyMarca(new URLSearchParams({ datos }).toString(), 'subtitulos.html', {}, planDir, planDir);
  const datosUrl = new URLSearchParams(probeRef).get('datos');
  if (!datosUrl.startsWith('file:')) fail(`Subtitles requested but word timings file not found (${datos}). Run transcribir.py first.`);
  const mover = Array.isArray(sub.mover) ? sub.mover.filter(m => Number.isFinite(+m.desde) && Number.isFinite(+m.hasta) && +m.y) : [];
  if (!mover.length) {
    capas.unshift({ archivo: 'animaciones/subtitulos.html', params: new URLSearchParams({ datos, ...base }).toString(), inicio: 0 });
  } else {
    // EditBro: words spoken while an overlay occupies the subtitle band go to their own subtitle layer at another Y
    // (one layer per window, template unchanged). The base layer gets an invisible break word so its previous group
    // disappears before the window (the template keeps a group on screen until the next group starts).
    const raw = readFileSync(fileURLToPath(datosUrl), 'utf8');
    const words = JSON.parse(raw.slice(raw.indexOf('['), raw.lastIndexOf(']') + 1));
    const win = mover.map(m => ({ desde: +m.desde, hasta: +m.hasta, y: +m.y, ws: [] })).sort((a, b) => a.desde - b.desde);
    const baseWords = [];
    for (const w of words) { const z = win.find(m => w.s >= m.desde && w.s < m.hasta); (z ? z.ws : baseWords).push(w); }
    for (const z of win) {
      const prev = [...baseWords].reverse().find(w => w.s < z.desde && w.w !== '');
      const s = Math.max(z.desde, prev ? prev.e + 0.31 : z.desde);
      baseWords.push({ w: '', s, e: s });
      baseWords.sort((a, b) => a.s - b.s);
    }
    const subDir = TMP;
    mkdirSync(subDir, { recursive: true });
    const layers = [];
    const sets = [['base', baseWords, null], ...win.map((z, i) => [`win${i}`, z.ws, z.y])];
    for (const [key, ws, y] of sets) {
      if (!ws.some(w => w.w)) continue;
      const f = path.join(subDir, `palabras_${key}.js`);
      writeFileSync(f, 'window.PALABRAS = ' + JSON.stringify(ws) + ';\n');
      layers.push({ archivo: 'animaciones/subtitulos.html', params: new URLSearchParams({ datos: f, ...base, ...(y ? { y: String(y) } : {}) }).toString(), inicio: 0 });
    }
    capas.unshift(...layers);
  }
}

let salida = flags.out ? path.resolve(flags.out) : null;
if (!salida) {
  const raiz = path.join(outDir, path.basename(video).replace(/\.[^.]+$/, '') + '_completo');
  salida = raiz + '.mp4';
  for (let v = 2; existsSync(salida); v++) salida = `${raiz}_v${v}.mp4`;
}
mkdirSync(path.dirname(salida), { recursive: true });
const keep = {}; for (const k of ['out-dir', 'marca', 'palabras', 'fps', 'fit']) if (flags[k] !== undefined) keep[k] = flags[k];
writeFileSync(ultimo, JSON.stringify({ video, plan: planArchivo, flags: keep }, null, 1));

mkdirSync(TMP, { recursive: true });
const t0 = Date.now();
let navegador;
try {
  // 1 · every animation → .mov with straight alpha (ProRes 4444, which ffmpeg overlays correctly on Mac/Windows/Linux)
  navegador = await launchBrowser();
  const pagina = await navegador.newPage(W, H);
  for (const [k, c] of capas.entries()) {
    const template = resolveTemplate(c.archivo, planDir);
    const DUR = await openTemplate(pagina, template, applyMarca(c.params, template, marca, marcaDir, planDir));
    if (!(DUR > 0)) throw new Error(`${c.archivo}: template did not expose window.DUR`);
    c.dur = DUR;
    c.mov = path.join(TMP, `capa${k}.mov`);
    const ff = spawnFfmpeg(['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-vf', A709, '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', ...TAG709, c.mov], `layer ${k + 1}`);
    await captureFrames(pagina, DUR, FPS, [ff]);
    ff.stdin.end(); await ff.done;
    if (pagina.errors.length) { console.warn(`layer ${k + 1} page warnings: ${pagina.errors.join(' | ')}`); pagina.errors.length = 0; }
    if (!flags.json) console.log(`capa ${k + 1}/${capas.length}: ${path.basename(c.archivo)} lista (${DUR.toFixed(2)}s @ ${Number(c.inicio || 0).toFixed(2)}s)`);
  }
  await navegador.close(); navegador = null;

  // 2 · everything over your video, each layer at its second
  const entradas = ['-i', video];
  capas.forEach(c => entradas.push('-itsoffset', String(c.inicio || 0), '-i', c.mov));
  const fit = flags.fit === 'pad'
    ? `scale=${W}:${H}:force_original_aspect_ratio=decrease,pad=${W}:${H}:(ow-iw)/2:(oh-ih)/2:color=black`
    : `scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H}`;
  let filtro = `[0:v]${fit},setsar=1,fps=${FPS}[b0]`;
  capas.forEach((c, k) => { filtro += `;[b${k}][${k + 1}:v]overlay=0:0:eof_action=pass[b${k + 1}]`; });
  const args = ['-y', '-v', 'error', ...entradas, '-filter_complex', filtro, '-map', `[b${capas.length}]`, '-map', '0:a?',
    '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-pix_fmt', 'yuv420p', ...TAG709, '-c:a', 'aac', '-b:a', '192k'];
  if (videoDur) args.push('-t', videoDur.toFixed(3));
  args.push('-movflags', '+faststart', salida);
  const r = spawnSync(FFMPEG, args, { stdio: ['ignore', 'inherit', 'pipe'], encoding: 'utf8' });
  if (r.error || r.status !== 0) throw new Error(`final ffmpeg composition failed (code ${r.status}): ${(r.stderr || r.error?.message || '').trim().slice(-500)}`);
  cleanup();
  const res = { status: 'ok', output: salida, layers: capas.map(c => ({ archivo: c.archivo, inicio: Number(c.inicio || 0), dur: c.dur })), audio: hasAudio, video_duration: videoDur, seconds: Math.round((Date.now() - t0) / 1000) };
  if (flags.json) console.log(JSON.stringify(res)); else console.log(`Listo → ${salida}`);
} catch (e) {
  if (navegador) await navegador.close().catch(() => {});
  cleanup();
  fail(e.message);
}
