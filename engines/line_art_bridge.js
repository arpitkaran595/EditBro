/**
 * EditBro deterministic 60fps Line-Art SVG Animation helper (MIT)
 * Inspired by JDhruv14/line-art-animation (ink, gait, motion, daynight).
 * Provides deterministic time-of-day interpolation + bipedal walk kinematics for window.seek(t).
 */

export const DAYNIGHT_STAGES = [
  { t: 0.00, name: 'Dawn',      skyTop: '#2D3A64', skyBot: '#F7B58B', paper: '#FBF6EE', ink: '#1E1B24', sunAlpha: 0.45, lampGlow: 0.40 },
  { t: 0.30, name: 'Midday',    skyTop: '#7EC4EC', skyBot: '#E8F3F8', paper: '#FBF8F1', ink: '#17161B', sunAlpha: 0.90, lampGlow: 0.00 },
  { t: 0.65, name: 'Golden',    skyTop: '#4A5B8C', skyBot: '#F49B6A', paper: '#F7EFE2', ink: '#1D1821', sunAlpha: 0.65, lampGlow: 0.25 },
  { t: 1.00, name: 'Midnight',  skyTop: '#0E1428', skyBot: '#1D2948', paper: '#161C2E', ink: '#E9ECF5', sunAlpha: 0.05, lampGlow: 1.00 },
];

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

export function lerpColor(hexA, hexB, u) {
  const [r1, g1, b1] = hexToRgb(hexA);
  const [r2, g2, b2] = hexToRgb(hexB);
  const t = Math.max(0, Math.min(1, u));
  const r = Math.round(r1 + (r2 - r1) * t);
  const g = Math.round(g1 + (g2 - g1) * t);
  const b = Math.round(b1 + (b2 - b1) * t);
  return `rgb(${r}, ${g}, ${b})`;
}

export function sampleDayNight(phase01) {
  const p = Math.max(0, Math.min(1, phase01));
  for (let i = 0; i < DAYNIGHT_STAGES.length - 1; i++) {
    const a = DAYNIGHT_STAGES[i];
    const b = DAYNIGHT_STAGES[i + 1];
    if (p >= a.t && p <= b.t) {
      const u = (p - a.t) / Math.max(0.0001, b.t - a.t);
      return {
        stage: u < 0.5 ? a.name : b.name,
        skyTop: lerpColor(a.skyTop, b.skyTop, u),
        skyBot: lerpColor(a.skyBot, b.skyBot, u),
        paper: lerpColor(a.paper, b.paper, u),
        ink: lerpColor(a.ink, b.ink, u),
        sunAlpha: a.sunAlpha + (b.sunAlpha - a.sunAlpha) * u,
        lampGlow: a.lampGlow + (b.lampGlow - a.lampGlow) * u,
      };
    }
  }
  return DAYNIGHT_STAGES[0];
}

export function computeWalkerPose(timeSec, stepHz = 1.65, stride = 22) {
  const phase = timeSec * stepHz * Math.PI * 2;
  const bob = Math.abs(Math.sin(phase)) * -4.5;
  const legL = Math.sin(phase) * stride;
  const legR = Math.sin(phase + Math.PI) * stride;
  const armL = Math.sin(phase + Math.PI) * (stride * 0.72);
  const armR = Math.sin(phase) * (stride * 0.72);
  const lean = 4 + Math.sin(phase * 2) * 1.2;
  return { bob, legL, legR, armL, armR, lean };
}
