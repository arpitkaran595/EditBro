<div align="center">

<img src="docs/assets/editbro-logo.png" alt="EditBro Logo" width="88" height="88" style="border-radius: 18px;" />

# EditBro
### *by Arpit Ak · Co-Created with Shubham Sachdeva*

**One open-source, free-first AI video studio skill. From raw clip or plain script to 60fps motion graphics, edited Reels, Documentaries, Multi-Software Editable Projects (AE / Premiere / Resolve / FCP), Thumbnails, and Behance Case Studies.**

[![Version](https://img.shields.io/badge/version-3.3.0-C4943A?style=flat-square)](VERSION)
[![License: MIT](https://img.shields.io/badge/license-MIT-1A1A1A?style=flat-square)](LICENSE)
[![CI](https://github.com/arpitkaran595/EditBro/actions/workflows/ci.yml/badge.svg)](https://github.com/arpitkaran595/EditBro/actions/workflows/ci.yml)
[![Platforms](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-2563EB?style=flat-square)](#quick-install)
[![Free First](https://img.shields.io/badge/Cost-100%25%20Free--First%20Core-16A34A?style=flat-square)](#free-first-stack)

[Showcase Site](https://arpitkaran595.github.io/EditBro/) · [Watch 2m Launch Film](https://arpitkaran595.github.io/EditBro/#launch-film) · [Overview PDF](docs/EditBro_Overview.pdf) · [14 Style Packs](styles/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Credits](CREDITS.md)

</div>

---

## Watch the Official 2-Minute Launch Film (Built Inside EditBro)

<div align="center">

[![Watch EditBro Official 2-Minute Launch Explainer](docs/assets/editbro-launch-poster.jpg)](https://arpitkaran595.github.io/EditBro/#launch-film)

**[Play in Interactive Web Theater (with Chapters)](https://arpitkaran595.github.io/EditBro/#launch-film)** · **[Download Raw 1080p 60fps MP4 (`45.3 MB`)](docs/assets/editbro-launch-film.mp4)**

*Hinglish launch film built 100% inside EditBro itself — 2-line `doctor.py` setup, `/watch` 7-layer forensics, `/reel` laser director + MediaPipe cutouts, `688px` multi-script safe captions, 12 parametric motion presets + SaaS shape morphs & match cuts, Three.js WebGL & Blender 5.2 showcases, interactive HTML moodboard studio, Mixkit + CC0 SFX with 50 Hz NumPy vocal-ducked Mixkit `Tech House vibes` `-14.6 LUFS` broadcast mix, and collected `/export-project` NLE bundles.*

</div>

---

## Why EditBro Exists

Beginners waste weeks hunting dozens of disconnected editing skills, wrestling broken Linux-only bash scripts, and hitting hidden paid API walls. **EditBro** puts a senior creative editor, motion designer, sound supervisor, and packaging director into **one cross-platform, beginner-proof skill**—so anyone can create agency-grade videos right out of the box.

- **Works Everywhere:** Windows, macOS, and Linux. Antigravity, Claude Code, Codex, Cursor, Windsurf, Gemini CLI, and OpenCode.
- **100% Free-First Built-In Core (Zero Extra Skills Required):** Built around `FFmpeg` (with FFprobe-optional fallback), `faster-whisper` (with automatic Roman Hinglish support), free neural TTS (`edge-tts` + true offline Piper/OS speech fallback), copyright-safe CC0/procedural B-roll (`stock_media.py`), **30 bundled CC0 real-world SFX (`assets/sfx_cc0/`) + 12 procedural stereo DSP kits (`sfx_forge.py`)**, pure-NumPy beat/onset tracking (`beat_sync.py`), deterministic 60fps Playwright/Chromium `window.seek(t)` motion capture with `7` archetypes + **12 built-in parametric components** + **Three.js 3D (`three_studio.js`)** + **SVG line-art walkers (`line_art_bridge.js`)**, and **14 style packs**. Zero forced subscriptions.
- **Optional Power Extensions (Auto-Detected When Installed Separately):** Plug in specialized open-source tools whenever you want them (`doctor.py` detects them automatically): `talsiach/take-one` (MIT studio launch workflow, local Review Room, visual edge/text gates, and code music generator), `Vibha-Ramprakash/claude-video-effects` (56 behind-head VFX), `Manim`, `Forma` 3D CAD, `@react-three/rapier` physics, `pixelfx`, `video-shotcraft`, `Librosa`, `Blender`, `FreeVideo` (>=8 GB VRAM local video gen), and companion motion suites (`herk-edit-kit`, `claude-animated-shorts`, `anything2explainer`, `video-talkcraft`) via `extensions/` & `*_bridge.py`.
- **Pro Raw-Footage Director (`--director pro`):** Automatically plans & renders **text/graphics behind speaker** (`subject_matte.py` via `mediapipe`), **50/50 split screens**, push-in zooms, Anti-PPT dynamic cutaways across **12 built-in motion components** (`karaoke_captions`, `liquid_glass_follow`, `swiss_title_slam`, `creator_card_3d`, `stats_bento_dark`, `glass_music_card`, `before_after_slider`, `comment_to_dm`, `timeline_editor_ui`, `glass_lower_third`, `gradient_logo_draw`, `terminal_build_ui`), `9:16` `688px`/`Poppins Bold 77px`, `4:5` pill captions (`7` animation styles including `karaoke_box`), and interactive `storyboard_studio.html` moodboards before final encoding.
- **Zero-Command Natural Chat Activation:** Just describe what you want in plain Hindi, Hinglish, or English—no slash commands needed.
- **Editor-Grade Video Watcher & 7-Layer Forensics (`/watch`, `/rea-video`):** Native `scripts/watch_video.py` (scene-change frames, `0–10s` hook microscope, `cuts/min` pacing telemetry, offline `faster-whisper` transcript) + `scripts/analyze_reference.py` generating `VIDEO.md` 7-layer recipes (and delegating to `rea-video` when `--use-rea-video` is passed).
- **3D Studio Physics, Blender 5.x Cutaways & Music Video Planner (`/3d-short`, `/music-video`):** `engines/three_studio.js` (`stretchCurve`, `squishCurve`, `gravityJump`, `apartLayers`, `cubicBezierCamera`, 8 3D looks), `scripts/blender_outro.py` (unlit photo-hook + cyan X-ray scanner + procedural 3D outro), `scripts/music_video_prep.py` (beat & lyric cut planner), plus `--max-mb` (`< 20 MB`) mobile export in `reframe_safe.py`.
- **Self-Contained Per-Video Bundles (`/export-project`):** Collects footage, stems, SFX, fonts, native `.aep`/`.jsx`, linked Premiere/Resolve XML & FCPXML `<title>` layers, plus drag-and-drop `tweak.html` with direct browser MP4/WebM video download — **zero "Media Offline" links**.
- **Speaks Your Language:** Chat, script, and caption naturally in English, Hindi, Hinglish, or any language you speak.
- **Proactive Creative Partner:** Doesn't just drop an `.mp4` and disappear—automatically suggests thumbnails, `9:16` ↔ `16:9` reframes, safe-margin checks, YouTube chapters, and **Behance long-scroll PNG exports**.

---

## Quick Install

### Option A — Universal Skills CLI (Recommended)
```bash
npx skills add arpitkaran595/EditBro
```

### Option B — Clone & Auto-Register Across Your Local Agents
```bash
git clone https://github.com/arpitkaran595/EditBro.git
cd EditBro
python scripts/install_skill.py
python scripts/doctor.py --auto-install
```

> **Zero manual setup:** `doctor.py --auto-install` detects your OS, installs Python tools (`Pillow`, `numpy`, `faster-whisper`, `edge-tts`) into an isolated `~/.editbro/venv`, bootstraps `playwright-core` + `three` into `~/.editbro/motion-runtime/`, and caches offline fonts in `~/.editbro/fonts/`.  
> **Want the complete creative ecosystem in one shot?** Run `python scripts/doctor.py --full` (adds `librosa`, `manim`, `pixelfx`, `react-three-rapier`, Whisper `base` offline model, plus all permissive MIT/Apache companion skills into `~/.editbro/`). Add `--install-noncommercial` only for personal/non-commercial PolyForm/GPL companions (`claude-video-effects`, `anything2explainer`, `video-talkcraft`, `forma`).

---

## Commands Cheat Sheet

| Command | What EditBro Does |
| :--- | :--- |
| `/doctor` | Check OS, FFmpeg, GPU encoders, Whisper (`--prewarm-whisper`), TTS, Playwright motion runtime & auto-install |
| `/watch` | Dissect any local video or URL into scene-change frames, `0–10s` hook microscope, pacing metrics & offline transcript report |
| `/brand` | Build or import your persistent Brand Design System (`brand/design.json`) |
| `/edit` / `/reel` | Auto silence trim, Hinglish/multilingual word captions (`7` styles incl. `karaoke_box`), behind-subject cutouts, 12 motion components & `-14.5 LUFS` |
| `/script` / `/broll` | Free TTS (online + offline OS/Piper) -> CC0/procedural B-roll -> `7` archetypes + `12` parametric components (`--component`) -> `audio_master.py` |
| `/clone-style` / `/rea-video` | Reverse-engineer all 7 layers (`VIDEO.md` + optional `rea-video` CLI), cut cadence, color look & ethical story arc |
| `/3d-short` / `/music-video` | Forma parametric CAD (`forma_cad.py`), Rapier 3D physics (`rapier_studio.js`), Manim (`manim_render.py`), Blender 5.x + Librosa beat/lyric MV planner |
| `/doc` | Long-form YouTube documentaries (Vox, Dhruv Rathee, Nitish Rajput, Ali Abdaal) |
| `/brag` | Turn a codebase/website into a launch film |
| `/behance` | Convert project slides/frames into a **1400px Behance Long-Scroll PNG** + `1080x1350` carousel |
| `/reframe` | Convert `16:9 <-> 9:16 <-> 4:5 <-> 1:1` with salience tracking, safe margins & `--max-mb` (`<20MB`) cap |
| `/sound` | 12 procedural CC0 SFX (`sfx_forge.py`), beat detection (`beat_sync.py`), 3-track sidechain ducking & separated stems (`audio_master.py`) |
| `/thumbnail` | High-CTR `1280x720` YouTube Thumbnails & `1080x1920` Reel Covers |
| `/export-project` | Collected `00_OPEN_PROJECT/`..`05_Fonts/` bundle: native `.aep`/`.jsx`, linked XML/FCPXML text layers, CapCut/JianYing draft (`shotcraft_bridge.py`) & drag/download `tweak.html` |
| `/plugin` | Connect any extra third-party skill via shared JSON contracts |
| `/update` | Update EditBro safely without losing custom styles in `~/.editbro/styles/` |

---

## Live Sample Outputs (Generated by EditBro Scripts)

| Safe-Margin Verification (`9:16`) | High-CTR YouTube Thumbnail | Behance Case Study (`1400px`) |
| :---: | :---: | :---: |
| ![Safe Margin Guide](docs/assets/sample-safezone.png) | ![Sample Thumbnail](docs/assets/sample-thumbnail-yt.png) | ![Behance Case Study](docs/assets/sample-behance-preview.png) |

Also view the rendered demo reel at [docs/assets/sample-reel.mp4](docs/assets/sample-reel.mp4) and download the complete visual guide at [docs/EditBro_Overview.pdf](docs/EditBro_Overview.pdf).

---

## 14 Curated Style Packs (`styles/`)

- **Creator & Reels:** `hormozi-kinetic-pop`, `iman-luxury-noir`, `ali-educational-clean`, `podcast-multi-cam`, `hinglish-creator-tech`
- **Documentary & Explainers:** `vox-editorial-paper`, `dhruv-nitish-doc`, `zack-3d-explainer`, `manim-math-whiteboard`
- **Commercial, Real Estate & Brand:** `luxury-real-estate`, `saas-launch-cinema`, `cosmic-brand-spotlight`, `warm-paper-monograph`, `isometric-storybook`

Browse full technical specs in [styles/README.md](styles/README.md).

---

## Hindi voices

EditBro includes an isolated multi-engine Hindi voiceover adapter ([voice_engine.py](scripts/voice_engine.py)) + Devanagari narration preprocessor ([hindi_text_prep.py](scripts/hindi_text_prep.py)) outputting mono `48 kHz` WAV for the `-17 dB` ducking and loudness pipeline:

- **Fallback order:** `indic_parler` (`ai4bharat/indic-parler-tts`) -> `indicf5` (if installed) -> `edge-tts` -> offline OS/Piper fallback. Each engine uses its own isolated virtual environment (`~/.editbro/venvs/<engine>` or configured `--voices-dir`).
- **Install & smoke test:** Run `python scripts/doctor.py --voices` (reads `HF_TOKEN` from environment after accepting model card terms on Hugging Face; ~`3.505 GB` weights).
- **Pick or lock a voice:** Named Indic Parler-TTS Hindi speakers (`Rohit`, `Divya`, `Aman`, `Rani`) accept styles (`calm cinematic`, `energetic friend`, `warm explainer`). Save a default user preference with `python scripts/voice_engine.py --set-default-voice Rohit "calm cinematic"`, or generate speaker auditions via `python scripts/voice_audition.py --generate` and lock a project voice into `voices/launch_voice.json`.
- **Voice cloning from a clip:** Optional `ai4bharat/IndicF5` clones from a 3–10 second reference clip plus transcript (`--ref-audio` + `--ref-text`). **You must have explicit permission from the voice owner before cloning any voice.**
- **Licenses:** Full model-card licenses, commercial-use status, and unclear/restricted notes are documented in [LICENSES/voices.md](LICENSES/voices.md) (`Indic Parler-TTS` Apache-2.0, `IndicF5` MIT + Terms of Use; `edge-tts` online service / Piper per-voice / OS speech commercial terms marked `unclear`; `Voxtral TTS` excluded).

---

## Privacy, Safety & Responsible Use

- **Local-First, Zero Telemetry:** Your raw videos, transcripts, and API keys stay strictly on your machine ([SECURITY.md](SECURITY.md)).
- **Ethical Guardrails:** EditBro refuses watermark removal, piracy, non-consensual deepfakes, vulgarity, or deceptive content ([DISCLAIMER.md](DISCLAIMER.md)).
- **Clean Attribution:** Upstream skill authors and open-source tools are credited transparently in [CREDITS.md](CREDITS.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## Credits & Support

| Role | Creator | Links |
| :--- | :--- | :--- |
| **Lead Creator & Maintainer** | **Arpit Ak** | [Portfolio](https://arpitkaran595.github.io/arpit-portfolio/) · Instagram DM Help: [@i_am__arpittt](https://instagram.com/i_am__arpittt) · [Behance](https://www.behance.net/arpit-designs/projects) |
| **Co-Creator & QA Tester** | **Shubham Sachdeva** | [Behance Portfolio](https://www.behance.net/shubhamsachdeva6) |

Need help, hit a bug, or want a new style added? Reach out to **Arpit Ak** on Instagram (**[@i_am__arpittt](https://instagram.com/i_am__arpittt)**).
