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
