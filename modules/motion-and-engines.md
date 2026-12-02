# Craft Module — Motion Physics & Engine Selection

Pick the right rendering engine for the job—never force Blender for simple text or FFmpeg for 3D UI scenes.

## Free-First Engine Router

| Task Type | Tier 1 (Default Free Local) | Tier 2 (When Installed / Needed) |
| :--- | :--- | :--- |
| **Talking-head cuts, reframe, color grade, ASS captions, audio mix** | `FFmpeg` + Python (`scripts/edit_pipeline.py`, `scripts/reframe_safe.py --mode face-track`) | Hardware `h264_nvenc` / `h264_videotoolbox` / `h264_qsv` / `h264_amf` (`find_hardware_h264_encoder`) |
| **2D Motion Graphics, UI Cards, Infographics, Launch Films, Behance** | `engines/motion_core.js` + `scripts/frame_render.mjs` (`window.seek(t)` deterministic 60fps Chromium capture, `--stills` QA, `--timeline-out`) | `Remotion` (`remotion` CLI) or `HyperFrames` |
| **Math Equations, CS Algorithms, Animated Graphs** | `Manim` Community Edition (`manim -pqh`) | Deterministic Canvas2D + `engines/motion_core.js` |
| **3D Cutaways, Isometric Dioramas, Product Orbits** | `Blender` (`blender -b -P script.py`) or offline `Three.js` via `/__editbro_runtime__/three/` | 2.5D CSS/Canvas Parallax |
| **Voiceover (No Mic)** | `Piper` / `Kokoro` (offline) or `edge-tts` (free neural) | Optional ElevenLabs / OpenAI TTS if user provides key |

## Mass-Appropriate Motion Rules
1. **Lightweight UI Cards / Badges / Pills:** Use crisp spring ease-out (`cubic-bezier(0.16, 1, 0.3, 1)`), subtle `2–5%` overshoot, `220ms–380ms` duration.
2. **Heavy Mechanical / 3D Architectural / Camera Pan:** Zero overshoot! Use smooth inertia (`cubic-bezier(0.25, 1, 0.5, 1)` or `cubic-bezier(0.4, 0, 0.2, 1)`).
3. **12fps Tactile Chop (Vox / Paper Style):** Step cutouts/stickers on 2s (`12fps`) while keeping camera drift smooth (`24/30/60fps`) for unmistakable handmade charm.
4. **Never Dead-Hold:** No frame stays visually frozen longer than `style.pacing.max_hold_sec` (typically `1.5s–3.5s`). Add micro-drift (`1.00 -> 1.04` scale), pointer cursor travel, highlighter sweeps, or card transitions.
5. **Depth Masking (Real Estate / Hero Style):** Place giant bold title typography *behind* a foreground cutout/subject layer (via alpha matte/mask) for instant editorial depth.
