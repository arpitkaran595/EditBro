# EditBro Addon — Viral Talking Head EDITS (v2.0)

> **Addon ID:** `viral-talking-head-edits` *(Merged with `sam-villaz-animations` via `scripts/viral_ugc_fusion.py`)*
> **Parent Skill:** `editbro`
> **Category:** Talking Head & UGC Edits (Instagram Reels / YouTube Shorts / TikTok / Testimonials)
> **Curated Reference Benchmark Profile:** `https://www.instagram.com/creativeedits.mov/` (37-video forensic frame-by-frame analysis)
> **Core Engines:** `engines/viral_talking_head_engine.js` + `scripts/camera_choreographer.py` + `extensions/sam-villaz-animations/scripts/auto_animate.py`
> **Unified Orchestrator:** `scripts/viral_ugc_fusion.py`
> **Self-Checking QA Gate:** `scripts/viral_talking_head_qa.py`

## Core Purpose
Deliver agency-grade viral talking-head edits out of the box inside **EditBro** — combining smooth After-Effects-grade animation physics, rotoscoped behind-subject typography, clean editorial polarity cutaways, tactile non-repeating SFX, an automated **script-vs-video self-checking QA loop**, and **mandatory layer-by-layer editable After Effects & Premiere Pro project files**.

---

## Activation (Zero-Command + Hybrid Reference Mode)
- **Standalone Mode (Raw talking-head clip only):** Automatically activates whenever the user asks for a clean/viral talking-head edit, Reels edit, or invokes `/viral-talking-head`. Picks the optimal archetype from `patterns.json` based on the speaker's lighting, framing, and script tone.
- **Hybrid Mode (Raw clip + User's own reference video):** Runs `scripts/analyze_reference.py --use-rea-video` on the user's reference, fuses its pacing/rhythm with `Viral Talking Head EDITS` craft laws (always crafting a clean, subtly tweaked **original variant** — never copy-pasting).

---

## Mandatory Step 0 — Live Reference Inspiration Gate (Anti-Generic / Anti-Premade Law)
**NEVER default to basic, generic, or stale premade templates.** Before planning ANY talking-head or UGC edit, EditBro MUST actively draw fresh visual inspiration from its **live curated reference sources** (in addition to our locally distilled 14 archetypes in `patterns.json`):
1. **`https://www.instagram.com/creativeedits.mov/`** — Check the creator's latest viral talking-head edits for fresh motion-graphics choreography, rotoscoped behind-head layouts, editorial cutaways, camera smoothness, and 14-SFX pacing.
2. **`https://makemoonshot.co/`** — Check the **Latest / Trending** tabs (`Trends`, `Popular AI`, `AI Edits`, `Behind the Person`, `Spatial AI`, `Desi`, `Real Estate`) to pull fresh zero-box typography, color-wall swaps, stacked split-screen B-roll, and spatial layout ideas.
3. Run `python scripts/reference_library.py --query "<video topic or niche>" --category talking-head` (or inspect live via browser/fetch when online) so every single edit feels current, fresh, and tailored to the user's footage — **always crafting a clean original variant and never copy-pasting**.

## Non-Negotiable Craft & Anti-Slop Laws
1. **Zero Static Tripod Shots (Virtual Multi-Cam Mandatory)**: Run `scripts/camera_choreographer.py` BEFORE `subject_matte.py` so every talking-head video gets beat-locked reframing (`1.00× ↔ 1.16× ↔ 1.26×`), organic handheld float, and 6-frame radial zoom-blur whips — with rotoscope masks 100% pixel-locked.
2. **Hard-Ban 2D Vector Clipart for Real-World Nouns**: NEVER draw fake polygonal gems, clipart icons, or mobile-game graphics for physical products/scenes. Use real macro crops of the speaker's footage, real vertical stock B-roll (`scripts/stock_media.py`), real brand product photography, or pure `@creativeedits.mov` paper/obsidian serif editorial typography (`renderEditorialPolarityCutaway`) bridged with a 6-frame editorial wipe bar.
3. **Strict Y-Zone Collision Guard & High-Contrast Captions**: Lock captions strictly to Lower-Safe (`68%–78%`) in crisp high-contrast `#FFFFFF` with clean optical shadow (never translucent gray/beige). Forbid UI toast/calendar cards from entering `y > 0.56` while captions are active.
4. **Narrative Audio Arc**: Include 1–2 dramatic BGM silence drops (`350–500ms`) on tension/punchline words + subtle riser-to-soft-impact on the emotional turn + non-repeating CC0 SFX via `planSfxCues()`.

## Exact Animation Physics & Smoothness Spec (`engines/viral_talking_head_engine.js`)
1. **Snappy AE Speed-Graph Easing (`EASING.expoOut`)**: `1 - 2^(-10t)` (≈ `cubic-bezier(0.16, 1, 0.3, 1)` — 0% in / 85% outgoing influence). Elements snap in within `180–260ms` and settle silk-smoothly. Never linear.
2. **Tactile Card/Pill Spring Pop (`EASING.springPop`)**: Subtle `4.5%` overshoot settling in `220–240ms` for floating UI pills, photo fans, and metric cards.
3. **Velocity-Coupled Motion Blur (`velocityBlurPx`)**: 2–3 frame directional blur proportional to `dx/dt` during fast entrances and camera punches; drops cleanly to `0px` on settle.
4. **Zero Fake / Cheap Visual Clutter**:
   - **NO** fake gradients or muddy neon washes.
   - **NO** fake/overblown glow around random UI or text.
   - **NO** flat Canva boxes or random decorative stickers.
   - Every element uses clean solid inks, hairline borders (`1–1.5px`), realistic soft drop shadows, or true neural rotoscoping depth (`subject_matte.mp4` / `silueta.onnx`).

---

## The 9 Talking-Head Archetypes (`patterns.json`)
### Baseline 4
1. **`raw-foley-authority`** — Zero BGM, razor dead-air cuts, hyper-tactile mechanical foley, crisp minimal typography.
2. **`velocity-tech-cut`** — Velocity-blur transitions, bold kinetic pops, clean native UI inserts, punchy whoosh/snap hits.
3. **`editorial-moody-luxe`** — Warm editorial grade, deep minimal sidechain-ducked underscore + dead-silence punchline drops, serif/sans hierarchy.
4. **`high-contrast-dark-head`** — Zero BGM, dark studio contrast, center-locked emphasis captions, punch-in reframing.

### Mined from `@creativeedits.mov` (37-Video Forensic Batch)
5. **`white-studio-kinetic`** — Bright off-white canvas (`#F7F7F8`), rotoscoped speaker in front of letter-staggered kinetic display type (`renderBehindSubjectType`), crisp dark setup micro-captions, floating native dark profile/DM cards, animated odometer counters (`renderOdometerMetricCard`), and cascading Reels card fan (`renderCascadingCardFan`).
6. **`editorial-podcast-polarity`** — Alternates warm podcast live-action with crisp off-white paper `#F7F6F2` serif cutaways (`renderEditorialPolarityCutaway` with progressive word dimming/highlighting), huge behind-head titles with solid underline accents, 3-panel archival frames with L-corner brackets, and vertical marquee walls.
7. **`dark-cinema-monumental`** — Dark studio talking head with giant bold display words physically behind the rotoscoped speaker and B-roll objects, crisp white horizontal wipe-bar transitions (`renderWhiteBarWipe`), and vector-bracketed 3-node horizontal steppers (`renderBracketedStepper`) synced word-by-word.
8. **`outdoor-foley-depth`** — Zero BGM, rapid-fire pitched bubble pops / shutter ticks / sub-thumps, walking speaker rotoscoped in front of monumental behind-head typography, plus a cascading diagonal tilted photo-card fan (`renderCascadingCardFan`) + clean white checklist toast cards.
9. **`creator-sfx-ui-sprint`** — High-retention talking head driven by the **14-SFX Grammar** (`woosh`, `anime shine`, `bubble`, `camera shutter`, `ui 1/2/3`, `hard flash`, `click`, `counting`, `riser`, `impacts`, `glass break`, `data`) mapped via `planSfxCues()` to EditBro's non-repeating CC0 kit (`assets/sfx_cc0/`), paired with odometer metric cards, ranked `01/02/03` rows, and interactive DM CTA pills.

### Mined from `makemoonshot.co` (11-Video Forensic Batch — Zero-Box Editorial Mastery)
10. **`moonshot-golden-hour-serif`** — Zero boxes/pills: warm gold editorial serif physically behind the rotoscoped head + matching clean serif captions.
11. **`moonshot-boldface-wall-split`** — Rotoscope solid brand-color wall replacement + giant scrolling outline marquee (`renderRotoscopeColorWallMarquee`) + 50/50 rounded-corner split-screen B-roll.
12. **`moonshot-blue-muse-editorial`** — 3-tier mixed-font stacked captions (`renderBlueMuseThreeTierCaption`: Accent Bold Caps / White Bold Caps / *Playfair Italic lowercase*).
13. **`moonshot-agent-outline-figure`** — Dual depth planes: behind-head keyword + giant edge-to-edge hollow-stroke outline numbers (`renderHollowOutlineGiantFigure`) with velocity blur-in.
14. **`moonshot-blackboard-tactile`** — Concentric thin editorial rings behind rotoscoped speaker (`renderConcentricEditorialRings`) + framed B-roll + warm paper highlighter takeaway.

*(All 14 archetypes fuse automatically with `extensions/sam-villaz-animations/` via `scripts/viral_ugc_fusion.py` with zero timeline collisions.)*

---

## Mandatory Self-Checking Script-vs-Video QA Loop (`scripts/viral_talking_head_qa.py`)
Before delivering ANY finished talking-head video to the user, EditBro MUST run:
```bash
python scripts/viral_talking_head_qa.py \
  --video "<project>/deliverables/final.mp4" \
  --timeline "<project>/work/timeline.json" \
  --script "<project>/work/script.txt" \
  --project-dir "<project>/deliverables/<Project>_EditBro_Project" \
  --out-dir "<project>/renders/qa"
```
- Inspects **script coverage (`>= 75%`)**, **0–2.5s hook motion**, **max static hold (`<= 4.2s`)**, **anti-slop oversaturation check**, **loudness (`-12.8` to `-14.5 LUFS`, `<= -0.8 dBTP`)**, **dead-air gaps (`<= 2` over 650ms)**, **SFX transient density**, and **editable AE + Premiere project bundle presence**.
- Generates a 20-frame `qa_contact_sheet.jpg` + `qa_report.json`.
- **Gate Rule**: If `score < 85` or `blockers > 0`, EditBro MUST automatically apply the listed fixes and re-verify before presenting the final video to the user.

---

## Mandatory Layer-by-Layer Editable AE & Premiere Project Delivery
Always run EditBro's `/export-project` pipeline (`python scripts/export_project.py --timeline ... --out-dir ... --build-aep`) so every finished talking-head edit ships with:
- **Adobe After Effects**: Native `.aep` + `After_Effects_Builder.jsx` (separate editable footage cuts, transform nulls, native editable Text Layers, adjustment layers, rotoscope Luma Track Mattes, and separated SFX/audio tracks).
- **Adobe Premiere Pro / DaVinci Resolve**: Linked multi-track `Premiere_DaVinci_Timeline.xml` (`V1–V3`, `A1–A3`).
