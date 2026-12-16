// Banco Sam Villaz · arma el VIDEO COMPLETO: tu video + las animaciones en su segundo + los subtítulos, en un solo .mp4.
// Uso: node componer.mjs "<tu video>" plan.json      ·  Otra vez el último video (p. ej. con tu marca nueva): node componer.mjs --otra-vez
// plan.json = { "animaciones": [ { "archivo": "animaciones/numero.html", "params": "numero=10%&linea1=...", "inicio": 3.2 } ], "subtitulos": true }
// Si existe marca.json (tu color y tu letra), se usa sola en todas las capas. Los subtítulos usan palabras.js (lo hace transcribir.py).
// Sale en MIS ANIMACIONES/<tu video>_completo.mp4 (1080×1920); si ya existe, _completo_v2, _v3… (nunca borra el anterior).
import puppeteer from 'puppeteer';
import { spawn, execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

let [, , video, planArchivo] = process.argv;
if (video === '--otra-vez') {
  if (!existsSync('ultimo.json')) { console.log('Todavía no hay un video completo hecho.'); process.exit(1); }
  ({ video, plan: planArchivo } = JSON.parse(readFileSync('ultimo.json', 'utf8')));
}
if (!video || !planArchivo) { console.log('Uso: node componer.mjs "<tu video>" plan.json'); process.exit(1); }
writeFileSync('ultimo.json', JSON.stringify({ video: path.resolve(video), plan: path.resolve(planArchivo) }, null, 1));
const plan = JSON.parse(readFileSync(planArchivo, 'utf8'));
const marca = existsSync('marca.json') ? JSON.parse(readFileSync('marca.json', 'utf8')) : {};
const capas = [...(plan.animaciones || [])];
// los subtítulos van primero (debajo): así no quedan letras blancas encima de una animación de fondo blanco
if (plan.subtitulos) capas.unshift({ archivo: 'animaciones/subtitulos.html', params: 'datos=../palabras.js', inicio: 0 });
function conMarca(c) {   // tu color y tu letra ganan; los subtítulos se quedan blancos
  const d = Object.fromEntries(new URLSearchParams(c.params || ''));
  if (d.paleta) return new URLSearchParams(d).toString();   // capa con paleta del banco: sus colores exactos
  if (marca.color && !c.archivo.includes('subtitulos')) d.color = marca.color;
  for (const k of ['fuente', 'archivo_fuente']) if (marca[k]) d[k] = marca[k];
  return new URLSearchParams(d).toString();
}
const TMP = 'temp_componer'; mkdirSync(TMP, { recursive: true }); mkdirSync('MIS ANIMACIONES', { recursive: true });

// 1 · cada animación a un .mov con transparencia (ProRes 4444, que ffmpeg sabe mezclar en Mac y Windows)
const navegador = await puppeteer.launch({ headless: true, args: ['--force-color-profile=srgb', '--font-render-hinting=none', '--allow-file-access-from-files'] });
const pagina = await navegador.newPage();
await pagina.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
for (const [k, c] of capas.entries()) {
  await pagina.goto(pathToFileURL(path.resolve(c.archivo)).href + '?' + conMarca(c), { waitUntil: 'load' });
  await pagina.evaluate(async () => { await window.LETRA; await window.READY; await document.fonts.ready; });
  const N = Math.round(await pagina.evaluate(() => window.DUR) * 30);
  c.mov = path.join(TMP, `capa${k}.mov`);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'png', '-i', '-',
    '-vf', 'format=gbrap,scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le',   // RGB → YUV 709 de verdad (si no, ffmpeg usa la 601 y los colores fuertes salen más claros)
    '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', c.mov], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let i = 0; i < N; i++) {
    await pagina.evaluate(t => window.seek(t), i / 30);
    const png = await pagina.screenshot({ type: 'png', omitBackground: true });
    if (!ff.stdin.write(png)) await new Promise(r => ff.stdin.once('drain', r));
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r));
  console.log(`capa ${k + 1}/${capas.length}: ${path.basename(c.archivo)} lista`);
}
await navegador.close();

// 2 · todo encima de tu video, cada capa en su segundo
const entradas = ['-i', video];
capas.forEach(c => entradas.push('-itsoffset', String(c.inicio || 0), '-i', c.mov));
let filtro = '[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30[b0]';
capas.forEach((c, k) => { filtro += `;[b${k}][${k + 1}:v]overlay=0:0:eof_action=pass[b${k + 1}]`; });
const raiz = path.join('MIS ANIMACIONES', path.basename(video).replace(/\.[^.]+$/, '') + '_completo');
let salida = raiz + '.mp4';
for (let v = 2; existsSync(salida); v++) salida = `${raiz}_v${v}.mp4`;
execFileSync('ffmpeg', ['-y', '-v', 'error', ...entradas, '-filter_complex', filtro, '-map', `[b${capas.length}]`, '-map', '0:a?',
  '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', salida], { stdio: 'inherit' });
rmSync(TMP, { recursive: true, force: true });
console.log(`Listo → ${salida}  (mándalo al chat)`);
