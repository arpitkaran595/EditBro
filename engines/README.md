# EditBro Deterministic Motion Engine (`engines/`)

Deterministic 30/60 FPS `window.seek(t)` rendering engine with zero shaky `zoompan`, spring physics, offline WebAudio synthesis, and synchronized `timeline.json` layer export.

## Core Runtime Files

- [`engines/motion_core.js`](motion_core.js) — Browser ES module served at `/__editbro_engines__/motion_core.js` by `scripts/frame_render.mjs`.
  - **Math & Springs**: `clamp(x, a, b)`, `lerp(a, b, k)`, `seg(t, a, b)`, `easeInOut(x)`, `easeOutExpo(x)`, `easeOutCubic(x)`, `spring(t, w=14, z=0.78)`, `rng(seed)`.
  - **Word-Synced Captions**: `groupWords(words, maxPerGroup=4)` and `syncCaptions(t, voOffset, groups, wrapEl, pillEl)` drive word-by-word highlight pills from Whisper JSON (`work/captions.words.json`).
  - **Procedural Offline Audio (`buildScore`)**: Synthesizes deterministic stereo WAV scores using `OfflineAudioContext` for moods: `'launch_synth'`, `'creator_trap'`, `'vox_chamber'`, `'luxury_rhodes'`, `'math_bells'`, and `'optics_pulse'`.
- [`scripts/frame_render.mjs`](../scripts/frame_render.mjs) — Cross-platform Node/Playwright-Core deterministic renderer:
  - Maps `/__editbro_engines__/` -> `engines/`, `/__editbro_fonts__/` -> `~/.editbro/fonts/`, and `/__editbro_runtime__/` -> `~/.editbro/motion-runtime/node_modules/` (so Three.js runs completely offline when bootstrapped via `doctor.py --auto-install`).
  - Supports `--stills 0.5,2.5,5.0` visual contact-sheet QA renders and parallel worker frame capture into `ffmpeg` + WebAudio `_score.wav`.
- [`scripts/motion_render.py`](../scripts/motion_render.py) — Compiles any `storyboard.json` + optional `--params` + `--words` into deterministic HTML (`window.VIDEO` + `window.seek(t)`), supporting 7 built-in animated scene archetypes (`type`: `"hero"`, `"chart"`, `"quote_doc"`, `"code"`, `"browser_ui"`, `"math_plot"`, `"three_orbit"`), renders frames via Playwright (or smooth static-safe headless Chromium fade fallback when Playwright isn't installed), and exports `--timeline-out timeline.json` + `--stems-dir`.

### Built-In `storyboard.json` Scene Archetypes (`type`)

1. **`"hero"` (default):** Kicker badge, spring headline reveal, accent rule, body copy & animated metric cards (`metrics`).
2. **`"chart"`:** Vox/Documentary vertical bar chart with live spring height & numeric counters (`data: [{label, value}]`).
3. **`"quote_doc"`:** Editorial document/paper card with animated yellow/accent highlighter sweep (`source`, `quote`, `highlight_text`).
4. **`"code"`:** Terminal/editor window revealing `code_lines` line-by-line (`filename`, `code_lines`).
5. **`"browser_ui"`:** Perspective-tilted 3D SaaS browser card with animated cursor pointer & pills (`url`, `ui_title`, `ui_pills`).
6. **`"math_plot"`:** Manim-style SVG coordinate plane drawing parametric curves (`curve`: `'sine' | 'parabola' | 'exp' | 'sigmoid'`, `formula`).
7. **`"three_orbit"`:** WebGL 3D rotating wireframe (`Three.js` via `/__editbro_runtime__/three/build/three.module.js`, with zero-dependency Canvas2D wireframe fallback) (`shape`: `'icosahedron' | 'torus'`).

## Scene HTML Contract

Any custom TSX-inspired / SVG / Three.js / Canvas HTML scene compatible with `frame_render.mjs` MUST define:

```js
window.VIDEO = { w: 1920, h: 1080, fps: 60, dur: 12.0, title: 'Scene Title' };
window.seek = (t) => { /* deterministic render at time t seconds (NO requestAnimationFrame) */ };
window.renderScoreWav = async () => { /* optional OfflineAudioContext WAV buffer for _score.wav */ };
```

## Supported Motion Archetypes

1. **Creator Kinetic Reel (9:16, 60fps)** — Kinetic 3D/gradient stage with `spring()` title reveals, word-synced highlight captions, and `'creator_trap'` / `'launch_synth'` score.
2. **Vox / Editorial Documentary (16:9)** — Warm paper texture (`#F5EFE6`), yellow marker SVG highlights, live bar/line chart callouts, and `'vox_chamber'` triangle chord score.
3. **3D Technical Explainer (`Three.js` / Optics Cutaway)** — Real WebGL camera orbit & isometric layer explosion served offline via `/__editbro_runtime__/three/build/three.module.js`, paired with `'optics_pulse'` score.
4. **Architecture / Real Estate / Automotive Showcase** — Smooth damped speed-ramped camera pans, frosted editorial badges, and `'luxury_rhodes'` stereo chords.
5. **Math / Geometry Proof (`Manim` / Canvas2D)** — Parametric curve trace (`seg(t, a, b)` + `easeOutExpo`), tangent callouts, and `'math_bells'` sine chimes.
6. **Product Launch / UI Motion** — Spring-damped UI device/card choreography with live cursor paths, SFX accents (`scripts/sfx_forge.py`), and separated stems via `scripts/audio_master.py`.

## Zero-Credit Editable Export

Passing `--timeline-out <path>` and `--stems-dir <dir>` emits full NLE layer metadata (`tracks.layers`, `params`, `stems`), ready for `scripts/export_project.py` (`/export-project`) to build `after_effects_build.jsx`, `timeline_premiere_resolve.xml`, `timeline.fcpxml`, `project_params.json`, and an offline `tweak.html` browser studio.
