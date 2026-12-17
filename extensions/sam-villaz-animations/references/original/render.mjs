// Banco Sam Villaz · convierte una animación (.html) en un video sin fondo para CapCut.
// Uso: node render.mjs animaciones/<nombre>.html "texto=Mi método&color=#3B82F6"
// Si existe marca.json (tu color y tu letra), se usa sola en todas las animaciones.
// Mac → .mov HEVC con transparencia · Windows → .mov ProRes 4444 con transparencia (las dos con alfa premultiplicado).
// Además deja una vista previa .mp4 sobre negro en MIS ANIMACIONES/vista previa (la que se manda al chat: el .mov sin fondo ahí se ve en blanco).
import puppeteer from 'puppeteer';
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , archivo, params = ''] = process.argv;
if (!archivo) { console.log('Uso: node render.mjs animaciones/<nombre>.html "texto=...&color=#..."'); process.exit(1); }
const nombre = path.basename(archivo, '.html');
const datos = Object.fromEntries(new URLSearchParams(params));
const marca = existsSync('marca.json') ? JSON.parse(readFileSync('marca.json', 'utf8')) : {};
// paleta=… (comando copiado en una paleta del banco): sale EXACTO con esos colores; marca.json no lo toca
if (!datos.paleta) {
  if (marca.color && nombre !== 'subtitulos') datos.color = marca.color;      // los subtítulos se quedan blancos
  for (const k of ['fuente', 'archivo_fuente']) if (marca[k]) datos[k] = marca[k];
}
const sufijo = (datos.texto || datos.palabra || '').replace(/[^\p{L}\p{N}]+/gu, '_').slice(0, 30);
const VISTA = path.join('MIS ANIMACIONES', 'vista previa');
mkdirSync(VISTA, { recursive: true });
const mac = process.platform === 'darwin';
const base = `${nombre}${sufijo ? '_' + sufijo : ''}`;
const salida = path.join('MIS ANIMACIONES', `${base}.mov`), vista = path.join(VISTA, `${base}.mp4`);

const navegador = await puppeteer.launch({ headless: true, args: ['--force-color-profile=srgb', '--font-render-hinting=none', '--allow-file-access-from-files'] });
const pagina = await navegador.newPage();
await pagina.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
await pagina.goto(pathToFileURL(path.resolve(archivo)).href + '?' + new URLSearchParams(datos), { waitUntil: 'load' });
await pagina.evaluate(async () => { await window.LETRA; await window.READY; await document.fonts.ready; });
const DUR = await pagina.evaluate(() => window.DUR), FPS = 30, N = Math.round(DUR * FPS);

// Windows: el ProRes necesita pasar de RGB a YUV con la matriz 709 de verdad; si no, ffmpeg usa la 601 y los colores
// fuertes salen más claros. En Mac no hace falta: la HEVC con alfa la convierte la Mac misma.
const A709 = ',format=gbrap,scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le';
const codec = mac
  ? ['-c:v', 'hevc_videotoolbox', '-alpha_quality', '0.9', '-b:v', '12M', '-tag:v', 'hvc1', '-pix_fmt', 'bgra']
  : ['-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16'];
const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
  '-vf', 'format=rgba,premultiply=inplace=1' + (mac ? '' : A709), ...codec, '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', salida], { stdio: ['pipe', 'inherit', 'inherit'] });
const fv = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
  '-f', 'lavfi', '-i', `color=c=black:s=1080x1920:r=${FPS}`, '-filter_complex', '[0:v]format=gbrap,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[o];[1:v][o]overlay=shortest=1,scale=540:960,format=yuv420p',
  '-c:v', 'libx264', '-crf', '22', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', vista], { stdio: ['pipe', 'inherit', 'inherit'] });
const escribe = (p, png) => p.stdin.write(png) ? null : new Promise(r => p.stdin.once('drain', r));

for (let i = 0; i < N; i++) {
  await pagina.evaluate(t => window.seek(t), i / FPS);
  const png = await pagina.screenshot({ type: 'png', omitBackground: true });
  await Promise.all([escribe(ff, png), escribe(fv, png)]);
  if (i % 30 === 0) process.stdout.write(`\r${nombre}: ${Math.round(i / N * 100)} %`);
}
ff.stdin.end(); fv.stdin.end();
await Promise.all([ff, fv].map(p => new Promise(r => p.on('close', r))));
await navegador.close();
console.log(`\r${nombre}: listo → ${salida}  ·  vista previa para el chat → ${vista}`);
