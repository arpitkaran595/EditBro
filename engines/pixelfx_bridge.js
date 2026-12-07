/**
 * Deterministic fixed-timestep canvas bridge for `patch-gg/pixelfx` inside EditBro 60fps scenes.
 * Loads MIT `pixelfx` from `/__editbro_runtime__/pixelfx/src/core/index.js` when installed.
 */

export async function loadPixelFxCore() {
  return import('/__editbro_runtime__/pixelfx/src/core/index.js');
}

export async function loadPixelFxEffect(category, name) {
  return import(`/__editbro_runtime__/pixelfx/src/fx/${category}/${name}.js`);
}

/**
 * Render an installed pixelfx effect deterministically at timestamp `t` onto a target canvas.
 * Re-steps from a fixed seed at dt=1/60s cleanly cached per controller so seek(t) is repeatable across workers.
 */
export function createDeterministicFxPlayer(core, effectMod, width, height, opts = {}, bgHex = '#0A0B0F') {
  const stepDt = 1 / 60;
  let simTime = -1;
  let fx = null;
  let frame = core.createFrame(width, height);
  let img = null;

  const ensureFx = () => {
    frame = core.createFrame(width, height);
    fx = core.createFx(effectMod, { x: width / 2, y: height * 0.65, seed: 42, ...opts });
    simTime = 0;
  };

  ensureFx();

  return {
    drawAt(ctx, targetW, targetH, t) {
      if (t < simTime - 1e-4) ensureFx();
      while (simTime < t - 1e-4) {
        fx.update(stepDt);
        simTime += stepDt;
      }
      core.clearFrame(frame);
      fx.draw(frame, 'back');
      fx.draw(frame, 'front');
      if (!img) img = ctx.createImageData(width, height);
      core.composite(frame, img.data, bgHex);
      const off = new OffscreenCanvas(width, height);
      const octx = off.getContext('2d');
      octx.putImageData(img, 0, 0);
      ctx.imageSmoothingEnabled = false;
      ctx.clearRect(0, 0, targetW, targetH);
      ctx.drawImage(off, 0, 0, targetW, targetH);
    },
  };
}
