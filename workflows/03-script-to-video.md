# Workflow 03 — Script-Only to Full Motion Graphics Video (`/script`)

When the user has **NO raw video**—only an idea, topic, or script—build an original motion-graphics or explainer video from scratch using free local tools.

## Step 0: Live Reference & Prompt Hunt (Zero Generic AI Templates)
Before drawing a single frame, fetch real motion prompts, cut cadences, and camera ideas tailored to the user's topic from EditBro's 5 curated libraries (`promptmotion.org`, `refs.video`, `createmotion.io`, `youmind.com`, `motionvid.ai` — see `modules/reference-and-prompt-libraries.md`):
```bash
python scripts/reference_library.py --query "<topic or visual vibe>" --fetch
```
Adapt the discovered shot rhythm, camera moves, typography contrast, and creative hooks directly into Step 1—never default to flat template cards.

## Step 1: Storyboard & Choose Engine
1. Clarify (in 1 quick round if not stated): **Aspect ratio** (`9:16` / `16:9`), **Target duration** (`30s`, `60s`, `3min+`), **Language** (`en` / `hi` / `hinglish`), and **Style** (`vox-editorial-paper`, `dhruv-nitish-doc`, `zack-3d-explainer`, `saas-launch-cinema`, `manim-math-whiteboard`, `isometric-storybook`, etc.).
2. Write a tight beat-by-beat script (with **0–3s Hook**, clear beats every `2–4s`, and strong closing CTA/payoff).
3. Select render engine via `modules/motion-and-engines.md`:
   - **2D Kinetic / UI / Editorial / SaaS / Cards:** HTML+CSS+GSAP rendered deterministically frame-by-frame via Chrome/Playwright/Remotion/HyperFrames.
   - **Math / Equations / CS / Graphs:** Manim Community Edition.
   - **3D Cutaway / Diorama / Hardware:** Blender Python (`bpy`) or Three.js WebGL.

## Step 2: Generate Free Voiceover + Word Timestamps FIRST
*Rule: Never time final animations before voiceover timings exist!*
1. Generate clean studio or free TTS:
   - If the user has `ELEVENLABS_API_KEY` set (or connected `elevenlabs-mcp` via `python scripts/setup_elevenlabs_mcp.py`), `scripts/voice_engine.py` automatically uses their **free 10,000 credits/month ElevenLabs tier** first (always confirm estimated character count before generating!) and **automatically falls back** to free built-in TTS (`indic_parler -> indicf5 -> edge-tts -> offline`) as soon as monthly credits run out.
   - Or run free/offline TTS directly via `tts_free.py` (or accept user's recorded MP3/WAV):
   ```bash
   python scripts/tts_free.py --text-file "<project>/work/script.txt" --lang "<lang>" --out "<project>/assets/audio/voiceover.wav"
   ```
2. Transcribe/align for exact millisecond word timestamps (`tts_free.py` also outputs `<out>.words.json` automatically):
   ```bash
   python scripts/transcribe.py "<project>/assets/audio/voiceover.wav" --out "<project>/work/words.json" --lang "<lang>"
   ```

## Step 3: Acquire Copyright-Safe B-Roll & Build Visual Scenes
1. Fetch CC0/CC-BY B-roll (`Wikimedia Commons` zero-key, optional `PEXELS_API_KEY`) or generate offline style-matched procedural plates into `<project>/assets/broll/`:
   ```bash
   python scripts/stock_media.py --query "<topic>" --style "<style_id>" --out-dir "<project>/assets/broll" --type photo
   ```
   - **Optional AI Video / B-Roll via Google Flow MCP (`flow-mcp`, ISC):** If the `flow` MCP server is connected (or the user asks for bespoke AI video shots / Veo B-roll), call the `flow` MCP tools directly to generate and download clips into `<project>/assets/broll/` using the user's own Google AI subscription credits. If not yet set up on the user's machine, run `python scripts/setup_flow_mcp.py --browser <auto|edge|chrome|brave|chromium|/path/to/browser>` (clones & builds `GTAI-1/flow-mcp` into `~/.editbro/flow-mcp` and registers it globally in `~/.gemini/antigravity/mcp_config.json` for whichever Chromium browser the user prefers), then have the user run the one-time `npm run login` in that browser.
2. Write `<project>/work/storyboard.json` using EditBro's 7 built-in deterministic motion archetypes (`"type"`: `"hero"`, `"chart"`, `"quote_doc"`, `"code"`, `"browser_ui"`, `"math_plot"`, `"three_orbit"`), matching `brand/design.json` + `style.json` (never dead-hold > `max_hold_sec`, zero text overlap, safe margins respected).
2. Render deterministic 60fps `window.seek(t)` motion scenes, separated WAV stems, and editable timeline metadata via:
   ```bash
   python scripts/sfx_forge.py --out-dir "<project>/assets/sfx"
   python scripts/motion_render.py \
     --storyboard "<project>/work/storyboard.json" \
     --audio "<project>/assets/audio/voiceover.wav" \
     --words "<project>/work/words.json" \
     --sfx-dir "<project>/assets/sfx" \
     --stills "<project>/renders/motion_stills.png" \
     --out "<project>/renders/motion_base.mp4"
   ```
   *(Inspect `<project>/renders/motion_stills.png` first, then run full render adding `--timeline-out "<project>/work/timeline.json" --stems-dir "<project>/deliverables/stems"`.)*
3. Burn word-synced captions & grade via `scripts/edit_pipeline.py`, then inspect `renders/qa_sheet.jpg` (`modules/qa-and-visual-gates.md`) before final export.

## Step 4: Sound Pass, Captions & Final Master
1. Generate CC0 SFX (`scripts/sfx_forge.py`) and place risers, whooshes, pops, and UI clicks on exact beat frames (`workflows/08-sound-design.md`).
2. Duck optional BG music (`-18 dB` under speech), master to `-14.5 LUFS` (Reels/Shorts) or `-16 LUFS` (YouTube).
3. Render final MP4 and run A/V sync + loudness verification.

## Step 5: Proactive Next Steps
Offer **(1) Editable Project Files (`/export-project`: After Effects `.jsx`, Premiere/Resolve XML, FCPXML, `stems/` & offline `tweak.html`)**, **(2) Behance Case-Study Strip PNG**, **(3) Thumbnail / Cover Frame**, **(4) Repurposed Aspect Ratio** (`16:9` <-> `9:16`).
