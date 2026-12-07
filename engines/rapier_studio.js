/**
 * Deterministic Rapier3D physics & Forma GLB loader helpers for EditBro 60fps 3D scenes.
 * Works alongside Three.js + `@react-three/rapier` / `@dimforge/rapier3d-compat` in motion-runtime.
 */

export async function loadRapier() {
  const mod = await import('/__editbro_runtime__/@dimforge/rapier3d-compat/dist/rapier.mjs');
  const RAPIER = mod.default || mod;
  await RAPIER.init();
  return RAPIER;
}

export async function loadThreeWithGltf() {
  const THREE = await import('/__editbro_runtime__/three/build/three.module.js');
  const { GLTFLoader } = await import('/__editbro_runtime__/three/examples/jsm/loaders/GLTFLoader.js');
  return { THREE, GLTFLoader };
}

/**
 * Deterministic fixed-timestep physics snapshot cache so multi-worker Playwright `seek(t)`
 * gets bit-identical Rapier body positions at any timestamp `t >= 0`.
 */
export function buildDeterministicPhysicsTimeline(RAPIER, setupWorldFn, maxSec = 10, fps = 60) {
  const world = new RAPIER.World({ x: 0.0, y: -9.81, z: 0.0 });
  world.timestep = 1 / fps;
  const bodies = setupWorldFn(world, RAPIER) || [];
  const totalSteps = Math.ceil(maxSec * fps) + 2;
  const snapshots = [];

  for (let s = 0; s <= totalSteps; s++) {
    snapshots.push(
      bodies.map((b) => {
        const p = b.translation();
        const r = b.rotation();
        return { p: [p.x, p.y, p.z], q: [r.x, r.y, r.z, r.w] };
      })
    );
    world.step();
  }

  return {
    sampleAt(t) {
      const idx = Math.max(0, Math.min(totalSteps, Math.round(t * fps)));
      return snapshots[idx];
    },
    steps: totalSteps,
  };
}
