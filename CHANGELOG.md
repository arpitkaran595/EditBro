# Changelog

All notable changes to **EditBro** are documented in this file.

## [3.4.0] — 2026-12-17

### Added
- **6 Unified Capability Suites, Token-Efficiency Protocol & Low-Model-Proof Quality Floor (`modules/capability-suites.md`, `SKILL.md`):**
  - Consolidated all built-in engines and 40+ companion skills into 6 clean, non-overlapping Capability Suites (Talking-Head Short-Form, Launch/SaaS Motion, Documentary/3D/Code-Drawn, Reference Forensics, Voice/Audio, Multi-NLE Delivery) with zero feature loss, a `1+1` progressive-disclosure rule to minimize LLM token usage, and a mandatory 4-point pre-delivery quality floor that prevents low-level output even on smaller models.
- **Hindi Voiceover Engine & Audition Suite (`scripts/voice_engine.py`, `scripts/hindi_text_prep.py`, `scripts/voice_audition.py`, `LICENSES/voices.md`):**
  - Unified `synthesize(text, voice_id, style, out_wav)` registry (`indic_parler -> indicf5 -> edge-tts -> offline`) in isolated per-engine virtual environments, outputting mono `48 kHz` WAV for existing ducking & mastering.
  - Devanagari text preprocessing converting ASCII/Devanagari numerals to Hindi words, keeping English words intact (optional `IndicXlit` guard), splitting `<= 15`-word sentences with natural comma & stop pauses.
  - Named Hindi speaker audition generator (`Rohit`, `Divya`, `Aman`, `Rani` × `calm cinematic`, `energetic friend`, `warm explainer` -> `voices/audition.html`), project voice locking (`voices/launch_voice.json`), user-level default setting, and `doctor.py --voices` 5s smoke-test setup.
- **Zero-Token Autonomous Footage Classifier (`scripts/auto_classify_footage.py`) & Moonshot Short-Form Pro Style Pack (`styles/moonshot-shortform-pro/`):**
  - Added deterministic local raw-footage classification (`talking_head`, `screen_demo_or_saas`, `longform_documentary`, `broll_montage`) so even 3-word prompts auto-route to the right pro style pack.
  - Reverse-engineered 8 trending pro short-form editing archetypes (behind-speaker depth, golden-hour serif, video-through-text cutout, mixed-weight aura/swiss, liquid-glass pill, editorial paper index card, podcast sticker outline, spatial orbit & big figure) into pure abstract layout/typography/pacing tokens.
- **WhatsApp Companion Bot (`extensions/whatsapp-bot/`, `workflows/13-whatsapp-bot-companion.md`) & Context-Aware `sam-villaz-animations` (`extensions/sam-villaz-animations/`):**
  - Added local WhatsApp Companion Bot (`/whatsapp`) to send renders/moodboards, receive phone approvals, voice notes, 6-frame previews, and Google Drive backups.
  - Integrated automatic transcript-to-animation semantic selection and compositing (`scripts/auto_animate.py`) for giant stats, follower milestones, orbit lists, AI-tool rankings, and comment CTAs across English, Hindi, and Hinglish.
- **Live Reference & Prompt Library Router (`scripts/reference_library.py`, `modules/reference-and-prompt-libraries.md`, `SKILL.md`, `workflows/03` / `04` / `06`):**
  - Integrated direct lookup plans & `agent-reach` fetching for 5 curated motion/video prompt and shot-reference platforms (`promptmotion.org`, `refs.video`, `createmotion.io`, `youmind.com/en-US/prompts`, and `motionvid.ai`) so EditBro researches fresh motion craft before building edits or promos.
- **`take-one` Companion Integration (`scripts/take_one_bridge.py`, `workflows/06-launch-and-behance.md`):**
  - Integrated `talsiach/take-one` (MIT) into companion detection & provisioning (`--install-companions`), adding local frame-pinned Review Room (`--review-room`) and automated frame/edge/text/audio self-checks.
- **Expanded MIT Companion Ecosystem (`scripts/doctor.py`, `scripts/extended_tools_bridge.py`, `workflows/08-sound-design.md`, `workflows/10-external-plugins-and-updates.md`):**
  - Added unified discovery and `--install-companions` wiring for `huashu-motion`, `rossark-motion-skill`, `reanimate`, `argo`, `explainroo`, `video-director`, `motion-design-skill`, `papercraft`, `mg-styles-15` (sparse checkout), `earshot` (zero-model CLI in `~/.editbro/venv`), `humanizer`, `i-have-adhd`, and `marketingskills`.
  - Added curated Creative Marketplace packs (3D motion, Blender, Color Grading, Animation & Editing): `greensock/gsap-skills`, `emilkowalski/skills`, `heygen-com/hyperframes` (`Apache-2.0`), `ChaiWithJai/davinci-resolve-claude-skills`, `vladmdgolam/agent-skills`, `monumentalsystems/atlas-agent-teams` (`blender-3d-workflow`), `affaan-m/everything-claude-code` (`blender-motion-state-inspection`, `motion-advanced`, `motion-patterns`, `video-editing`), `louisedesadeleer/cut-video`, `daymade/claude-code-skills` (`video-comparer`), `sugarforever/01coder-agent-skills` (`subtitle-correction`), `alirezarezvani/claude-skills` (`demo-video`, `video-animatic`, `video-beat-board`, `video-conform`), `digitalsamba/claude-code-video-toolkit` (`video-toolkit`, `moviepy`, `video-design`), `charlie947/motion-graphics-skills` (15 launch-grade motion skills), `benjitaylor/skills/stageshow` (faux product UI & animated cursor walkthrough kit), `Panniantong/agent-reach` (zero-API-fee read-only web, YouTube, GitHub, Reddit, X & Bilibili CLI), and `Moh4696/cinematic-skill` (`cinematic-film`, MIT — Skia-in-Python narrated cinematic films & continuous-camera documentaries with `skia-python` isolated in `~/.editbro/venv`), `elvarofficial/teardown` (MIT — interactive 3D machine cutaway simulators), `Leonxlnx/cinetic` (MIT — Remotion 4 launch film director kit), `alchaincyf/huashu-art-motion` (MIT — artistic editorial motion graphics), `Tejashmakwana/motionmaxxing` (Apache-2.0 — seek-safe GSAP motion director with `look.py`/`lint.mjs` QA), and `alexgreensh/anidoodle` (Apache-2.0 — 32-style code-drawn 2D/3D films & explainers).
  - Fixed `sfx_forge.pick_variation()` legacy family alias mapping (`ui_click`, `ui_chime`, `digital_blip`, `sub_impact`, `shutter_snap`, `paper_slide`, `whoosh_soft`, `whoosh_whip`, `riser_tension`, `pop_bubble`) so custom timelines never silently collapse to a single fallback sound.

## [3.3.0] — 2026-12-07

### Added
- **Personalized Per-User Welcome & Context-Aware Update Demo Videos (`scripts/onboarding_demo.py`):**
  - Fresh installs suggest *"Show me what is EditBro"*, collect Name, Video Niche, Pain Point, and Language into `~/.editbro/profile.json`, and render a custom 60fps showcase calling the creator by name and solving their exact workflow.
  - Skill updates detect version bumps (`last_seen_version -> 3.3.0`), suggest *"Show me what's changed"* / *"What is this update for?"*, and render a personalized update demo applying new changelog features to their actual chat & editing context.
- **Zero-Setup CC0 Stereo Music Generator (`scripts/music_bed.py`):**
  - Synthesizes 4 vocal-friendly 48 kHz CC0 instrumental backing moods (`tech_house_groove`, `saas_synth_uplift`, `doc_pulse_warm`, `lofi_creator_chill`) offline + optional Wikimedia Commons audio fetch.
- **SaaS Motion Choreography & Anti-Manual Script Playbook (`engines/motion_core.js`, `modules/saas-explainer-and-scripts.md`):**
  - Added `zoomMatchCut`, `matchCutPortal`, `wordReveal`, and `microBreathe` helpers alongside `morphInset` and `morphPolygonPath`, plus complete packaging of `assets/sfx_cc0/` and one-command `doctor.py --full` companion provisioning.

## [3.2.0] — 2026-12-04

### Added
- **7-Layer Viral Breakdown (`/rea-video` Bridge + `VIDEO.md` Recipe, `scripts/analyze_reference.py`):**
  - Integrated structured 7-layer decomposition (`Audio`, `Cuts`, `Footage`, `Color`, `Text`, `Motion`, `Story/Narrative Arc`) writing a compact `VIDEO.md` recipe cleanly, plus automatic detection and `--use-rea-video` delegation to installed `rea-video` (`JuneYaooo/rea-video`, Apache-2.0).
- **Three.js Studio Physics & Cinematography Engine (`engines/three_studio.js`):**
  - Pure deterministic `t`-only physics helpers (`stretchCurve`, `squishCurve`, `gravityJump` under `9.81 m/s²`, `apartLayers`, `lockShake`), `cubicBezierCamera`, atmospheric dust motes, warm/cool jittered studio lighting, and 8 material/look presets (`lit`, `clay`, `paper`, `blueprint`, `toon`, `chrome`, `neon`, `voxel`).
- **Blender 5.x Hybrid 3D Short & Outro Generator (`/3d-short`, `scripts/blender_outro.py`):**
  - Clean Blender 5.x `--background --python-exit-code 1` script rendering Beat-1 unlit `ShaderNodeEmission` photo-hook + cyan `XRayScannerBar` (`--mode hook`) or an animated 3D chrome/gold emblem + nameplate CTA atop a procedural BlueprintGrid stage (`--mode outro`).
- **Beat & Lyric Music Video Workflow + Mobile Delivery Cap (`/music-video`, `scripts/music_video_prep.py`, `scripts/reframe_safe.py`):**
  - Added lyric-per-line + Whisper/beat shot planner (`mv_plan.json`, optional local `demucs` vocal stem isolation), `workflows/12-music-video-and-3d-shorts.md`, `--max-mb` (`< 20 MB`) mobile compression in `reframe_safe.py`, and phone-speaker `1–8 kHz` audio guidance in `modules/audio-and-foley-craft.md`.

## [3.1.0] — 2026-12-03

### Added
- **Editor-Grade Video Watcher (`/watch`, `scripts/watch_video.py`):**
  - Accepts local files or URLs (`yt-dlp` when available), samples scene-change keyframes cleanly (`select='gt(scene,...)'` with adaptive fallback), captures a dense **0–10s Hook Microscope** (`2 fps` contact sheet), computes pacing metrics (`cuts/min`, median/mean/min/max shot lengths, pacing profile), transcribes locally via fixed `faster-whisper` (`wave` + `numpy` PCM input + CPU fallback on missing CUDA DLLs), and emits structured `watch_report.md`.
- **12 Built-In Parametric Motion Components (`engines/motion_components.js`, `scripts/motion_render.py`):**
  - Added full deterministic `window.seek(t)` presets usable standalone (`--component <id> --aspect 4:5|9:16|16:9|1:1`) or automatically rotated inside Pro Director raw edits:
    1. `karaoke_captions` (bold white outlined caps + jumping yellow active word box)
    2. `liquid_glass_follow` (frosted liquid glass pill + tap squish to `Following ✓`)
    3. `swiss_title_slam` (off-white paper + thin red grid + heavy slam words + shake + wipe bar)
    4. `creator_card_3d` (3D metallic card turn + follower metric + specular sheen sweep)
    5. `stats_bento_dark` (4-tile dark bento grid + rolling counters + self-drawing trend curve)
    6. `glass_music_card` (blurred cover art aura + frosted music player + bouncing equalizer bars)
    7. `before_after_slider` (monochrome `BEFORE` vs colorful `AFTER` sweeping split handle)
    8. `comment_to_dm` (Instagram comment -> curved SVG arrow -> blue DM bubble & link preview)
    9. `timeline_editor_ui` (dark NLE preview monitor + snapped Hook/B-roll/Music tracks + playhead sweep)
    10. `glass_lower_third` (frosted glass slide-in speaker nametag with avatar & typed name)
    11. `gradient_logo_draw` (vector stroke-drawn initial + blue-violet gradient fill + spring settle)
    12. `terminal_build_ui` (Claude Code dark/orange terminal typing -> spinner tasks -> green `✓ Done`)
- **Anti-PPT Motion Director & `"karaoke_box"` Captions (`SKILL.md`, `modules/motion-and-engines.md`, `scripts/edit_pipeline.py`):**
  - Integrated Anti-PPT camera/contrast/pacing discipline, expanded Pro Director overlays to render genuine `motion_components.js` cutaways cleanly (`not preview`), added native `4:5` (`1080×1350`) render sizing, and added `karaoke_box` across `edit_pipeline.py` & `storyboard_studio.py`.

### Credits
- Added transparent MIT attributions in [CREDITS.md](CREDITS.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for `taoufik123-collab/claude-watch`, `bradautomates/claude-video`, `bangtutorial/bang-motion`, `CK42BB/vox-explainer-skill`, `Alisa0808/vox-director`, `alchaincyf/huashu-art-motion`, and `cloveric/claude-drawing-skill`.

## [3.0.0] — 2026-12-02

### Added
- **Pro Raw-Footage Director (`scripts/edit_pipeline.py`, `scripts/subject_matte.py`):**
  - Default `--director pro` mode plans and renders energetic edits every 2–3s: local CPU foreground person cutouts (`mediapipe` `ImageSegmenter` + `selfie_segmenter.tflite` or salience fallback) for **graphics behind the speaker (`behind_subject`)**, **50/50 split screens** (`top_bottom` / `left_right`), animated zoom punches (`1.14x`), floating HUD cards, and synced CC0 SFX cues.
- **Interactive Plan-First Visual Moodboard & Tweaker (`scripts/storyboard_studio.py`):**
  - `edit_pipeline.py --plan-only` outputs `renders/storyboard_studio.html` directly from keyframes & timeline layers.
  - Supports canvas mouse **drag-and-drop reposition**, **Start/End timeline bar resizing**, layer **add / duplicate / delete / front-back order**, **`Behind Character` toggle**, all **6 subtitle animation presets**, direct **browser MP4/WebM video download**, and `approved_moodboard.json` roundtrip lossless CLI apply (`--apply`).
- **Exact Guide Subtitle Geometry & 6 Animations (`scripts/edit_pipeline.py`, `modules/captions-and-typography.md`):**
  - **`9:16` Default:** `Poppins Bold 77px` positioned at `688px` from bottom (`109px` strip height, `90%` opacity).
  - **`4:5` & `1:1` Default:** Lower inner-safe `~14.8%` dark charcoal capsule pill with white ink & golden active word highlight.
  - **6 Built-In Subtitle Animations (`--sub-anim`):** `strip_banner_90`, `pill_capsule`, `pop_bounce`, `slide_up_fade`, `karaoke_fill`, `word_slam`, bundled with cached `.ttf` fonts via `doctor.py` + FFmpeg `:fontsdir`.
- **Self-Contained Per-Video Collected Project Bundle (`scripts/export_project.py`):**
  - Organizes `00_OPEN_PROJECT/` (`After_Effects_Builder.jsx`, 1-click `Build_AEP_Now.bat`, `--build-aep` headless `.aep`, relative-linked `Premiere_DaVinci_Timeline.xml`, `DaVinci_FinalCut_Timeline.fcpxml` with native editable `<title>` clips, interactive `tweak.html`), `01_Footage/` (raw + B-roll + `subject_matte.mp4`), `02_Audio_Stems/` (`stem_*` + `sfx/`), `03_Motion_Layers/`, `04_Subtitles/`, and `05_Fonts/` — zero *"Media Offline"* links and 100% live editable text subtitle + Track-Matted AE layers.

### Security & Cleanliness
- Scrubbed all internal/sample project names and unused showcase assets from the repository and history, keeping 100% generic open-source demos.

## [2.1.0] — 2026-12-02

### Added
- **Copyright-Safe B-Roll & Procedural Plate Generator (`scripts/stock_media.py`):**
  - Searches CC0/CC-BY photos on Wikimedia Commons (zero API key), optional Pexels API photos/videos (`PEXELS_API_KEY`), or synthesizes 100% offline style-matched procedural backdrop PNG/MP4 plates (`generate_procedural_broll`), saving clean attribution logs in `assets/broll/credits.json`.
- **7 Built-In Deterministic Motion Archetypes (`scripts/motion_render.py`):**
  - Expanded `storyboard.json` scenes with `"type"`: `"hero"`, `"chart"` (animated bar counters), `"quote_doc"` (marker highlighter sweep), `"code"` (terminal line-by-line reveal), `"browser_ui"` (3D perspective card + cursor path), `"math_plot"` (Manim-style parametric curve trace), and `"three_orbit"` (WebGL Three.js wireframe with automatic Canvas2D fallback), all exporting editable NLE layers into `timeline.json`.
- **True Offline Voiceover Fallback (`scripts/tts_free.py`):**
  - Retains neural `edge-tts` online while automatically falling back (or via `--offline`) to Piper CLI (`~/.editbro/voices/*.onnx`), Windows native `System.Speech.Synthesis`, macOS `say`, or Linux `espeak-ng`, with automatic proportional word timing generation.

### Improved
- **`scripts/_common.py` (`probe_media`, `find_browser_executable`):** Added pure `ffmpeg -i` stderr fallback parser when standalone `ffprobe` is missing (such as `imageio-ffmpeg`-only setups), plus Playwright-cached Chromium fallback lookup.
- **`scripts/doctor.py`:** Added non-interactive Linux `apt-get`/`dnf` FFmpeg attempt, Windows/macOS Node.js auto-install attempt, portable `playwright-core install chromium` fallback when no Chrome/Edge is present, and `--prewarm-whisper` (`base` model pre-cache).

## [2.0.0] — 2026-12-02

### Added
- **Deterministic 60 FPS Motion Engine (`engines/motion_core.js`, `scripts/frame_render.mjs`, `engines/README.md`):**
  - Cross-platform Playwright + Chromium `window.seek(t)` stepper with spring physics, word-synced highlight captions (`syncCaptions`), offline WebAudio procedural scoring (`buildScore`), `/__editbro_fonts__/` + `/__editbro_runtime__/` offline serving, and `--stills` QA contact sheets (with smooth headless Chrome fallback when Playwright is absent).
- **Multi-NLE Editable Project Exporter (`scripts/export_project.py`, `workflows/11-project-export.md` — `/export-project`):**
  - Generates native Adobe After Effects ExtendScript (`after_effects_build.jsx`), Premiere/DaVinci Resolve FCP7 XML (`timeline_premiere_resolve.xml`), Apple Final Cut Pro `timeline.fcpxml`, `project_params.json`, and an offline zero-credit browser tweaker (`tweak.html`) directly from `work/timeline.json`.
- **Pro Audio Engine (`scripts/audio_master.py`, `scripts/beat_sync.py`, expanded `scripts/sfx_forge.py`):**
  - Expanded procedural CC0 library from 8 to 12 WAV SFX (`sub_drop_deep`, `paper_slide`, `digital_blip`, `sparkle_chord`).
  - Pure-NumPy + FFmpeg beat onset & BPM detector (`beat_sync.py`).
  - 3-track VO + `sidechaincompress`-ducked Music + frame-locked SFX mastering with EBU R128 loudness & isolated WAV stems (`stems/`).
- **Fresh-Install Bootstrap & Hardware Encoder Probe (`scripts/doctor.py`, `scripts/_common.py`, `scripts/install_skill.py`):**
  - `doctor.py --auto-install` now provisions `~/.editbro/motion-runtime/` (`playwright-core` + `three`) and caches offline `.woff2` fonts in `~/.editbro/fonts/`, plus reports After Effects availability and verified hardware H.264 encoder (`find_hardware_h264_encoder` with safe VM dry-run probe).
  - `install_skill.py` and `package.json` updated to ship `engines/` alongside `scripts/`.

### Improved
- **`scripts/transcribe.py`:** Built-in zero-dependency `devanagari_to_roman()` + `--hinglish` flag for authentic Roman Hinglish captions.
- **`scripts/edit_pipeline.py`:** Added `--broll` overlay cues, `--jump-punch` retention framing, `sidechaincompress` music ducking, hardware H.264 selection, light-palette ASS caption contrast fix, and automatic `work/timeline.json` output.
- **`scripts/reframe_safe.py`:** Added Pillow+NumPy subject salience crop (`--mode face-track` default) for portrait/square reframes.
- **`scripts/analyze_reference.py`:** Added FFmpeg `signalstats` luma/saturation classification (`inferred_look_id`), detailed `cut_cadence` metrics, and contrast-safe auto-palette text colors.

## [1.0.0] — 2026-12-01

### Added
- **Master Studio Skill (`SKILL.md`):** Cross-platform progressive-disclosure router with `/doctor`, `/brand`, `/reel`, `/edit`, `/script`, `/clone-style`, `/doc`, `/brag`, `/behance`, `/reframe`, `/sound`, `/thumbnail`, `/plugin`, `/update`, and `/credits`.
- **14 Curated Style Packs (`styles/`):** Vox Editorial Paper, Dhruv & Nitish Documentary, Zack D. 3D Explainer, Luxury Real Estate, Hormozi Kinetic Pop, Iman Luxury Noir, Ali Educational Clean, Podcast Multi-Cam, Hinglish Creator Tech, Warm Paper Monograph, SaaS Launch Cinema, Cosmic Brand Spotlight, Isometric Storybook, and Manim Math & Whiteboard.
- **Cross-Platform Python Studio (`scripts/`):**
  - `doctor.py`: Isolated `~/.editbro/venv` auto-bootstrap (`Pillow`, `numpy`, `faster-whisper`, `edge-tts`) + FFmpeg/Browser/Blender/Whisper detection.
  - `init_project.py`: Brand Design System (`brand/design.json`) and clean workspace scaffolding.
  - `silence_cut.py`: Automatic FFmpeg `silencedetect` pause/dead-air trimmer with speech padding.
  - `transcribe.py` & `tts_free.py`: Free local Whisper word-level timing and neural voiceover generation.
  - `sfx_forge.py`: 8 original `CC0-1.0` procedural WAV sound effects.
  - `motion_render.py`: Free-first Storyboard-to-MP4 deterministic motion engine using headless Chrome/Edge + FFmpeg + CC0 SFX cues.
  - `edit_pipeline.py`: Automated ASS word-highlighted captions, FFmpeg color looks, music ducking, EBU R128 LUFS mastering, and QA contact sheet generator.
  - `analyze_reference.py`: Local reference video analyzer saving abstract style tokens into `~/.editbro/styles/`.
  - `reframe_safe.py`: `16:9 ↔ 9:16 ↔ 1:1 ↔ 4:5` smart crop / blur-pad + platform safe-margin QA overlays.
  - `behance_builder.py`: `1400px` Behance Long-Scroll Case Study PNG + `1080x1350` social carousel slides + share copy.
  - `thumbnail_gen.py`: High-CTR `1280x720` YouTube Thumbnails & `1080x1920` Reel Covers.
  - `install_skill.py`: Multi-agent installer & non-destructive updater preserving `~/.editbro/styles/`.
- **Documentation & Showcase:** Multi-page `docs/EditBro_Overview.pdf`, interactive GitHub Pages site (`docs/index.html`), `CREDITS.md`, `THIRD_PARTY_NOTICES.md`, `SECURITY.md`, `DISCLAIMER.md`, and cross-platform CI (`tests/test_editbro.py`).
