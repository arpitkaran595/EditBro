# Third-Party Notices & Open-Source Dependencies

EditBro-authored scripts, schemas, workflows, and documentation are licensed under the **MIT License** ([LICENSE](LICENSE)).

EditBro does **not** bundle proprietary codecs, commercial fonts, copyrighted/non-redistributable stock tracks, or third-party reference videos. All bundled recordings inside `assets/sfx_cc0/` are verified **CC0 1.0 Universal (Public Domain)** real-world Freesound & Kenney takes (`assets/sfx_cc0/LICENSES.md`), and all synthesized assets from `scripts/sfx_forge.py` are original stereo DSP placed into the public domain (`CC0-1.0`).

When EditBro invokes external open-source software on your machine, each tool retains its own upstream license and terms:

- **FFmpeg / FFprobe** — LGPL v2.1+ / GPL (depending on build flags). Invoked via local system binary.
- **Python & uv** — PSF License / Apache-2.0 / MIT.
- **Pillow (PIL)** — Historical Permission Notice and Disclaimer (HPND) / MIT-CMU.
- **faster-whisper / CTranslate2 / OpenAI Whisper / whisper.cpp** — MIT License.
- **edge-tts** — LGPL-3.0 / **Piper TTS** — MIT / **Kokoro** — Apache-2.0 (model weights vary; verify commercial terms for specific voices).
- **Node.js** — MIT License.
- **Playwright** — Apache-2.0 License.
- **Remotion** — Remotion License (free for individuals and qualifying small teams; check https://www.remotion.dev/license for enterprise/team thresholds).
- **HyperFrames** — Check upstream HyperFrames package license and plan terms before commercial use.
- **Blender** — GNU GPL v3.0.
- **Forma (`wrong-nebula/forma` / `forma-3d`)** — GNU GPL v3.0-or-later. Invoked strictly via external standalone CLI/MCP (`scripts/forma_cad.py`).
- **OpenMontage (`openmontageinc/openmontage`)** — GNU AGPL v3.0. EditBro bundles **zero** files from OpenMontage; `scripts/extended_tools_bridge.py` only auto-detects a user's separately installed local copy.
- **OpenChatCut (`0xsline/OpenChatCut`)** — GNU AGPL v3.0 (external conversational NLE companion, zero files bundled).
- **Buttercut (`barefootford/buttercut`)** — PolyForm Noncommercial License 1.0.0 with Commercial Output permission (`Copyright 2025 TubeSalt LLC`; external FCPXML companion, zero files bundled).
- **OpenCut (`opencut-app/opencut`)**, **Monet (`Monet-AI-Editor/Monet`)**, & **video-use (`browser-use/video-use`)** — MIT License (external NLE/skill companions).
- **GitHub `explainer-video` Topic MIT Companions (`~/.editbro/companions/`):** `doorlessai/stickman-video-director` (MIT), `doorlessai/explainer-video` (MIT), `iart-ai/motion-skills` (MIT), & `cth9191/animate` (MIT) — installed externally via companion bridge, zero files bundled in EditBro.
- **flow-mcp (`GTAI-1/flow-mcp`)** — ISC License (external Google Flow MCP server installed locally in `~/.editbro/flow-mcp` via `scripts/setup_flow_mcp.py`; zero files bundled in EditBro).
- **elevenlabs-mcp (`elevenlabs/elevenlabs-mcp`)** — MIT License (official external ElevenLabs MCP server installed via `uvx` or isolated venv by `scripts/setup_elevenlabs_mcp.py`; zero files bundled in EditBro).
- **claude-video-effects (`Vibha-Ramprakash/claude-video-effects`)** — **PolyForm Noncommercial License 1.0.0** (Required Notice: `Copyright (c) 2026 Vibha Ramprakash`, strictly non-commercial / personal use unless licensed by `@vibha.in.progress`). EditBro does **not** bundle any files from `claude-video-effects`; `scripts/effects_bridge.py` optionally invokes the user's separately installed local copy via external subprocess.
- **anything2explainer (`Vincentwei1021/anything2explainer`) & video-talkcraft (`Vincentwei1021/video-talkcraft`)** — **PolyForm Noncommercial License 1.0.0** (Required Notice: `Copyright (c) 2026 Vincent Wei`, non-commercial toolkit license). EditBro bundles zero files from these repositories; `scripts/motion_suites_bridge.py` routes to locally installed user copies cleanly.
- **Manim Community Edition** — MIT License.
- **herk-edit-kit (`nateherkai/herk-edit-kit`) & claude-animated-shorts (`mromidev/claude-animated-shorts`)** — MIT License (note: example AIS brand materials inside upstream `herk-edit-kit` remain property of AI Automation Society).
- **line-art-animation (`JDhruv14/line-art-animation`) & gemini-mcp (`RLabs-Inc/gemini-mcp`)** — MIT License.
- **craft-anything (`storytold/craft-anything`)** — Dual-licensed `MIT OR Apache-2.0`.
- **harness2 (`google-research/harness2`) & FreeVideo (`FlashML-org/FreeVideo`)** — Apache-2.0 License.
- **take-one (`talsiach/take-one`)** — MIT License (Copyright 2026 Tal Siach); includes adapted music, audio-check, gate, and ink-wash modules from `anidoodle` (`Apache-2.0`) and timing guides from `ClaudeAnimationBase` (`MIT`).
- **copy-video-style (`jasonc00person/claude-copy-style`)** — MIT License (Copyright 2026 Jason Cooperson); bundled in `extensions/copy-video-style/` with full upstream MIT license for frame-by-frame reference style-card forensics (`style.mjs`) and original style proof rendering.
- **Companion MIT Motion, Audio & Writing Integrations (`doctor.py --install-companions`):** `alchaincyf/huashu-motion` (MIT), `rossark0/rossark-motion-skill` (MIT), `NiazMorshed2007/reanimate` (MIT), `shreyaskarnik/argo` (MIT), `vincentsch/explainroo` (MIT), `win4r/video-director` (MIT), `lottiefiles/motion-design-skill` (MIT), `xikhar/papercraft` (MIT), `Vincentwei1021/mg-styles-15` (MIT), `Leonxlnx/earshot` (MIT — zero-model sound engine installed isolated in `~/.editbro/venv`), `blader/humanizer` (MIT), `ayghri/i-have-adhd` (MIT), `coreyhaines31/marketingskills` (MIT), `greensock/gsap-skills` (MIT), `emilkowalski/skills` (MIT), `heygen-com/hyperframes` (Apache-2.0), `ChaiWithJai/davinci-resolve-claude-skills` (MIT), `vladmdgolam/agent-skills` (MIT), `monumentalsystems/atlas-agent-teams` (MIT), `affaan-m/everything-claude-code` (MIT), `louisedesadeleer/cut-video` (MIT), `daymade/claude-code-skills` (MIT), `sugarforever/01coder-agent-skills` (MIT), `alirezarezvani/claude-skills` (MIT), `digitalsamba/claude-code-video-toolkit` (MIT), `charlie947/motion-graphics-skills` (MIT), `benjitaylor/skills/stageshow` (MIT, Copyright 2026 Benji Taylor; see upstream `stageshow/NOTICE.md` regarding illustrative example artwork), `Panniantong/agent-reach` (MIT, isolated CLI runtime via `uv` / `~/.agent-reach/`), `Moh4696/cinematic-skill` (MIT, Copyright 2026 exploraX — `cinematic-film` skill + `skia-python` isolated in `~/.editbro/venv`), `elvarofficial/teardown` (MIT, Copyright 2026 elvarofficial), `Leonxlnx/cinetic` (MIT, Copyright 2026 Leonxlnx), `alchaincyf/huashu-art-motion` (MIT), `Tejashmakwana/motionmaxxing` (Apache-2.0), and `alexgreensh/anidoodle` (Apache-2.0, Copyright 2026 Alex Greenshpun).
- **AI4Bharat Hindi Voice Engines** — See [LICENSES/voices.md](LICENSES/voices.md) for model-card licenses and gating terms (`indic-parler-tts` Apache-2.0, `IndicF5` MIT + permission Terms of Use, `IndicXlit` MIT).
- **librosa** — ISC License.
- **React Three Rapier (`pmndrs/react-three-rapier`)** & **Rapier (`@dimforge/rapier3d-compat`)** — MIT / Apache-2.0.
- **FoleyCrafter (OpenMMLab)** — Apache-2.0 License.
- **yt-dlp** — Unlicense (optional URL downloader for `/watch`).
- **Companion MIT & Apache-2.0 Skill Inspirations:** `taoufik123-collab/claude-watch` (MIT), `bradautomates/claude-video` (MIT), `bangtutorial/bang-motion` (MIT), `CK42BB/vox-explainer-skill` (MIT), `Alisa0808/vox-director` (MIT), `alchaincyf/huashu-art-motion` (MIT), `cloveric/claude-drawing-skill` (MIT), `pandeymynk/hybrid-3d-explainer-shorts` (MIT), `patch-gg/pixelfx` (MIT), `Vincentwei1021/video-shotcraft` (Apache-2.0), and `JuneYaooo/rea-video` (`Apache-2.0 License`, NOTICE: Copyright 2026 JuneYaooo).

## Style Profiles & Trademarks

Built-in style presets (`styles/*`) encode **abstract aesthetic, pacing, typography-category, color-palette, and audio-mixing principles** inspired by popular genres and creators. They do **not** include copyrighted videos, creator likenesses, protected brand assets, or proprietary templates. You are responsible for ensuring that any fonts, stock footage, music, logos, or brand assets you supply to a project are properly licensed for your intended use.
