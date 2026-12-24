# EditBro Unified Capability Suites (Zero-Bloat, Token-Efficient Router)

Instead of scanning 40+ overlapping skills, every EditBro task maps cleanly to **one of 6 Unified Capability Suites**. Every installed companion skill is preserved inside its suite—nothing is deleted, and only **1 primary entry point** is loaded per request.

---

## Suite 1 — Talking-Head & Viral Short-Form Suite
- **Trigger:** Raw talking-head clips, Reels, Shorts, podcasts, founder updates, vague prompts like *"isko next level edit kro"*.
- **Zero-Token Pre-Step:** Run `python scripts/auto_classify_footage.py <raw_video>` first.
- **Primary Built-In Engine:** `scripts/edit_pipeline.py --director pro` + `scripts/subject_matte.py` + `scripts/storyboard_studio.py`.
- **Signature Style Packs:** `styles/moonshot-shortform-pro/` (8 reverse-engineered short-form archetypes: behind-speaker depth, golden-hour serif, video-through-text cutout, mixed-weight aura/swiss, liquid-glass pill, editorial paper index card, podcast sticker outline, spatial orbit & big figure), `styles/viral-talking-head-edits/`, `styles/hormozi-kinetic-pop/`, `styles/hinglish-creator-tech/`.
- **Merged Companions (load only when specifically needed):** `sam-villaz-animations` (transcript-driven HTML overlays), `viral-talking-head-edits` (living pattern bank), `video-use` (`browser-use/video-use`, MIT), `claude-video-effects` (behind-head VFX), `video-talkcraft`, `cut-video`, `subtitle-correction`.

## Suite 2 — Launch Film, SaaS & Kinetic Motion Suite
- **Trigger:** Product launch videos, SaaS demos, kinetic typography, UI walkthroughs, bento dashboards, 60fps promos.
- **Primary Built-In Engine:** `scripts/frame_render.mjs` (`window.seek(t)` 60fps virtual clock) + `engines/motion_components.js` (12 built-in parametric components) + `styles/saas-launch-cinema/`.
- **Merged Companions (pick 1 style flavor, never load all):**
  - *Frontier-lab story & carried transitions:* `cinetic` (`Leonxlnx/cinetic`), `take-one` (`talsiach/take-one`).
  - *Frame-measured GSAP curves & strict visual QA:* `motionmaxxing` (`Tejashmakwana/motionmaxxing`), `gsap-skills`, `emilkowalski/skills`.
  - *Faux product UI & cursor walkthroughs:* `stageshow` (`benjitaylor/skills/stageshow`), `argo-guide`.
  - *Point-at-frame commercial films & launch presets:* `huashu-motion`, `video-director`, `motion-graphics-skills` (15 presets), `hyperframes`, `openmontage-creative-director` (optional external AGPL-3.0 companion, auto-detected if installed separately), plus locally-owned `motion-design-3d` (WebGL2 `gl3d.js` 3D UI-in-space + 12-subframe motion blur, auto-detected if installed locally).

## Suite 3 — Documentary, 3D & Code-Drawn Film Suite
- **Trigger:** History/science documentaries, Vox/Johnny Harris boards, 3D mechanisms, math proofs, hand-drawn/editorial art films.
- **Primary Built-In Engine:** `engines/three_studio.js` + `engines/line_art_bridge.js` + `scripts/blender_outro.py` + `styles/vox-editorial-paper/` / `styles/dhruv-nitish-doc/`.
- **Merged Companions (pick 1 by visual medium):**
  - *Continuous-camera Skia documentaries (maps, stamps, archives, counters):* `cinematic-film` (`Moh4696/cinematic-skill`).
  - *Interactive 3D machine/mechanism cutaways & telemetry:* `teardown` (`elvarofficial/teardown`).
  - *32-style code-drawn 2D/3D illustrations & explainers:* `anidoodle` (`alexgreensh/anidoodle`), `explainer-video` (`doorlessai/explainer-video`, MIT — 100+ viral YouTube 3D & animation channel styles like Vox/Kurzgesagt/Fern/3Blue1Brown in pure Three.js & Canvas), `stickman-video-director` (`doorlessai/stickman-video-director`, MIT — 20+ faceless animated stickman styles), `motion-skills` (`iart-ai/motion-skills`, MIT — 56 motion/data-viz/explainer skills), `animate` (`cth9191/animate`, MIT — procedural single-file Canvas animation), `papercraft`, plus locally-owned `master-animated-shorts` (vertical animated drama shorts in Remotion, auto-detected if installed locally).
  - *Gallery editorial & 15 quick motion templates:* `huashu-art-motion`, `mg-styles-15`, `rossark-motion-skill`.
  - *Math / CAD / Physics:* `manim`, `forma`, `rapier`, `pixelfx`, `blender-mcp`.
  - *AI Video & Bespoke B-Roll Generation (Google Flow MCP):* `flow-mcp` (`GTAI-1/flow-mcp`, ISC) — 1-command setup via `python scripts/setup_flow_mcp.py` so EditBro can generate Veo/Imagen video clips directly into `<project>/assets/broll/` using the user's own Google AI credits (zero pay-per-use API).

## Suite 4 — Reference Forensics & Prompt Research Suite
- **Trigger:** *"Clone this style"*, *"analyze this reel"*, *"find non-generic motion references"*.
- **Primary Built-In Engine:** `scripts/watch_video.py` + `scripts/analyze_reference.py` (`VIDEO.md` 7-layer abstract tokens — never copies footage) + `scripts/reference_library.py` (5 curated libraries: `promptmotion.org`, `refs.video`, `createmotion.io`, `youmind.com`, `motionvid.ai`).
- **Merged Companions:** `copy-video-style` (`extensions/copy-video-style/`, MIT — paste any video, 12 fps signature-move forensics, one-page `style-card.md` + original example render), `rea-video` (deep 7-layer decomposition), `reanimate` (frame-by-frame motion proof), `agent-reach` (web/social reader), `video-comparer`.

## Suite 5 — Voice, Hindi TTS, Sound & Broadcast Audio Suite
- **Trigger:** Hindi/English voiceovers, voice auditions, sound design, music generation, speech ducking, LUFS mastering.
- **Primary Built-In Engine:** `scripts/voice_engine.py` (`elevenlabs [free 10k/mo if key set] -> indic_parler -> indicf5 -> edge-tts -> offline`), `scripts/hindi_text_prep.py`, `scripts/music_bed.py`, `assets/sfx_cc0/` + `scripts/sfx_forge.py`, `scripts/beat_sync.py`, `scripts/audio_master.py` (`-17 dB` ducking, `-14.5 LUFS`, 4 WAV stems).
- **Merged Companions:** `elevenlabs-mcp` (`elevenlabs/elevenlabs-mcp` MIT — 1-command setup via `python scripts/setup_elevenlabs_mcp.py`; uses free 10k chars/mo tier and falls back automatically to free local/Edge TTS when exhausted), `earshot` (`Leonxlnx/earshot` MIT — 922 CPU-only procedural SFX, `https://leonxlnx.github.io/earshot-site/` interactive catalog, `real-sound` film audio suite & MCP server), `librosa` (advanced beat/onset tracking).

## Suite 6 — Multi-NLE Zero-Lock-In Delivery & Packaging Suite
- **Trigger:** Editable project exports, aspect reframing, thumbnails, Behance case studies, WhatsApp delivery.
- **Primary Built-In Engine:** `scripts/export_project.py` (AE `.jsx`, Premiere/Resolve XML, FCPXML, CapCut draft, `tweak.html`), `scripts/reframe_safe.py` (`--max-mb`), `scripts/thumbnail_gen.py`, `scripts/behance_builder.py`.
- **Merged Companions:** `video-shotcraft` (`Vincentwei1021/video-shotcraft` — 124 shot recipe cards, 150 motion previews, Motion Workbench, `render-stills-fast.mjs`, beat sync & JianYing/CapCut export via `scripts/shotcraft_bridge.py`), `opencut` (`opencut-app/opencut`, MIT open-source CapCut web NLE companion), `Monet` (`Monet-AI-Editor/Monet`, MIT terminal-native AI NLE/MCP companion), `OpenChatCut` (optional external AGPL-3.0 NLE), `buttercut` (optional external PolyForm Noncommercial FCPXML companion), `davinci-resolve-skills`.

---

## Strict Token-Efficiency Protocol (Mandatory)
1. **Progressive Disclosure (1+1 Rule):** Read `SKILL.md`, pick **1 Suite** above, and load at most **1 workflow + 1 style pack**. Never read multiple overlapping companion `SKILL.md` files in the same turn.
2. **Scripts Over LLM Loops:** Offload media probing, footage classification (`auto_classify_footage.py`), silence cutting, Whisper alignment, and QA checks to Python/Node scripts (`0` LLM tokens).
3. **One Stills Gate, One Final Render:** Always verify a single contact sheet (`--stills` or `--probe`) before committing to a full 60fps encode—never re-render full videos blindly.
4. **Compact JSON Contracts:** Keep intermediate plans (`director_plan.json`, `vo_timing.json`) concise; never dump raw base64 or full transcripts into chat.

## Low-Model-Proof Quality Floor (Mandatory Even on Fast/Small LLMs)
- **Use deterministic scripts & style JSONs:** Always run `scripts/auto_classify_footage.py`, `scripts/edit_pipeline.py --director pro`, `scripts/audio_master.py`, and load `styles/<pack>/style.json` rather than inventing raw filtergraphs or generic dark-card layouts.
- **4-Point Gate before delivery:** (1) Visual beat/motion change every `1.8–3.5s`, (2) Audio ducked (`-17 dB`) and mastered (`-14.5` to `-16 LUFS`) verified via `volumedetect`, (3) 1 stills QA sheet (`--stills`) checked for clipped text or safe-zone bleeds, (4) `raw/` untouched.
