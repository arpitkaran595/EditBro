# Craft Module — Motion Physics & Engine Selection

Pick the right rendering engine for the job—never force Blender for simple text or FFmpeg for 3D UI scenes.

## Free-First Engine Router

| Task Type | Tier 1 (Default Free Local) | Tier 2 (When Installed / Needed) |
| :--- | :--- | :--- |
| **Talking-head cuts, reframe, color grade, behind-head VFX, captions, audio mix** | `FFmpeg` + Python (`scripts/edit_pipeline.py`, `scripts/reframe_safe.py --mode face-track`, `scripts/effects_bridge.py` external `claude-video-effects` bridge) | Hardware `h264_nvenc` / `h264_videotoolbox` / `h264_qsv` / `h264_amf`, `davinci-resolve-*` (`ChaiWithJai`), `cut-video`, `subtitle-correction`, `video-comparer` |
| **2D Motion Graphics, UI Cards, Pixel Art VFX, Launch Films** | `engines/motion_core.js` + `engines/pixelfx_bridge.js` (`patch-gg/pixelfx`) + `engines/line_art_bridge.js` (`JDhruv14/line-art-animation`) + `scripts/frame_render.mjs` (`window.seek(t)` deterministic 60fps capture) | `Remotion`, `HyperFrames`, `take-one`, `huashu-motion`, `video-director`, `rossark-motion-skill`, `reanimate`, `motion-design`, `papercraft`, `mg-styles-15`, `gsap-*`, `emilkowalski/skills`, `argo-guide`, `explainroo`, `demo-video`, `video-toolkit`, `charlie947/motion-graphics-skills`, `stageshow`, `cinematic-film` (`Moh4696/cinematic-skill`), `teardown`, `cinetic`, `huashu-art-motion`, `motionmaxxing`, `anidoodle`, `video-shotcraft`, `herk-edit-kit`, `anything2explainer`, `video-talkcraft`, `claude-animated-shorts`, `FreeVideo` / `gemini-mcp` |
| **Math Equations, CS Algorithms, Animated Graphs** | `Manim` Community Edition (`scripts/manim_render.py`, `manim -qh`) | Deterministic Canvas2D + `engines/motion_core.js` |
| **3D CAD Modeling, Rigid-Body Physics, Product Orbits** | `Forma` CAD CLI (`scripts/forma_cad.py` -> `.glb`/`.stl`/`.svg`), `engines/rapier_studio.js` (`@react-three/rapier` / `@dimforge/rapier3d-compat`), `engines/three_studio.js` or `Blender` | `blender-mcp`, `cinema4d-mcp`, `blender-3d-workflow`, `blender-motion-state-inspection`, `threejs-perf-loading`, 2.5D CSS/Canvas Parallax |
| **Voiceover (No Mic)** | `Piper` / `Kokoro` (offline) or `edge-tts` (free neural) | Optional ElevenLabs / OpenAI TTS if user provides key |

## Mass-Appropriate Motion Rules
1. **Lightweight UI Cards / Badges / Pills:** Use crisp spring ease-out (`cubic-bezier(0.16, 1, 0.3, 1)`), subtle `2–5%` overshoot, `220ms–380ms` duration.
2. **Heavy Mechanical / 3D Architectural / Camera Pan:** Zero overshoot! Use smooth inertia (`cubic-bezier(0.25, 1, 0.5, 1)` or `cubic-bezier(0.4, 0, 0.2, 1)`).
3. **12fps Tactile Chop (Vox / Paper Style):** Step cutouts/stickers on 2s (`12fps`) while keeping camera drift smooth (`24/30/60fps`) for unmistakable handmade charm.
4. **Never Dead-Hold:** No frame stays visually frozen longer than `style.pacing.max_hold_sec` (typically `1.5s–3.5s`). Add micro-drift (`1.00 -> 1.04` scale), pointer cursor travel, highlighter sweeps, or card transitions.
5. **Depth Masking (Real Estate / Hero Style):** Place giant bold title typography *behind* a foreground cutout/subject layer (via alpha matte/mask) for instant editorial depth.

## Anti-PPT Director Laws (Mandatory)

1. **Zero Slide-Deck Cards:** Never stack kicker + 2-line body + 4 chips inside flat dark bordered rectangles across a video. Lead with ONE strong typographic statement (`<= 5` words) or interactive full-bleed UI/component stage.
2. **Continuous Motion & Camera Breathe:** Maintain slow depth drift, cursor movement, equalizer bounce, or SVG stroke growth across every shot (`1.5s–3.5s` max visual hold).
3. **Palette Polarity Shifts:** Alternate dark studio scenes cleanly with warm archival paper (`vox-editorial-paper`), Swiss red-grid paper (`swiss_title_slam`), frosted glass (`liquid_glass_follow`, `glass_music_card`), and daylight UI cards (`comment_to_dm`, `before_after_slider`).
4. **Scrapbook & Procedural Textures:** Use white sticker borders (`3–6px`) with soft shadows, washi-tape corners, halftone fills, or procedural noise/grid planes (inspired by `vox-director`, `bang-motion`, `huashu-art-motion`, and `claude-drawing`).

## 12 Built-In Parametric Motion Components (`engines/motion_components.js`)

Render standalone (`python scripts/motion_render.py --component <id> --out clip.mp4`) or weave into `storyboard.json` scenes or Pro Director cutaways:

| # | Component ID | Default Aspect | Visual Behavior & Interactive Details |
| :-: | :--- | :---: | :--- |
| 01 | `karaoke_captions` | `9:16` | Giant heavy white outlined uppercase words; active word rides a jumping yellow highlight box |
| 02 | `liquid_glass_follow` | `4:5` | Floating aurora blur behind frosted glass `Follow` pill -> finger press squish -> white `Following ✓` |
| 03 | `swiss_title_slam` | `4:5` | Off-white paper + thin red hairline grid, 3 giant words slamming down with shake + red wipe bar |
| 04 | `creator_card_3d` | `4:5` | Perspective 3D turning metallic creator card (`@handle` + followers) + diagonal light sheen |
| 05 | `stats_bento_dark` | `4:5` | 4-tile dark bento dashboard (`Views` + `Saves/Shares/Follows`), count-up telemetry & self-drawing spline |
| 06 | `glass_music_card` | `4:5` | Cover-color radial glow + rising frosted player, progress sweep, play->pause tap & bouncing EQ bars |
| 07 | `before_after_slider` | `4:5` | Monochrome `BEFORE` vs colorful `AFTER` website/edit split revealed via sweeping circle handle |
| 08 | `comment_to_dm` | `4:5` | Light IG comment bubble (`SEND IT`) -> curved SVG arrow draw -> blue DM bubble + link card |
| 09 | `timeline_editor_ui` | `4:5` | Dark NLE monitor + snapped `Hook` / `B-roll` / `Music` clips + scrubbing playhead shifting color |
| 10 | `glass_lower_third` | `16:9` | Blurred warm video backdrop + frosted glass slide-in nametag with avatar & typed title |
| 11 | `gradient_logo_draw` | `1:1` | Crisp stroke-drawn monogram initial (`A–Z`) filling with blue-to-violet gradient & bounce settle |
| 12 | `terminal_build_ui` | `4:5` | Dark/orange Claude Code terminal typing command -> spinner tasks -> green `✓ Done · output.mp4` |
