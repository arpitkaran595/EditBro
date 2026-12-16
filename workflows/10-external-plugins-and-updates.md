# Workflow 10 — External Skills, Plug-ins & GitHub Updates (`/plugin`, `/update`)

## Part A: Plugging In Extra Skills & Installed Companion Ecosystem (`/plugin`)
EditBro connects seamlessly with curated external skills (installed cleanly across `~/.agents/skills/` and `~/.editbro/external-skills/`):
- `watch` (`claude-watch`) & `claude-video` — deep frame + 0–10s hook microscope + pacing/transcript inspection (also built natively into EditBro via `scripts/watch_video.py`).
- `rea-video` (`JuneYaooo/rea-video`, Apache-2.0) — deep shot-level production forensics, stem isolation & `VIDEO.md` 7-layer decomposition (`~/.editbro/rea-video-venv` + invoked cleanly via `analyze_reference.py --use-rea-video`).
- `hybrid-3d-explainer-shorts` (`pandeymynk`, MIT) — Blender 5.x `9:16` photo-hook + cyan X-ray cutaway + 3D Subscribe outro patterns (`scripts/blender_outro.py`).
- `bang-motion` — Anti-PPT motion choreography, GSAP timing curves & multi-layer world-camera starters.
- `vox-explainer` & `vox-director` — editorial archival collage scripts, scrapbook cutouts & mixed-media pacing.
- `huashu-art-motion` & `claude-drawing` — narration-driven animation grammars and zero-model procedural painting/textures.
- `huashu-motion` (`alchaincyf/huashu-motion`, MIT) & `video-director` (`win4r/video-director`, MIT) — gated launch-film treatments, GSAP click-on-frame interactive studio, and critic review rubrics.
- `rossark-motion-skill` (MIT), `motion-design` (`lottiefiles/motion-design-skill`, MIT), `papercraft` (`xikhar/papercraft`, MIT), & `mg-styles-15` (MIT) — 60 fps SVG alive motion, Disney/UI easing rules, handcrafted cardstock dioramas, and 15 MG style harnesses.
- `reanimate` (`NiazMorshed2007/reanimate`, MIT) — frame-by-frame reference animation cloning and motion-faithful verification.
- `argo-guide` (`shreyaskarnik/argo`, MIT) & `explainroo` (`vincentsch/explainroo`, MIT) — Playwright-to-narrated-demo CLI and Kokoro/Whisper/Canvas explainer studio.
- `earshot` + `real-sound` (`Leonxlnx/earshot`, MIT) — zero-model code-synthesized SFX (`922` designs) and audio critique/measurement inside EditBro's isolated venv.
- `humanizer` (`blader/humanizer`, MIT), `i-have-adhd` (`ayghri/i-have-adhd`, MIT), & `marketingskills` (`coreyhaines31/marketingskills`, MIT) — clean natural launch copywriting, distraction-free concise output, and 53 go-to-market skills.
- `gsap-core`..`gsap-scrolltrigger` (`greensock/gsap-skills`, MIT), `choreograph`/`animate`/`animation-vocabulary` (`emilkowalski/skills`, MIT), & `hyperframes` (`heygen-com/hyperframes`, Apache-2.0) — official GSAP timelines, Emil Kowalski motion choreography & HTML-to-video skills.
- `davinci-resolve-color-grade-webcam`..`davinci-resolve-export-multi-platform` (`ChaiWithJai/davinci-resolve-claude-skills`, MIT) — DaVinci Resolve color grading, podcast audio cleanup, and multi-platform export workflows.
- `blender-mcp` / `cinema4d-mcp` (`vladmdgolam/agent-skills`, MIT), `blender-3d-workflow` (`monumentalsystems/atlas-agent-teams`, MIT), & `blender-motion-state-inspection` (`affaan-m/everything-claude-code`, MIT) — 3D scene control, motion state inspection, and shader performance.
- `cut-video` (`louisedesadeleer/cut-video`, MIT), `video-comparer` (`daymade/claude-code-skills`, MIT), `subtitle-correction` (`sugarforever/01coder-agent-skills`, MIT), `demo-video` / `video-animatic` / `video-beat-board` (`alirezarezvani/claude-skills`, MIT), & `video-toolkit` / `moviepy` (`digitalsamba/claude-code-video-toolkit`, MIT) — talking-head cutting, A/B frame comparison, caption proofreading & animatic planning.
- `charlie947/motion-graphics-skills` (MIT) — 15 launch-grade code motion skills (`apple-launch-film`, `title-sequence-3d`, `animated-chart`, `reference-to-motion`, `milestone-reveal`, `model-showdown`, `reel-export`).
- `stageshow` (`benjitaylor/skills/stageshow`, MIT) — faux product UI, animated cursor walkthroughs, phone/window frames, Dynamic Island & bento hero kits (`stageshow/kit` + `examples`).
- `cinematic-film` (`Moh4696/cinematic-skill`, MIT) — Skia-in-Python narrated cinematic films & continuous-camera evidence-wall / blueprint / studio / night documentaries with word-locked stamps, highlights, maps, and rolling counters.
- `teardown` (`elvarofficial/teardown`, MIT) — Interactive 3D machine/mechanism cutaway simulators with live telemetry gauges, exploded views, 60fps capture & procedural score.
- `cinetic` (`Leonxlnx/cinetic`, MIT) — Frontier-lab Remotion 4 / React launch film director kit with carried transitions, 3D camera, product UI & frame measurement.
- `huashu-art-motion` (`alchaincyf/huashu-art-motion`, MIT) — Artistic editorial motion-graphics direction and stylized visual composition skill.
- `motionmaxxing` (`Tejashmakwana/motionmaxxing`, Apache-2.0) — Seek-safe GSAP motion director trained on 53 frame-accurate pro recreations with scripted `look.py` & `lint.mjs` QA gates.
- `anidoodle` (`alexgreensh/anidoodle`, Apache-2.0) — Code-drawn 2D/3D stills, films, explainers & web animations in 32 visual styles with deterministic scores & narration.
- `agent-reach` (`Panniantong/agent-reach`, MIT) — zero-API-fee read-only internet & platform CLI (`agent-reach` via isolated `uv` env + `~/.agent-reach/tools/`) for YouTube subtitles/search, GitHub issues/repos, Bilibili, V2EX, web pages, and optional X/Reddit/XiaoHongShu.

If the user installs another specialized skill (for example: an anime shader skill, a custom voice model, a Three.js scene generator, or a Canva/Figma connector):
1. Read `extensions/EXTENSION_GUIDE.md`.
2. Pass `<project>/brand/design.json` + `<project>/work/style.json` to that external skill so it follows EditBro's colors, fonts, FPS, and safe margins.
3. Have it output assets into `<project>/assets/broll/` or `<project>/assets/audio/`.
4. Run EditBro's finish pass (`captions` + `sound` + `reframe` + `QA`) on the resulting timeline.

## Part B: Safe Updating Without Losing Custom Styles (`/update`)
User customizations live outside the EditBro repo in:
- `~/.editbro/styles/` (cloned & custom styles)
- `~/.editbro/default_brand/` (user's personal brand design system)
- `~/.editbro/extensions/` (custom wrappers)

To update EditBro cleanly to the latest GitHub release:
- **Via `skills` CLI:** `npx skills update editbro`
- **Via built-in script:**
  ```bash
  python scripts/install_skill.py --update
  ```
- **Then verify tools:**
  ```bash
  python scripts/doctor.py
  ```
- **Context-Aware Personalized Update Video:**
  Whenever `doctor.py` or `install_skill.py --update` reports `onboarding_state: "updated"`, immediately invite the user to ask: **"Show me what's changed"** or **"What is this update for?"**.
  When they ask:
  1. Read `~/.editbro/profile.json` + their current chat/editing context (recent videos, Reels, styles, or pain points you've already worked on together) + `CHANGELOG.md` delta.
  2. Render a personalized `"What's Changed For YOU"` demo video tailored to their name, niche, and actual editing use case:
     ```bash
     python scripts/onboarding_demo.py --mode update --context "<summary of user's ongoing edits>" --out "<project>/deliverables/editbro_update_for_you.mp4"
     ```
  Show them clearly how the newly added skills/tricks upgrade the exact videos they are making!
