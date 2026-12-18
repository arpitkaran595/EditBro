#!/usr/bin/env node
/**
 * EditBro Talking-Head Browser Motion Compositor
 * Renders batch motion clips (rotoscoped behind-head kinetic type with velocity blur,
 * full-screen Moonshot/@creativeedits.mov editorial polarity cutaways locked to Whisper
 * word timestamps, and spring-animated editorial insight cards) in ONE shared Chromium
 * instance so edit_pipeline.py never falls back to static Pillow PNG boxes.
 *
 * Usage: node scripts/talking_head_compositor.mjs <jobs.json>
 */

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

function resolvePlaywrightPath() {
  const home = os.homedir();
  const cands = [
    process.env.EDITBRO_PW_PATH,
    path.join(home, '.editbro', 'motion-runtime', 'node_modules', 'playwright-core', 'index.mjs'),
    path.join(REPO_ROOT, 'node_modules', 'playwright-core', 'index.mjs'),
  ].filter(Boolean);
  for (const c of cands) {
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

const jobsPath = process.argv[2];
if (!jobsPath || !fs.existsSync(jobsPath)) {
  console.error('Usage: node talking_head_compositor.mjs <jobs.json>');
  process.exit(1);
}

const pwEntry = resolvePlaywrightPath();
if (!pwEntry) {
  console.error('Missing playwright-core in ~/.editbro/motion-runtime');
  process.exit(2);
}

const spec = JSON.parse(fs.readFileSync(jobsPath, 'utf8'));
const W = spec.width || 1080;
const H = spec.height || 1920;
const FPS = spec.fps || 30;
const jobs = spec.jobs || [];
const ffmpegBin = process.env.EDITBRO_FFMPEG || 'ffmpeg';
const userFontsDir = path.join(os.homedir(), '.editbro', 'fonts');
const bundledFontsDir = path.join(REPO_ROOT, 'assets', 'fonts');
const enginesDir = path.join(REPO_ROOT, 'engines');

const STAGE_HTML = `<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face { font-family: 'InterTight'; src: url('/__editbro_fonts__/InterTight-Bold.ttf') format('truetype'); font-weight: 800 900; }
  @font-face { font-family: 'InterTight'; src: url('/__editbro_fonts__/inter-tight-700.woff2') format('woff2'); font-weight: 700; }
  @font-face { font-family: 'InterTight'; src: url('/__editbro_fonts__/inter-tight-400.woff2') format('woff2'); font-weight: 400 600; }
  @font-face { font-family: 'PlayfairItalic'; src: url('/__editbro_fonts__/PlayfairDisplay-BoldItalic.ttf') format('truetype'); font-weight: 700; font-style: italic; }
  @font-face { font-family: 'JBMono'; src: url('/__editbro_fonts__/jetbrains-mono-400.woff2') format('woff2'); font-weight: 400 700; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: ${W}px; height: ${H}px; overflow: hidden; background: transparent; -webkit-font-smoothing: antialiased; }
  canvas { display: block; width: ${W}px; height: ${H}px; }
</style>
</head>
<body>
<canvas id="cv" width="${W}" height="${H}"></canvas>
<script type="module">
import {
  EASING,
  velocityBlurPx,
  renderRotoscopeColorWallMarquee,
  renderBlueMuseThreeTierCaption,
  renderHollowOutlineGiantFigure,
  renderConcentricEditorialRings,
  renderPosterBgSwap,
  renderMarqueeWhipBehind,
  renderFlutedOrbitArc,
  renderSlateMetallicNode,
  renderSpotlightStickerPolarity,
  renderVelvetGlassOrb,
} from '/__editbro_engines__/viral_talking_head_engine.js';

const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
let JOB = null;

function roundRect(ctx, x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

window.setJob = function(job) {
  JOB = job;
};

window.renderAt = function(localT) {
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (!JOB) return;
  const W = cv.width, H = cv.height;
  const dur = Math.max(0.4, JOB.duration || 2.2);

  if (JOB.kind === 'behind_subject') {
    const word = String(JOB.headline || 'FOCUS').toUpperCase();
    const kicker = String(JOB.kicker || '').toUpperCase();
    const ink = JOB.ink || '#14161E';
    const accent = JOB.accent || '#D9381E';
    const kickerCol = JOB.kicker_color || '#52525B';
    const yCenter = Math.round(H * (JOB.y_ratio || 0.25));
    const exitFade = localT > dur - 0.18 ? Math.max(0, (dur - localT) / 0.18) : 1;

    // Fit monumental display font wide across 86-90% canvas so short words span clearly past both sides of head
    let fontSize = Math.round(W * 0.225);
    const trackingRatio = word.length <= 6 ? 0.035 : -0.02;
    const measureWord = (fs) => {
      ctx.font = \`900 \${fs}px 'InterTight', sans-serif\`;
      const tr = fs * trackingRatio;
      return [...word].reduce((acc, ch) => acc + ctx.measureText(ch).width, 0) + tr * Math.max(0, word.length - 1);
    };
    while (measureWord(fontSize) > W * 0.90 && fontSize > 68) {
      fontSize -= 6;
    }

    // Kicker micro-tag + solid accent rule above behind-head word
    if (kicker) {
      const ku = EASING.expoOut(localT / 0.24);
      ctx.save();
      ctx.globalAlpha = exitFade * ku;
      const kSize = Math.max(20, Math.round(W * 0.024));
      ctx.font = \`700 \${kSize}px 'JBMono', monospace\`;
      const kw = ctx.measureText(kicker).width;
      const ky = yCenter - fontSize * 0.66 + (1 - ku) * 18;
      // Solid pill chip for crisp contrast on any wall
      const pw = kw + 44, ph = kSize + 20;
      ctx.fillStyle = accent;
      roundRect(ctx, (W - pw) / 2, ky - ph / 2, pw, ph, ph / 2);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(kicker, W / 2, ky + 1);
      ctx.restore();
    }

    // Per-letter staggered monumental behind-head typography with velocity blur
    ctx.font = \`900 \${fontSize}px 'InterTight', sans-serif\`;
    const chars = [...word];
    const tracking = fontSize * trackingRatio;
    const widths = chars.map((ch) => ctx.measureText(ch).width);
    const totalW = widths.reduce((a, b) => a + b, 0) + tracking * Math.max(0, chars.length - 1);
    const driftScale = 0.985 + 0.03 * (localT / dur);

    ctx.save();
    ctx.translate(W / 2, yCenter);
    ctx.scale(driftScale, driftScale);
    let cursorX = -totalW / 2;

    chars.forEach((ch, idx) => {
      const lt = localT - idx * 0.026;
      const cw = widths[idx];
      if (lt > 0) {
        const u = EASING.expoOut(lt / 0.25);
        const blur = velocityBlurPx(lt, 0.25, 11);
        const dy = (1 - u) * 52;
        const sc = 0.84 + 0.16 * u;
        ctx.save();
        ctx.translate(cursorX + cw / 2, dy);
        ctx.scale(sc, sc);
        ctx.globalAlpha = exitFade * Math.min(1, u * 1.35);
        if (blur > 0.6) ctx.filter = \`blur(\${blur.toFixed(1)}px)\`;
        ctx.fillStyle = ink;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(ch, 0, 0);
        ctx.restore();
      }
      cursorX += cw + tracking;
    });
    ctx.restore();
    return;
  }

  if (JOB.kind === 'polarity_cutaway') {
    const isObs = (JOB.theme || 'obsidian') === 'obsidian';
    const bg = isObs ? '#0A0C12' : '#F6F3EC';
    const fg = isObs ? '#F7F5EE' : '#12141B';
    const dim = isObs ? 'rgba(247,245,238,0.24)' : 'rgba(18,20,27,0.22)';
    const accent = JOB.accent || (isObs ? '#FF4B2B' : '#D9381E');
    const ruleCol = isObs ? 'rgba(255,255,255,0.10)' : 'rgba(18,20,27,0.10)';

    // Full-screen editorial canvas
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // Subtle architectural grid lines (solid hairline, zero muddy gradients)
    ctx.strokeStyle = ruleCol;
    ctx.lineWidth = 1;
    const padX = Math.round(W * 0.085);
    ctx.beginPath();
    ctx.moveTo(padX, 0); ctx.lineTo(padX, H);
    ctx.moveTo(W - padX, 0); ctx.lineTo(W - padX, H);
    ctx.moveTo(0, Math.round(H * 0.16)); ctx.lineTo(W, Math.round(H * 0.16));
    ctx.moveTo(0, Math.round(H * 0.84)); ctx.lineTo(W, Math.round(H * 0.84));
    ctx.stroke();

    // Top editorial index header (zero tool watermark on user/client videos)
    const headU = EASING.expoOut(localT / 0.24);
    ctx.save();
    ctx.globalAlpha = headU;
    ctx.font = \`700 \${Math.round(W * 0.025)}px 'JBMono', monospace\`;
    ctx.fillStyle = accent;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(JOB.kicker || '01 // KEY SHIFT').toUpperCase(), padX + 24, Math.round(H * 0.125));
    ctx.fillStyle = dim;
    ctx.textAlign = 'right';
    const tcSec = Math.floor(JOB.in_sec || 0);
    const tcStr = \`00:\${String(tcSec).padStart(2, '0')}\`;
    ctx.fillText(tcStr, W - padX - 24, Math.round(H * 0.125));
    ctx.restore();

    // Progressive word-locked editorial typography (Bold InterTight + Italic Playfair accent)
    const absT = (JOB.in_sec || 0) + localT;
    const words = JOB.words || [];
    const camScale = 0.985 + 0.045 * (localT / dur);

    ctx.save();
    ctx.translate(W / 2, H / 2);
    ctx.scale(camScale, camScale);
    ctx.translate(-W / 2, -H / 2);

    const baseSize = words.length <= 5 ? Math.round(W * 0.118) : Math.round(W * 0.098);
    const maxLineW = W - padX * 2 - 48;
    const lineH = Math.round(baseSize * 1.32);

    // Measure & wrap lines mixing sans & italic serif highlight words
    const tokens = words.map((w, idx) => {
      const clean = String(w.text || w.word || '').trim();
      const isHighlight = Boolean(w.highlight) || (idx === words.length - 1) || (clean.length >= 6 && idx % 3 === 1);
      const font = isHighlight
        ? \`italic 700 \${Math.round(baseSize * 1.06)}px 'PlayfairItalic', Georgia, serif\`
        : \`800 \${baseSize}px 'InterTight', sans-serif\`;
      ctx.font = font;
      return { ...w, clean, isHighlight, font, width: ctx.measureText(clean).width };
    });

    const spaceW = Math.round(baseSize * 0.28);
    const lines = [];
    let curLine = [], curW = 0;
    for (const tk of tokens) {
      const addW = (curLine.length ? spaceW : 0) + tk.width + (tk.isHighlight ? 28 : 0);
      if (curLine.length && curW + addW > maxLineW) {
        lines.push({ items: curLine, totalW: curW });
        curLine = [tk];
        curW = tk.width + (tk.isHighlight ? 28 : 0);
      } else {
        curLine.push(tk);
        curW += addW;
      }
    }
    if (curLine.length) lines.push({ items: curLine, totalW: curW });

    const blockH = lines.length * lineH;
    let y = (H - blockH) / 2 + lineH * 0.5;

    for (const ln of lines) {
      let x = padX + 32;
      for (const tk of ln.items) {
        const wStart = typeof tk.start === 'number' ? tk.start : (JOB.in_sec || 0);
        const dt = absT - (wStart - 0.04);
        if (dt >= 0) {
          const u = EASING.springPop(Math.min(1, dt / 0.22));
          const blur = velocityBlurPx(dt, 0.18, 8);
          const isCurrent = absT <= (tk.end || wStart + 0.35) + 0.18;
          ctx.save();
          ctx.font = tk.font;
          const drawW = tk.width + (tk.isHighlight ? 28 : 0);
          ctx.translate(x + drawW / 2, y + (1 - Math.min(1, u)) * 26);
          ctx.scale(0.9 + 0.1 * u, 0.9 + 0.1 * u);
          if (blur > 0.5) ctx.filter = \`blur(\${blur.toFixed(1)}px)\`;

          if (tk.isHighlight) {
            const ph = Math.round(baseSize * 1.12);
            ctx.fillStyle = accent;
            roundRect(ctx, -drawW / 2, -ph * 0.54, drawW, ph, 16);
            ctx.fill();
            ctx.fillStyle = '#FFFFFF';
          } else {
            ctx.fillStyle = isCurrent ? fg : (isObs ? 'rgba(247,245,238,0.82)' : 'rgba(18,20,27,0.82)');
          }
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(tk.clean, 0, 0);
          ctx.restore();
        }
        x += tk.width + (tk.isHighlight ? 28 : 0) + spaceW;
      }
      y += lineH;
    }
    ctx.restore();

    // Bottom progress accent bar
    const progW = (W - padX * 2) * Math.min(1, localT / dur);
    ctx.fillStyle = accent;
    ctx.fillRect(padX, Math.round(H * 0.84) - 4, progW, 4);

    // 6-frame editorial motion-bridge wipe on entry & exit (eliminates jarring hard-cut slides)
    const wipeCol = isObs ? '#F6F3EC' : '#0A0C12';
    if (localT < 0.20) {
      const wu = EASING.quartInOut(localT / 0.20);
      const bw = W * 0.45;
      ctx.fillStyle = wipeCol;
      ctx.fillRect(-bw + wu * (W + bw * 1.5), 0, bw, H);
    } else if (localT > dur - 0.18) {
      const wu = EASING.quartInOut((localT - (dur - 0.18)) / 0.18);
      const bw = W * 0.45;
      ctx.fillStyle = wipeCol;
      ctx.fillRect(-bw + wu * (W + bw * 1.5), 0, bw, H);
    }
    return;
  }

  if (JOB.kind === 'kinetic_card') {
    const isDarkCard = JOB.card_dark !== false;
    const enterU = EASING.springPop(Math.min(1, localT / 0.28));
    const exitU = localT > dur - 0.20 ? EASING.expoOut((dur - localT) / 0.20) : 1;
    const blur = velocityBlurPx(localT, 0.24, 9);

    const cw = Math.round(W * 0.82);
    const ch = Math.round(H * 0.115);
    const cx = Math.round((W - cw) / 2);
    // Strict Y-Zone Collision Guard: NEVER allow UI cards inside lower caption zone (0.64-0.86)
    const rawYRatio = Number(JOB.y_ratio || 0.085);
    const safeYRatio = rawYRatio > 0.56 ? 0.085 : rawYRatio;
    const cy = Math.round(H * safeYRatio);
    const accent = JOB.accent || '#FF4B2B';

    ctx.save();
    ctx.globalAlpha = Math.max(0, Math.min(1, enterU * exitU));
    ctx.translate(W / 2, cy + ch / 2 + (1 - enterU) * -42);
    ctx.scale(0.92 + 0.08 * enterU, 0.92 + 0.08 * enterU);
    if (blur > 0.5) ctx.filter = \`blur(\${blur.toFixed(1)}px)\`;

    // Clean soft shadow + solid card surface (zero cheap Canva white pill)
    ctx.shadowColor = 'rgba(0,0,0,0.28)';
    ctx.shadowBlur = 32;
    ctx.shadowOffsetY = 14;
    ctx.fillStyle = isDarkCard ? '#10131B' : '#FAF8F3';
    roundRect(ctx, -cw / 2, -ch / 2, cw, ch, 24);
    ctx.fill();

    ctx.shadowColor = 'transparent';
    ctx.lineWidth = 2;
    ctx.strokeStyle = isDarkCard ? 'rgba(255,255,255,0.14)' : 'rgba(18,20,27,0.12)';
    roundRect(ctx, -cw / 2, -ch / 2, cw, ch, 24);
    ctx.stroke();

    // Left vertical accent pill bar
    ctx.fillStyle = accent;
    roundRect(ctx, -cw / 2 + 22, -ch / 2 + 22, 8, ch - 44, 4);
    ctx.fill();

    // Kicker mono tag
    const kicker = String(JOB.kicker || 'INSIGHT').toUpperCase();
    ctx.font = \`700 \${Math.round(ch * 0.155)}px 'JBMono', monospace\`;
    ctx.fillStyle = accent;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(kicker, -cw / 2 + 48, -ch * 0.19);

    // Mixed Sans + Italic Serif headline
    const words = String(JOB.headline || 'Key Takeaway').trim().split(/\\s+/);
    const lastWord = words.length > 1 ? words.pop() : '';
    const firstPart = words.join(' ');
    const hSize = Math.round(ch * 0.285);
    let tx = -cw / 2 + 48;
    const ty = ch * 0.16;

    if (firstPart) {
      ctx.font = \`800 \${hSize}px 'InterTight', sans-serif\`;
      ctx.fillStyle = isDarkCard ? '#F7F5EE' : '#12141B';
      ctx.fillText(firstPart, tx, ty);
      tx += ctx.measureText(firstPart + ' ').width;
    }
    if (lastWord) {
      ctx.font = \`italic 700 \${Math.round(hSize * 1.06)}px 'PlayfairItalic', Georgia, serif\`;
      ctx.fillStyle = isDarkCard ? '#F2B544' : accent;
      ctx.fillText(lastWord, tx, ty);
    }

    // Animated hairline progress bar at bottom edge
    const pW = (cw - 48) * Math.min(1, localT / dur);
    ctx.fillStyle = accent;
    roundRect(ctx, -cw / 2 + 24, ch / 2 - 5, pW, 3, 1.5);
    ctx.fill();

    ctx.restore();
    return;
  }

  if (JOB.kind === 'color_wall_marquee') {
    renderRotoscopeColorWallMarquee(ctx, localT, {
      word: JOB.headline || 'FOCUS',
      startT: 0,
      endT: dur,
      bgColor: JOB.accent || '#D9381E',
      width: W,
      height: H,
      fontFamily: "'InterTight', sans-serif",
    });
    return;
  }

  if (JOB.kind === 'hollow_figure') {
    renderHollowOutlineGiantFigure(ctx, localT, {
      text: JOB.headline || '$50,000',
      startT: 0,
      endT: dur,
      x: W / 2,
      y: Math.round(H * (JOB.y_ratio || 0.54)),
      strokeColor: JOB.accent || '#F5E97E',
      fontSize: Math.round(W * 0.18),
      fontFamily: "'InterTight', sans-serif",
    });
    return;
  }

  if (JOB.kind === 'concentric_rings') {
    renderConcentricEditorialRings(ctx, localT, {
      startT: 0,
      endT: dur,
      cx: W / 2,
      cy: Math.round(H * (JOB.y_ratio || 0.28)),
      strokeColor: JOB.ink || 'rgba(255,255,255,0.78)',
    });
    return;
  }

  if (JOB.kind === 'three_tier_caption') {
    renderBlueMuseThreeTierCaption(ctx, localT, {
      tier1: JOB.tier1 || 'CREATE',
      tier2: JOB.tier2 || 'CLARITY',
      tier3: JOB.tier3 || 'first',
      t1Start: 0,
      t2Start: 0.24,
      t3Start: 0.48,
      endT: dur,
      x: W / 2,
      y: Math.round(H * 0.74),
      accent: JOB.accent || '#5EB8FF',
      sansFamily: "'InterTight', sans-serif",
      serifFamily: "'PlayfairItalic', Georgia, serif",
    });
    return;
  }

  if (JOB.kind === 'poster_bg_swap') {
    renderPosterBgSwap(ctx, localT, {
      word: JOB.headline || 'FOCUS',
      kicker: JOB.kicker || '',
      variant: JOB.variant || 'cobalt',
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      yRatio: JOB.y_ratio || 0.24,
      serifFamily: "'PlayfairItalic', Georgia, serif",
      sansFamily: "'InterTight', sans-serif",
    });
    return;
  }

  if (JOB.kind === 'marquee_whip_behind') {
    renderMarqueeWhipBehind(ctx, localT, {
      word: JOB.headline || 'focus',
      kicker: JOB.kicker || '',
      hollow: Boolean(JOB.hollow),
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      yRatio: JOB.y_ratio || 0.24,
      accent: JOB.accent || '#FACC15',
      sansFamily: "'InterTight', sans-serif",
    });
    return;
  }

  if (JOB.kind === 'fluted_orbit_arc') {
    renderFlutedOrbitArc(ctx, localT, {
      headline: JOB.headline || 'key shift',
      tags: JOB.tags || [],
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      sansFamily: "'InterTight', sans-serif",
      serifFamily: "'PlayfairItalic', Georgia, serif",
      monoFamily: "'JBMono', monospace",
    });
    return;
  }

  if (JOB.kind === 'slate_metallic_node') {
    renderSlateMetallicNode(ctx, localT, {
      word: JOB.headline || 'LIMITS',
      kicker: JOB.kicker || '',
      tags: JOB.tags || [],
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      sansFamily: "'InterTight', sans-serif",
      monoFamily: "'JBMono', monospace",
    });
    return;
  }

  if (JOB.kind === 'spotlight_sticker_polarity') {
    renderSpotlightStickerPolarity(ctx, localT, {
      word: JOB.headline || 'BRAIN',
      kicker: JOB.kicker || '',
      variant: JOB.variant || 'cream_blob',
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      yRatio: JOB.y_ratio || 0.24,
      sansFamily: "'InterTight', sans-serif",
      serifFamily: "'PlayfairItalic', Georgia, serif",
    });
    return;
  }

  if (JOB.kind === 'velvet_glass_orb') {
    renderVelvetGlassOrb(ctx, localT, {
      word: JOB.headline || 'limits',
      kicker: JOB.kicker || '',
      tags: JOB.tags || [],
      startT: 0,
      endT: dur,
      width: W,
      height: H,
      sansFamily: "'InterTight', sans-serif",
    });
    return;
  }
};
</script>
</body>
</html>`;

const MIME = {
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
};

const server = http.createServer((req, res) => {
  const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
  if (reqPath === '/' || reqPath === '/stage.html') {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(STAGE_HTML);
    return;
  }
  let fp = null;
  if (reqPath.startsWith('/__editbro_engines__/')) {
    fp = path.join(enginesDir, path.normalize(reqPath.slice('/__editbro_engines__/'.length)).replace(/^(\.\.[/\\])+/, ''));
  } else if (reqPath.startsWith('/__editbro_fonts__/')) {
    const relFont = path.normalize(reqPath.slice('/__editbro_fonts__/'.length)).replace(/^(\.\.[/\\])+/, '');
    const userFp = path.join(userFontsDir, relFont);
    const bundledFp = path.join(bundledFontsDir, relFont);
    fp = fs.existsSync(userFp) ? userFp : bundledFp;
  }
  if (!fp || !fs.existsSync(fp)) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(fp).toLowerCase()] || 'application/octet-stream' });
  fs.createReadStream(fp).pipe(res);
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;
const pageUrl = `http://127.0.0.1:${port}/stage.html`;

const { chromium } = await import(pathToFileURL(pwEntry).href);
const launchOpts = {
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu-vsync'],
};
const exe = resolveBrowserExecutable();
if (exe) launchOpts.executablePath = exe;

const browser = await chromium.launch(launchOpts);

try {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.goto(pageUrl, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => typeof window.setJob === 'function' && typeof window.renderAt === 'function');
  await page.evaluate(async () => {
    await Promise.all([...document.fonts].map((f) => f.load().catch(() => {})));
    await document.fonts.ready;
  });

  const OPAQUE_KINDS = new Set([
    'polarity_cutaway',
    'poster_bg_swap',
    'marquee_whip_behind',
    'spotlight_sticker_polarity',
    'fluted_orbit_arc',
    'slate_metallic_node',
    'velvet_glass_orb',
    'color_wall_marquee',
  ]);
  for (const job of jobs) {
    const dur = Math.max(0.4, Number(job.duration || 2.2));
    const totalFrames = Math.max(2, Math.round(dur * FPS));
    const isAlpha = !OPAQUE_KINDS.has(job.kind);
    const outPath = path.resolve(job.out_path);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });

    await page.evaluate((j) => window.setJob(j), job);

    const ffArgs = isAlpha
      ? [
          '-y', '-v', 'error',
          '-f', 'image2pipe', '-vcodec', 'png', '-framerate', String(FPS), '-i', '-',
          '-c:v', 'png', '-pix_fmt', 'rgba', outPath,
        ]
      : [
          '-y', '-v', 'error',
          '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', String(FPS), '-i', '-',
          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', outPath,
        ];

    const enc = spawn(ffmpegBin, ffArgs, { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = 0; f < totalFrames; f++) {
      const t = f / FPS;
      await page.evaluate((lt) => window.renderAt(lt), t);
      const buf = isAlpha
        ? await page.screenshot({ type: 'png', omitBackground: true })
        : await page.screenshot({ type: 'jpeg', quality: 94 });
      if (!enc.stdin.write(buf)) {
        await new Promise((r) => enc.stdin.once('drain', r));
      }
    }
    enc.stdin.end();
    const code = await new Promise((resolve, reject) => {
      enc.on('error', reject);
      enc.on('close', resolve);
    });
    if (code !== 0) {
      throw new Error(`FFmpeg exited with code ${code} for job ${job.id}`);
    }
  }
} finally {
  await browser.close();
  server.close();
}
console.log(JSON.stringify({ status: 'ok', rendered: jobs.length }));
