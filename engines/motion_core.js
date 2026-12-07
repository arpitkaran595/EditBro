/**
 * EditBro Deterministic Motion Core (browser ES module for 30/60 FPS window.seek(t) rendering).
 */

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, k) => a + (b - a) * k;
export const seg = (t, a, b) => clamp((t - a) / Math.max(0.0001, b - a));
export const easeInOut = (x) => {
  x = clamp(x);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};
export const easeOutExpo = (x) => {
  x = clamp(x);
  return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
};
export const easeOutCubic = (x) => {
  x = clamp(x);
  return 1 - Math.pow(1 - x, 3);
};

export function spring(t, w = 14, z = 0.78) {
  if (t <= 0) return 0;
  if (z >= 1) return 1 - Math.exp(-w * t) * (1 + w * t);
  const wd = w * Math.sqrt(1 - z * z);
  return 1 - Math.exp(-z * w * t) * (Math.cos(wd * t) + (z * w / wd) * Math.sin(wd * t));
}

/** Smooth SaaS CSS shape morphing via inset clip-path + border-radius interpolation. */
export function morphInset(p, from = [0, 0, 0, 0, 0], to = [20, 20, 20, 20, 28]) {
  const k = easeInOut(clamp(p));
  const [t, r, b, l, rad] = [0, 1, 2, 3, 4].map((i) => lerp(from[i], to[i], k).toFixed(2));
  return `inset(${t}% ${r}% ${b}% ${l}% round ${rad}px)`;
}

/** Deterministic SVG path coordinate morphing between matching point arrays. */
export function morphPolygonPath(p, ptsA, ptsB, closed = true) {
  const k = easeInOut(clamp(p));
  const len = Math.min(ptsA.length, ptsB.length);
  if (!len) return '';
  let d = '';
  for (let i = 0; i < len; i++) {
    const x = lerp(ptsA[i][0], ptsB[i][0], k).toFixed(2);
    const y = lerp(ptsA[i][1], ptsB[i][1], k).toFixed(2);
    d += (i === 0 ? `M ${x} ${y}` : ` L ${x} ${y}`);
  }
  return closed ? d + ' Z' : d;
}

/** Smooth SaaS continuous ambient hover/float offset (prevents frozen cards). */
export function continuousFloat(t, ampY = 6, ampRot = 0.6, freq = 1.6, phase = 0) {
  const y = Math.sin(t * freq + phase) * ampY;
  const r = Math.cos(t * (freq * 0.72) + phase) * ampRot;
  return `translateY(${y.toFixed(2)}px) rotate(${r.toFixed(2)}deg)`;
}

/** Specular SaaS card light-sweep percentage (-40% to 140%). */
export function shimmerSweep(t, period = 2.8, offset = 0) {
  const u = ((t + offset) % period) / period;
  return lerp(-45, 145, easeInOut(u));
}

/** Smooth continuous subtle camera push/breathe so shots never look dead or static. */
export function microBreathe(t, minScale = 1.0, maxScale = 1.035, speed = 0.45) {
  const wave = 0.5 - 0.5 * Math.cos(t * speed * Math.PI);
  return lerp(minScale, maxScale, wave);
}

/** SaaS Zoom-Cut Matching: seamless velocity punch into/out of a transition cut boundary. */
export function zoomMatchCut(t, cutTime, windowSec = 0.26, peakScale = 1.18) {
  const dt = t - cutTime;
  if (Math.abs(dt) >= windowSec) return 1.0;
  const p = 1.0 - Math.abs(dt) / Math.max(0.001, windowSec);
  return lerp(1.0, peakScale, easeInOut(p));
}

/** Geometric Match-Cut Portal: interpolate bounding card/pill geometry [x, y, w, h, rad] smoothly. */
export function matchCutPortal(p, fromBox, toBox) {
  const k = easeInOut(clamp(p));
  const [x, y, w, h, r] = [0, 1, 2, 3, 4].map((i) => lerp(fromBox[i], toBox[i], k));
  return {
    transform: `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px)`,
    width: `${w.toFixed(2)}px`,
    height: `${h.toFixed(2)}px`,
    borderRadius: `${r.toFixed(2)}px`,
  };
}

/** Zero-Spoiler Word-Locked Reveal: strictly hidden until spoken Whisper timestamp targetTime. */
export function wordReveal(t, targetTime, dur = 0.24) {
  if (t < targetTime) return { opacity: 0, progress: 0, translateY: 16 };
  const p = spring(t - targetTime, 15, 0.82);
  const lin = clamp((t - targetTime) / Math.max(0.05, dur));
  return {
    opacity: clamp(lin * 1.15),
    progress: p,
    translateY: lerp(16, 0, clamp(p, 0, 1.08)),
  };
}

export function rng(seed) {
  let s = seed | 0;
  return () => {
    s = (s + 0x6D2B79F5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function groupWords(words, maxPerGroup = 4) {
  const out = [];
  for (let i = 0; i < (words || []).length; i += maxPerGroup) {
    out.push(words.slice(i, i + maxPerGroup));
  }
  return out;
}

export function syncCaptions(t, voOffset, groups, wrapEl, pillEl) {
  if (!wrapEl || !pillEl) return;
  const vt = t - (voOffset || 0);
  const grp = groups.find((g) => g.length && vt >= g[0].start - 0.08 && vt <= g[g.length - 1].end + 0.25);
  if (!grp) {
    wrapEl.style.display = 'none';
    return;
  }
  wrapEl.style.display = 'flex';
  pillEl.innerHTML = grp.map((w) => {
    let cls = 'cw';
    if (vt >= w.start && vt <= w.end + 0.08) cls += ' active';
    else if (vt > w.end + 0.08) cls += ' past';
    return `<span class="${cls}">${String(w.word).replace(/</g, '&lt;')}</span>`;
  }).join('');
}

export async function buildScore(ctx, dur, mood = 'launch_synth') {
  const master = ctx.createGain();
  master.gain.setValueAtTime(0.85, 0);
  master.connect(ctx.destination);

  const nb = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
  const nd = nb.getChannelData(0);
  const r = rng(90210);
  for (let i = 0; i < nd.length; i++) nd[i] = r() * 2 - 1;

  if (mood === 'vox_chamber' || mood === 'luxury_rhodes') {
    const chords = mood === 'vox_chamber'
      ? [[146.83, 220.0, 261.63, 329.63], [174.61, 220.0, 261.63, 349.23], [196.0, 246.94, 293.66, 392.0]]
      : [[130.81, 196.0, 246.94, 329.63], [116.54, 174.61, 220.0, 293.66], [98.0, 146.83, 196.0, 246.94]];
    const step = 3.2;
    for (let st = 0, c = 0; st < dur; st += step, c++) {
      const en = Math.min(dur, st + step + 0.1);
      chords[c % chords.length].forEach((hz) => {
        const o = ctx.createOscillator(), f = ctx.createBiquadFilter(), g = ctx.createGain();
        o.type = mood === 'vox_chamber' ? 'triangle' : 'sine';
        o.frequency.setValueAtTime(hz, st);
        f.type = 'lowpass'; f.frequency.setValueAtTime(1000, st);
        g.gain.setValueAtTime(0.001, st);
        g.gain.linearRampToValueAtTime(0.08, st + 0.35);
        g.gain.linearRampToValueAtTime(0.001, en);
        o.connect(f); f.connect(g); g.connect(master);
        o.start(st); o.stop(en + 0.04);
      });
    }
    return;
  }

  if (mood === 'math_bells' || mood === 'optics_pulse') {
    const notes = mood === 'math_bells' ? [261.63, 329.63, 392.0, 523.25, 392.0, 329.63] : [110, 164.81, 220, 261.63, 329.63, 440];
    const dt = mood === 'math_bells' ? 0.36 : 0.25;
    for (let i = 0; i * dt < dur - 0.2; i++) {
      const st = i * dt;
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = mood === 'optics_pulse' && i % 4 === 0 ? 'triangle' : 'sine';
      o.frequency.setValueAtTime(notes[i % notes.length], st);
      g.gain.setValueAtTime(0.075, st);
      g.gain.exponentialRampToValueAtTime(0.001, st + dt * 0.92);
      o.connect(g); g.connect(master); o.start(st); o.stop(st + dt);
    }
    return;
  }

  // Default 122 BPM launch_synth / creator_trap
  const beat = 60 / 122;
  const bass = [55.0, 55.0, 65.41, 49.0];
  for (let b = 0; b * beat < dur - 0.4; b++) {
    const bt = b * beat;
    const hz = bass[Math.floor(b / 4) % bass.length];
    if (b % 2 === 0) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine'; o.frequency.setValueAtTime(118, bt); o.frequency.exponentialRampToValueAtTime(hz, bt + 0.09);
      g.gain.setValueAtTime(0.42, bt); g.gain.exponentialRampToValueAtTime(0.001, bt + 0.34);
      o.connect(g); g.connect(master); o.start(bt); o.stop(bt + 0.36);
    }
    if (b % 2 === 1) {
      const ns = ctx.createBufferSource(); ns.buffer = nb;
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.setValueAtTime(1800, bt);
      const g = ctx.createGain(); g.gain.setValueAtTime(0.16, bt); g.gain.exponentialRampToValueAtTime(0.001, bt + 0.14);
      ns.connect(bp); bp.connect(g); g.connect(master); ns.start(bt); ns.stop(bt + 0.16);
    }
  }
}
