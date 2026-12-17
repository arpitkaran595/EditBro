#!/usr/bin/env node
/**
 * EditBro Cross-Platform Deterministic Frame Renderer
 * Steps window.seek(t) in headless Chrome/Edge/Chromium, captures parallel JPEG/PNG frames,
 * renders --stills contact sheets or full 30/60 FPS MP4 + WebAudio _score.wav.
 */

import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

function resolvePlaywrightPath() {
  const envPw = process.env.EDITBRO_PW_PATH;
  const home = os.homedir();
  const candidates = [
    envPw,
    path.join(home, '.editbro', 'motion-runtime', 'node_modules', 'playwright-core', 'index.mjs'),
    path.join(REPO_ROOT, 'node_modules', 'playwright-core', 'index.mjs'),
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return null;
}

function resolveBrowserExecutable() {
  if (process.env.EDITBRO_CHROME && fs.existsSync(process.env.EDITBRO_CHROME)) {
    return process.env.EDITBRO_CHROME;
  }
  const plat = os.platform();
  const cands = plat === 'win32'
    ? [
        'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
        'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
        'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
        'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
      ]
    : plat === 'darwin'
      ? [
          '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
          '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
          '/Applications/Chromium.app/Contents/MacOS/Chromium',
        ]
      : [
          '/usr/bin/google-chrome',
          '/usr/bin/chromium',
          '/usr/bin/chromium-browser',
          '/snap/bin/chromium',
        ];
  for (const c of cands) {
    if (fs.existsSync(c)) return c;
  }
  return undefined;
}

const [, , htmlArg, outArg, a3 = '60', a4 = '1', a5 = '4'] = process.argv;
if (!htmlArg || !outArg) {
  console.error('Usage: node frame_render.mjs <htmlFile> <outFile> [fps|--stills t1,t2,...] [subframes=1] [workers=4]');
  process.exit(1);
}

const pwEntry = resolvePlaywrightPath();
if (!pwEntry) {
  console.error('Missing playwright-core. Run `python scripts/doctor.py --auto-install` to bootstrap motion-runtime.');
  process.exit(2);
}

const { chromium } = await import(pathToFileURL(pwEntry).href);

const htmlAbs = path.resolve(htmlArg);
const serveRoot = fs.existsSync(htmlAbs) ? path.dirname(htmlAbs) : process.cwd();
const htmlRel = path.basename(htmlAbs);
const outAbs = path.resolve(outArg);
const ffmpegBin = process.env.EDITBRO_FFMPEG || 'ffmpeg';
const userFontsDir = path.join(os.homedir(), '.editbro', 'fonts');
const bundledFontsDir = path.join(REPO_ROOT, 'assets', 'fonts');
const enginesDir = path.join(REPO_ROOT, 'engines');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf',
  '.wav': 'audio/wav',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.bin': 'application/octet-stream',
  '.wasm': 'application/wasm',
};

const server = http.createServer((req, res) => {
  const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
  let filePath;
  if (reqPath.startsWith('/__editbro_engines__/')) {
    filePath = path.join(enginesDir, path.normalize(reqPath.slice('/__editbro_engines__/'.length)).replace(/^(\.\.[/\\])+/, ''));
  } else if (reqPath.startsWith('/__editbro_fonts__/')) {
    const relFont = path.normalize(reqPath.slice('/__editbro_fonts__/'.length)).replace(/^(\.\.[/\\])+/, '');
    const userCand = path.join(userFontsDir, relFont);
    filePath = fs.existsSync(userCand) ? userCand : path.join(bundledFontsDir, relFont);
  } else if (reqPath.startsWith('/__editbro_runtime__/')) {
    filePath = path.join(path.dirname(path.dirname(pwEntry)), path.normalize(reqPath.slice('/__editbro_runtime__/'.length)).replace(/^(\.\.[/\\])+/, ''));
  } else {
    const safePath = path.normalize(reqPath).replace(/^(\.\.[/\\])+/, '');
    filePath = path.join(serveRoot, safePath === '/' ? htmlRel : safePath);
  }
  if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }
  const ext = path.extname(filePath).toLowerCase();
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  fs.createReadStream(filePath).pipe(res);
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const pageUrl = `http://127.0.0.1:${port}/${encodeURIComponent(htmlRel)}?render`;

const runFF = (args) =>
  new Promise((res, rej) => {
    const p = spawn(ffmpegBin, args, { stdio: 'inherit' });
    p.on('close', (c) => (c === 0 ? res() : rej(new Error(`ffmpeg exited ${c}`))));
  });

const launchOpts = {
  headless: true,
  args: [
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    '--use-gl=angle',
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
    '--no-sandbox',
    '--disable-dev-shm-usage',
  ],
};
const browserExe = resolveBrowserExecutable();
if (browserExe) launchOpts.executablePath = browserExe;

const browser = await chromium.launch(launchOpts);

try {
  const probe = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  probe.on('pageerror', (err) => console.error('PAGEERROR:', err));
  await probe.goto(pageUrl, { waitUntil: 'networkidle' });
  await probe.waitForFunction(() => window.VIDEO && typeof window.seek === 'function', { timeout: 20000 });
  const V = await probe.evaluate(() => window.VIDEO);
  await probe.close();

  async function openPage() {
    const page = await browser.newPage({ viewport: { width: V.w, height: V.h }, deviceScaleFactor: 1 });
    page.on('pageerror', (err) => console.error('WORKER PAGEERROR:', err));
    await page.goto(pageUrl, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.VIDEO && typeof window.seek === 'function', { timeout: 20000 });
    await page.evaluate(async () => {
      await Promise.all([...document.fonts].map((f) => f.load().catch(() => {})));
      await document.fonts.ready;
    });
    return page;
  }

  const shot = async (page, t) => {
    await page.evaluate((time) => window.seek(time), t);
    return page.screenshot({ type: 'jpeg', quality: 94 });
  };

  if (a3 === '--stills') {
    const times = a4.split(',').map(Number);
    const tmpDir = outAbs + '.frames';
    fs.mkdirSync(path.dirname(outAbs), { recursive: true });
    fs.mkdirSync(tmpDir, { recursive: true });
    const page = await openPage();
    for (let i = 0; i < times.length; i++) {
      fs.writeFileSync(path.join(tmpDir, `${String(i).padStart(3, '0')}.jpg`), await shot(page, times[i]));
    }
    await page.close();
    const cols = Math.min(3, times.length);
    const rows = Math.ceil(times.length / cols);
    await runFF([
      '-v', 'error', '-y', '-framerate', '1',
      '-i', path.join(tmpDir, '%03d.jpg'),
      '-vf', `scale=${V.w > V.h ? 640 : 360}:-1,tile=${cols}x${rows}:padding=6:color=0x111116`,
      '-frames:v', '1', outAbs,
    ]);
    fs.rmSync(tmpDir, { recursive: true, force: true });
    console.log('Stills sheet ->', outAbs);
    process.exit(0);
  }

  const fps = Math.max(1, +a3);
  const sub = Math.max(1, +a4);
  const workers = Math.max(1, +a5);
  const N = Math.max(1, Math.round(V.duration * fps));
  fs.mkdirSync(path.dirname(outAbs), { recursive: true });
  const base = outAbs.replace(/\.mp4$/i, '');

  const audioPage = await openPage();
  const hasAudio = await audioPage.evaluate(() => typeof window.buildAudio === 'function');
  if (hasAudio) {
    const b64 = await audioPage.evaluate(async (dur) => {
      const sr = 48000;
      const ctx = new OfflineAudioContext(2, Math.ceil(sr * dur), sr);
      await window.buildAudio(ctx);
      const b = await ctx.startRendering();
      const L = b.getChannelData(0);
      const R = b.getChannelData(b.numberOfChannels > 1 ? 1 : 0);
      const i16 = new Int16Array(L.length * 2);
      for (let i = 0; i < L.length; i++) {
        i16[2 * i] = Math.max(-1, Math.min(1, L[i])) * 32767;
        i16[2 * i + 1] = Math.max(-1, Math.min(1, R[i])) * 32767;
      }
      const u8 = new Uint8Array(i16.buffer);
      let s = '';
      for (let i = 0; i < u8.length; i += 0x8000) {
        s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
      }
      return btoa(s);
    }, V.duration);
    const pcmPath = base + '.pcm';
    const wavPath = base + '_score.wav';
    fs.writeFileSync(pcmPath, Buffer.from(b64, 'base64'));
    await runFF(['-v', 'error', '-y', '-f', 's16le', '-ar', '48000', '-ac', '2', '-i', pcmPath, wavPath]);
    fs.rmSync(pcmPath);
  }
  await audioPage.close();

  const vf = sub > 1 ? ['-vf', `tmix=frames=${sub},select='eq(mod(n\\,${sub})\\,${sub - 1})',setpts=N/(${fps}*TB)`] : [];
  const t0 = Date.now();
  const per = Math.ceil(N / workers);
  const segs = [];

  await Promise.all(
    Array.from({ length: workers }, async (_, w) => {
      const a = w * per;
      const b = Math.min(N, a + per);
      if (a >= b) return;
      const seg = `${base}_seg${w}.mp4`;
      segs[w] = seg;
      const page = await openPage();
      const ff = spawn(
        ffmpegBin,
        [
          '-v', 'error', '-y',
          '-f', 'image2pipe', '-framerate', String(fps * sub), '-i', '-',
          ...vf,
          '-r', String(fps), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
          '-crf', '18', '-preset', 'medium', seg,
        ],
        { stdio: ['pipe', 'inherit', 'inherit'] }
      );
      const closed = new Promise((r) => ff.on('close', r));
      for (let f = a; f < b; f++) {
        for (let s = 0; s < sub; s++) {
          const buf = await shot(page, (f + (sub > 1 ? (s / sub) * 0.5 : 0)) / fps);
          if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
        }
      }
      ff.stdin.end();
      await closed;
      await page.close();
    })
  );

  const listPath = base + '_segs.txt';
  fs.writeFileSync(listPath, segs.filter(Boolean).map((s) => `file '${path.resolve(s)}'`).join('\n'));
  await runFF(['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', listPath, '-c', 'copy', outAbs]);
  segs.filter(Boolean).forEach((s) => fs.rmSync(s));
  fs.rmSync(listPath);
  console.log(`Rendered deterministic video -> ${outAbs} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
} finally {
  await browser.close();
  server.close();
}
