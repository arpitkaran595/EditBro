// sam-villaz-animations · shared helpers for render.mjs and componer.mjs (no hardcoded user paths).
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { spawn, spawnSync } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { SKILL_ROOT } from './browser.mjs';

export { SKILL_ROOT };
export const ANIM_DIR = path.join(SKILL_ROOT, 'assets', 'animations');
export const FFMPEG = process.env.SAM_VILLAZ_FFMPEG || 'ffmpeg';
export const W = 1080, H = 1920;

export function parseFlags(argv, flagsWithValue = []) {
  const pos = [], flags = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const [k, v] = a.slice(2).split('=');
      if (v !== undefined) flags[k] = v;
      else if (flagsWithValue.includes(k)) flags[k] = argv[++i];
      else flags[k] = true;
    } else pos.push(a);
  }
  return { pos, flags };
}

export function readJson(p, fallback = {}) {
  try { return JSON.parse(readFileSync(p, 'utf8').replace(/^\uFEFF/, '')); } catch { return fallback; }
}

/** marca.json lookup: explicit --marca, then <baseDir>/marca.json (original kit behaviour), then skill config/marca.json */
export function loadMarca(explicit, baseDir) {
  const cands = [explicit, path.join(baseDir, 'marca.json'), path.join(process.cwd(), 'marca.json'), path.join(SKILL_ROOT, 'config', 'marca.json')].filter(Boolean);
  for (const c of cands) {
    if (existsSync(c)) {
      const raw = readJson(c, {});
      const marca = {};
      for (const [k, v] of Object.entries(raw)) if (typeof v === 'string' ? v.trim() : v) marca[k] = v;
      return { marca, dir: path.dirname(path.resolve(c)), file: path.resolve(c) };
    }
  }
  return { marca: {}, dir: baseDir, file: null };
}

const FONT_DIRS = () => [path.join(SKILL_ROOT, 'assets', 'fonts'), path.join(os.homedir(), '.editbro', 'fonts')];

/** If the brand font exists locally (assets/fonts or ~/.editbro/fonts) use it offline instead of Google Fonts. */
export function findLocalFont(name) {
  if (!name) return null;
  const key = name.toLowerCase().replace(/[^a-z0-9]/g, '');
  for (const d of FONT_DIRS()) {
    if (!existsSync(d)) continue;
    const files = readdirSync(d).filter(f => /\.(ttf|otf|woff2?)$/i.test(f));
    const exact = files.find(f => f.toLowerCase().replace(/\.(ttf|otf|woff2?)$/, '').replace(/[^a-z0-9]/g, '') === key)
      || files.find(f => f.toLowerCase().replace(/[^a-z0-9]/g, '').startsWith(key + 'regular'))
      || files.find(f => f.toLowerCase().replace(/[^a-z0-9]/g, '').startsWith(key));
    if (exact) return path.join(d, exact);
  }
  return null;
}

const isUrl = v => /^[a-z][a-z0-9+.-]*:/i.test(v) && !/^[a-z]:[\\/]/i.test(v);

/** Original kit paths are relative to the animaciones/ folder (e.g. ../palabras.js, ../foto.jpg, ../fuentes/x.ttf). */
export function resolveAssetRef(value, baseDir) {
  if (!value || isUrl(value)) return value;
  const cands = path.isAbsolute(value) ? [value] : [path.resolve(baseDir, 'animaciones', value), path.resolve(baseDir, value), path.resolve(process.cwd(), value)];
  const hit = cands.find(c => existsSync(c));
  return hit ? pathToFileURL(hit).href : value;
}

/** Template lookup: as given (relative to plan/cwd), then bundled copy in assets/animations/ (including category subfolders). */
export function resolveTemplate(archivo, baseDir) {
  const base = path.basename(archivo);
  const rel = archivo.replace(/^animaciones[\\/]/i, '');
  const cands = [
    path.resolve(baseDir, archivo),
    path.resolve(process.cwd(), archivo),
    path.join(ANIM_DIR, rel),
    path.join(ANIM_DIR, base),
    path.join(ANIM_DIR, 'motion-graphics', base),
    path.join(ANIM_DIR, 'talking-head', base),
  ];
  const hit = cands.find(c => existsSync(c));
  if (!hit) throw new Error(`Animation template not found: ${archivo}`);
  return hit;
}

/** Same brand rules as the original kit: brand colour wins except on subtitles (stay white); paleta= keeps exact colours. */
export function applyMarca(params, archivo, marca, marcaDir, baseDir) {
  const d = Object.fromEntries(new URLSearchParams(params || ''));
  const isSub = path.basename(archivo).includes('subtitulos');
  if (!d.paleta) {
    if (marca.color && !isSub) d.color = marca.color;
    for (const k of ['fuente', 'archivo_fuente']) if (marca[k]) d[k] = marca[k];
    if (marca.foto && !d.foto && path.basename(archivo).includes('comentario')) d.foto = marca.foto;
    if (marca.nombre && !d.nombre && path.basename(archivo).includes('comentario')) d.nombre = marca.nombre;
  }
  if (d.archivo_fuente) d.archivo_fuente = resolveAssetRef(d.archivo_fuente, marca.archivo_fuente === d.archivo_fuente ? marcaDir : baseDir);
  else if (d.fuente) { const local = findLocalFont(d.fuente); if (local) d.archivo_fuente = pathToFileURL(local).href; }
  if (d.foto) d.foto = resolveAssetRef(d.foto, marca.foto === d.foto ? marcaDir : baseDir);
  if (d.datos) d.datos = resolveAssetRef(d.datos, baseDir);
  return new URLSearchParams(d).toString();
}

let _encoders;
export function hasEncoder(name) {
  if (!_encoders) {
    const r = spawnSync(FFMPEG, ['-hide_banner', '-encoders'], { encoding: 'utf8' });
    if (r.error) throw new Error(`FFmpeg not found (${FFMPEG}). Install FFmpeg or set SAM_VILLAZ_FFMPEG.`);
    _encoders = r.stdout || '';
  }
  return new RegExp(`\\s${name}\\s`).test(_encoders);
}

// RGB -> YUV with a real BT.709 matrix (from the original kit; otherwise ffmpeg uses 601 and saturated colours shift)
export const A709 = 'format=gbrap,scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le';
export const TAG709 = ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709'];

/** Alpha .mov encoder: macOS → HEVC+alpha via VideoToolbox (original), otherwise ProRes 4444 (original Windows path). */
export function alphaMovArgs({ forceProres = false } = {}) {
  const mac = process.platform === 'darwin';
  if (mac && !forceProres && hasEncoder('hevc_videotoolbox')) {
    return { kind: 'hevc_alpha', vf: 'format=rgba,premultiply=inplace=1', codec: ['-c:v', 'hevc_videotoolbox', '-alpha_quality', '0.9', '-b:v', '12M', '-tag:v', 'hvc1', '-pix_fmt', 'bgra'] };
  }
  return { kind: 'prores4444', vf: 'format=rgba,premultiply=inplace=1,' + A709, codec: ['-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16'] };
}

export function spawnFfmpeg(args, label) {
  const p = spawn(FFMPEG, args, { stdio: ['pipe', 'inherit', 'pipe'] });
  let err = '';
  p.stderr.on('data', d => { err += d; process.stderr.write(d); });
  p.done = new Promise((res, rej) => {
    p.on('error', e => rej(new Error(`${label}: cannot start ffmpeg (${e.message})`)));
    p.on('close', code => code === 0 ? res() : rej(new Error(`${label}: ffmpeg exited with code ${code}. ${err.trim().slice(-400)}`)));
  });
  p.stdin.on('error', () => {}); // surfaced via p.done
  return p;
}

export const writeFrame = (p, png) => p.stdin.write(png) ? null : new Promise(r => p.stdin.once('drain', r));

/** Load a template page and wait exactly like the original kit (LETRA, READY, fonts). Returns duration. */
export async function openTemplate(page, templatePath, query) {
  await page.goto(pathToFileURL(templatePath).href + (query ? '?' + query : ''));
  await page.evaluate(async () => { await window.LETRA; await window.READY; await document.fonts.ready; });
  return page.evaluate(() => window.DUR);
}

/** Step window.seek(t) for every frame and stream PNGs to sinks. Identical consecutive DOM states reuse the last PNG. */
export async function captureFrames(page, dur, fps, sinks, onProgress) {
  const N = Math.round(dur * fps);
  let lastSig = null, lastPng = null;
  for (let i = 0; i < N; i++) {
    const sig = await page.evaluate(t => {
      window.seek(t);
      const s = document.body.innerHTML; let h = 2166136261;
      for (let k = 0; k < s.length; k++) { h ^= s.charCodeAt(k); h = Math.imul(h, 16777619); }
      return s.length + ':' + (h >>> 0);
    }, i / fps);
    const png = sig === lastSig && lastPng ? lastPng : await page.screenshot();
    lastSig = sig; lastPng = png;
    await Promise.all(sinks.map(s => writeFrame(s, png)));
    if (onProgress && i % fps === 0) onProgress(i, N);
  }
  return N;
}
