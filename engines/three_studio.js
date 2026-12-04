/**
 * EditBro Three.js Studio Physics, Camera Rig & Multi-Look Helpers (v3.2 MIT)
 * Deterministic t-only functions for sub-frame motion blur (--subframes), DoF camera arcs,
 * volumetric studio lighting, weighted object physics, and 1-flag look dressing.
 */
import { clamp, lerp, seg, easeInOut, easeOutExpo, easeOutCubic } from '/__editbro_engines__/motion_core.js';

export const GRAVITY_MPS2 = 9.81;

/** Pure weighted stretch curve: small anticipation dip -> rapid upward elongation -> rubber hold. */
export function stretchCurve(t, at, { rise = 0.35, back = 0.12, dip = 0.07, lead = 0.09 } = {}) {
  const d = t - at;
  if (d < -lead) return 0;
  if (d < 0) return -dip * Math.sin((Math.PI * (d + lead)) / lead);
  if (d < rise) return 1 - Math.pow(1 - d / rise, 3);
  const e = d - rise;
  return (1 - back) + back * Math.exp(-e * 7) * Math.cos(e * 15);
}

/** Volume-preserving squish curve: compresses along Y and expands XZ proportionately, then rebounds cleanly. */
export function squishCurve(t, at, { press = 0.18, hold = 0.20 } = {}) {
  const d = t - at;
  if (d <= 0) return 0;
  if (d < press) return easeInOut(d / press);
  if (d < press + hold) return 1 + 0.03 * Math.sin(((d - press) / hold) * Math.PI);
  const e = d - press - hold;
  return Math.exp(-e * 11) * Math.cos(e * 17);
}

/** Real-gravity ballistic jump with pre-crouch, flight pitch, impact impulse, and post-land rock. */
export function gravityJump(t, at, { height = 0.16, crouchDur = 0.10 } = {}) {
  const v0 = Math.sqrt(2 * GRAVITY_MPS2 * height);
  const flightT = (2 * v0) / GRAVITY_MPS2;
  const d = t - at;
  const landAt = at + flightT;
  const post = t - landAt;
  return {
    y: d > 0 && d < flightT ? v0 * d - 0.5 * GRAVITY_MPS2 * d * d : 0,
    crouch: Math.sin(Math.PI * seg(t, at - crouchDur, at)),
    air: Math.sin(Math.PI * seg(t, at, landAt)),
    hit: post > 0 ? Math.exp(-post * 34) : 0,
    rock: post > 0 ? Math.exp(-post * 5) * Math.sin(post * 23) : 0,
    landAt,
  };
}

/** Staggered exploded-assembly separation curve: lifts layers apart with slight float, then locks down. */
export function apartLayers(t, at, lockAt, lag = 0, { liftDur = 0.40, snapDur = 0.20 } = {}) {
  const d = t - at - lag;
  if (d <= 0) return 0;
  const outEase = d < liftDur ? easeOutExpo(d / liftDur) * 1.04 : 1 + 0.012 * Math.sin((d - liftDur) * 5.2);
  const back = seg(t, lockAt - snapDur + lag * 0.4, lockAt);
  return outEase * (1 - back * back * back);
}

/** Short damped vibration impulse right when separated layers lock shut. */
export function lockShake(t, lockAt) {
  const d = t - lockAt;
  return d > 0 ? Math.exp(-d * 30) * Math.cos(d * 60) : 0;
}

/** Evaluate cubic Bezier point cleanly across four 3D tuples [x, y, z]. */
export function cubicBezierCamera(p, pts) {
  const u = clamp(p, 0, 1);
  const o = 1 - u;
  const b0 = o * o * o, b1 = 3 * o * o * u, b2 = 3 * o * u * u, b3 = u * u * u;
  return [
    b0 * pts[0][0] + b1 * pts[1][0] + b2 * pts[2][0] + b3 * pts[3][0],
    b0 * pts[0][1] + b1 * pts[1][1] + b2 * pts[2][1] + b3 * pts[3][1],
    b0 * pts[0][2] + b1 * pts[1][2] + b2 * pts[2][2] + b3 * pts[3][2],
  ];
}

/** Curated 3D material & atmosphere look dressings switchable dynamically or via CLI presets. */
export const LOOK_PALETTES = {
  lit: { bg: 0x0e1016, keyColor: 0xffdfba, keyInt: 2.6, fillColor: 0x7dd3fc, fillInt: 0.75, metal: 0.22, rough: 0.42 },
  clay: { bg: 0xeae5dc, keyColor: 0xfff5eb, keyInt: 2.2, fillColor: 0xcbd5e1, fillInt: 1.1, metal: 0.0, rough: 0.92 },
  paper: { bg: 0xf6f2e9, keyColor: 0xffffff, keyInt: 2.0, fillColor: 0xe2e8f0, fillInt: 1.0, metal: 0.0, rough: 0.98 },
  blueprint: { bg: 0x0b1d3a, keyColor: 0x60a5fa, keyInt: 2.4, fillColor: 0x1e3a8a, fillInt: 0.9, metal: 0.1, rough: 0.55 },
  toon: { bg: 0x181b28, keyColor: 0xffffff, keyInt: 2.8, fillColor: 0x94a3b8, fillInt: 0.8, metal: 0.0, rough: 0.85 },
  chrome: { bg: 0x07090f, keyColor: 0xfde68a, keyInt: 3.1, fillColor: 0x38bdf8, fillInt: 1.3, metal: 0.94, rough: 0.12 },
  neon: { bg: 0x050509, keyColor: 0xf43f5e, keyInt: 2.9, fillColor: 0x06b6d4, fillInt: 1.4, metal: 0.45, rough: 0.25 },
  voxel: { bg: 0x101827, keyColor: 0xfef08a, keyInt: 2.4, fillColor: 0x86efac, fillInt: 0.95, metal: 0.05, rough: 0.72 },
};

/** Attach warm directional key (subtle sub-frame jitter support) + cool ambient fill rig. */
export function createStudioLights(THREE, scene, lookName = 'lit', jitterSeed = 0) {
  const cfg = LOOK_PALETTES[lookName] || LOOK_PALETTES.lit;
  scene.background = new THREE.Color(cfg.bg);
  const jx = Math.sin(jitterSeed * 12.9898) * 0.14;
  const jy = Math.cos(jitterSeed * 78.233) * 0.10;

  const key = new THREE.DirectionalLight(cfg.keyColor, cfg.keyInt);
  key.position.set(3.2 + jx, 4.4 + jy, 2.8);
  key.castShadow = true;

  const fill = new THREE.DirectionalLight(cfg.fillColor, cfg.fillInt);
  fill.position.set(-3.0 - jx * 0.5, 2.2, -1.8);

  const hemi = new THREE.HemisphereLight(cfg.fillColor, cfg.bg, 0.42);
  scene.add(key, fill, hemi);
  return { key, fill, hemi, config: cfg };
}

/** Deterministic drifting atmospheric dust particles driven purely by time t. */
export function buildDustField(THREE, count = 240, bounds = [4, 2.5, 4]) {
  const pos = new Float32Array(count * 3);
  const base = [];
  for (let i = 0; i < count; i++) {
    const rx = ((Math.sin(i * 91.7) * 43758.5453) % 1 + 1) % 1;
    const ry = ((Math.sin(i * 173.3) * 19341.217) % 1 + 1) % 1;
    const rz = ((Math.sin(i * 257.1) * 51823.91) % 1 + 1) % 1;
    base.push([(rx - 0.5) * bounds[0], (ry - 0.2) * bounds[1], (rz - 0.5) * bounds[2]]);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({ color: 0xfde68a, size: 0.022, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending });
  const points = new THREE.Points(geo, mat);
  points.userData.update = (t) => {
    const arr = geo.attributes.position.array;
    for (let i = 0; i < count; i++) {
      const [bx, by, bz] = base[i];
      arr[i * 3] = bx + Math.sin(t * 0.35 + i) * 0.08;
      arr[i * 3 + 1] = by + Math.cos(t * 0.25 + i * 0.7) * 0.06;
      arr[i * 3 + 2] = bz;
    }
    geo.attributes.position.needsUpdate = true;
  };
  points.userData.update(0);
  return points;
}
