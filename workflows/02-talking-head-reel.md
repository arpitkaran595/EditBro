# Workflow 02 — Talking-Head & UGC Video, Reels, Shorts & Testimonials (`/reel`, `/edit`, `/viral-talking-head`, `/ugc`)

Turn raw camera/phone talking-head or UGC footage into a maximum-impact viral edit using EditBro's unified **Viral Talking Head EDITS + Sam Villaz Animations Fusion** (`scripts/viral_ugc_fusion.py`).

### One-Command Unified Fusion (Recommended Default for Talking Head & UGC)
```bash
# 1) Plan + moodboard + Sam Villaz semantic selection report (approval gate)
python scripts/viral_ugc_fusion.py --input "<project>/raw/<video>" --project "<project>" --plan-only
# 2) Full fused render + conflict-free Sam Villaz overlays + AE/Premiere export + QA gate
python scripts/viral_ugc_fusion.py --input "<project>/raw/<video>" --project "<project>"
```
*(Pass `--hinglish` for Roman Hinglish captions. Automatically fuses virtual multi-cam choreography, neural rotoscoped behind-head typography, motion-bridged polarity cutaways, real macro product showcases, AND fact-checked Sam Villaz `numero`/`perfil`/`orbita`/`ranking`/`comentarios` overlays with zero timeline collisions.)*

## Step 0: Mandatory Live Reference Check (Zero Generic / Premade Templates)
Before designing any talking-head or UGC shot plan, ALWAYS check fresh real-world references instead of falling back to basic premade templates:
- **`https://www.instagram.com/creativeedits.mov/`** — Latest viral talking-head motion graphics, rotoscope depth, smooth easing & 14-SFX rhythm.
- **`https://makemoonshot.co/`** — Latest **`Trends` / `Popular AI` / `AI Edits` / `Behind the Person` / `Spatial AI` / `Desi`** showcase videos for zero-box editorial typography, rotoscope color-wall swaps, and 50/50 split-screen B-roll.
- **`https://damnedits.com/`** — Visual Before/After short-form looks showcase (*visual reference only — never copy footage or install external skill*): rotoscoped poster background swaps (`poster`), tilted warm-paper speaker PiP (`notebook`), fluted-glass orbital arcs (`orbit`), metallic slate node diagrams (`slate`), feathered 50/50 split-screens, sticker-outline polarity flips (`spotlight`), and velvet/golden-orb cutaways (`velvet`).
- Run `python scripts/reference_library.py --query "<topic/niche>" --category talking-head` (or inspect live) and blend fresh ideas into an **original, subtly tweaked variant** tailored to the user's exact script and lighting.

## Step 1: Preflight, Auto-Classify & Project Init
1. Verify tools via `python scripts/doctor.py` (`edit_pipeline.py` also auto-bootstraps fonts, Playwright motion-runtime, and `selfie_segmenter.tflite` on first run).
2. **HARD ANTI-IMPROVISATION LAW (Mandatory on Every System & Model):** **NEVER write ad-hoc custom Python/Pillow/FFmpeg scripts that slap plain subtitles and static white/text boxes onto raw talking-head footage!** Always run `scripts/silence_cut.py` -> `scripts/transcribe.py` -> `scripts/edit_pipeline.py --director pro --style moonshot-shortform-pro`, which automatically runs `scripts/talking_head_compositor.mjs` (`viral_talking_head_engine.js` browser motion with `expoOut` per-letter stagger, velocity blur, wall-luminance auto-contrast, MediaPipe head-crown Y-anchoring, spring insight cards, and full-screen editorial polarity cutaways).
3. If the user gave raw footage with a short/vague prompt (e.g. *"isko next level edit kro"* or *"viral talking head edit banao"*), run `python scripts/auto_classify_footage.py "<raw_video>"` (zero LLM tokens) and **default vertical talking-head Reels to `styles/moonshot-shortform-pro/` or `styles/viral-talking-head-edits/`** (`extensions/viral-talking-head-edits/ADDON.md` & `patterns.json` — 9 archetypes including the 5 `@creativeedits.mov` styles: `white-studio-kinetic`, `editorial-podcast-polarity`, `dark-cinema-monumental`, `outdoor-foley-depth`, `creator-sfx-ui-sprint`).
   - **Strict Craft Laws**: Always craft a subtly tweaked **original variant** (never copy-paste). **Zero fake gradients, zero fake glow, zero flat Canva boxes, zero random decorative clutter.** Use `engines/viral_talking_head_engine.js` (`EASING.expoOut`, `EASING.springPop`, `velocityBlurPx`, `planSfxCues`) for smooth AE-grade motion and non-repeating CC0 SFX.
   - If the user ALSO provides a reference video, run `scripts/analyze_reference.py --use-rea-video` on it and fuse its pacing/rhythm with `Viral Talking Head EDITS` craft laws.
3. Scaffold project (`scripts/init_project.py`) and copy/reference raw footage in `raw/` (NEVER overwrite `raw/`).
4. Load the selected `styles/<style_id>/style.json` (or prompt user with 3 best-matching presets if they didn't specify one). Optionally query `python scripts/reference_library.py --query "<reel topic or hook>" --category short-form-video-hooks --fetch` for fresh hook, B-roll, and cutaway pacing ideas (`modules/reference-and-prompt-libraries.md`) instead of repetitive stock edits.

## Step 2: Inspect Footage, Trim Dead Air & Transcribe
1. Probe metadata + contact sheet:
   ```bash
   python scripts/analyze_reference.py "<raw_video>" --out-dir "<project>/work" --summary-only
   ```
   Visually inspect `<project>/work/contact_sheet.jpg` to check:
   - Subject face position (keep captions & overlays away from eyes/mouth!)
   - Lighting/exposure (dark, flat, warm, cool)
   - Framing orientation (portrait `9:16` vs landscape `16:9`)
2. Automatically trim pauses/dead air (`>400ms`) into `<project>/work/trimmed.mp4` before transcribing:
   ```bash
   python scripts/silence_cut.py --input "<raw_video>" --out "<project>/work/trimmed.mp4"
   ```
3. Generate word-level timestamps locally on the tight cut (pass `--hinglish` to convert Devanagari Hindi speech automatically into Roman Hinglish captions):
   ```bash
   python scripts/transcribe.py "<project>/work/trimmed.mp4" --out "<project>/work/words.json" --lang auto --hinglish
   ```
4. Optionally subject-track `16:9` -> `9:16` talking-head clips using salience detection (`--mode face-track` default in `scripts/reframe_safe.py`).

## Step 3: Director Plan + Interactive Visual Moodboard Gate (`storyboard_studio.html`)
1. Identify retakes, filler silences (`>350ms`), and weak openings.
2. Ensure **Hook Rule (`0s–3s`)**: Start immediately on the strongest statement or punchy visual/caption hook—zero dead air unless requested.
3. Generate the Pro Director Plan first (`--plan-only`), which builds `director_plan.json` (character-behind typography `behind_subject`, 50/50 split screens, push-in zoom punches, floating B-roll cards, 12 CC0 SFX cues, and aspect-exact subtitles: `688px`/`109px` `Poppins Bold 77px` on `9:16` or lower capsule pill on `4:5`/`1:1`) plus an interactive visual studio:
   ```bash
   python scripts/edit_pipeline.py \
     --input "<project>/work/trimmed.mp4" \
     --words "<project>/work/words.json" \
     --style "<style_id>" \
     --project "<project>" \
     --director pro \
     --plan-only
   ```
4. Hand `<project>/renders/storyboard_studio.html` to the user so they can visually inspect keyframes, **drag-and-drop reposition/resize elements, toggle Behind Character depth, customize 6 subtitle animations, edit Start/End bar timings, delete/add layers, download an instant preview video in browser, or save `approved_moodboard.json`**.

## Step 4: Match User Moodboard & Render Final Master
1. Render matching the user's approved moodboard 1:1 (or run default `pro` director if they clicked approve right away):
   ```bash
   python scripts/storyboard_studio.py \
     --timeline "<project>/work/timeline.json" \
     --apply "<project>/work/approved_moodboard.json" \
     --out "<project>/deliverables/final.mp4"
   ```
   *(Or invoke `edit_pipeline.py --director pro --preview` directly for a fast 720p preview; omit `--preview` or pass `--sub-anim <preset>` as needed.)*
2. Inspect `renders/qa_sheet.jpg` + safe-margin guide (`reframe_safe.py --guide-overlay`), then verify audio loudness (`-14.5 LUFS` social / `-16 LUFS` YouTube, `-1.5 dBTP`).

## Step 4b (Automatic, Optional): Context-Aware Motion Graphics (`extensions/sam-villaz-animations`)
Decide this yourself — the user never has to ask by template name. If the narration contains stats/percentages, follower milestones, a spoken list of 3–5 benefits/uses, AI tools (ChatGPT/Claude/Gemini/Perplexity/Copilot/Anthropic) or a "comment below / batao" CTA, add the matching Banco Sam Villaz animations:
```bash
# 1) plan + report only (approval gate) — reads the narration, never invents facts
python extensions/sam-villaz-animations/scripts/auto_animate.py "<project>/deliverables/final.mp4" --project "<project>" --subtitles off --plan-only --json
# 2) review <project>/work/sam_villaz/selection_report.md, then render the final
python extensions/sam-villaz-animations/scripts/auto_animate.py "<project>/deliverables/final.mp4" --project "<project>" --subtitles off --json
```
- Output: `<project>/deliverables/final_animated.mp4` + `renders/sam_villaz/*_contact_sheet.jpg` (show it to the user).
- Use `--subtitles on` (thin word-by-word Sam Villaz subtitles) instead **only** when EditBro captions were not burned in, and `--hinglish` for Roman Hinglish.
- If the report says no animation is needed, deliver `final.mp4` unchanged.

## Step 4c (Mandatory Self-Check QA Gate + Editable AE/Premiere Export)
1. Always export the **exact layer-by-layer editable After Effects & Premiere Pro project bundle**:
   ```bash
   python scripts/export_project.py \
     --timeline "<project>/work/timeline.json" \
     --out-dir "<project>/deliverables/<Project>_EditBro_Project" \
     --build-aep
   ```
2. Run the **Viral Talking Head Self-Checking QA Gate** against the user's script/timeline before delivering:
   ```bash
   python scripts/viral_talking_head_qa.py \
     --video "<project>/deliverables/final.mp4" \
     --timeline "<project>/work/timeline.json" \
     --script "<project>/work/script.txt" \
     --project-dir "<project>/deliverables/<Project>_EditBro_Project" \
     --out-dir "<project>/renders/qa"
   ```
3. Visually inspect `<project>/renders/qa/qa_contact_sheet.jpg` and check `qa_report.json`. If `score < 85` or `blockers > 0`, automatically apply the recommended fixes and re-run until it passes cleanly.

## Step 5: Proactive Follow-Ups
After delivering `<project>/deliverables/final.mp4`, offer:
- **Self-Contained Collected Project Bundle (`/export-project`)** -> `00_OPEN_PROJECT/` (After Effects `.jsx`/`.aep`, relative-linked Premiere/Resolve XML, FCPXML native `<title>` layers, interactive `tweak.html`) + `01_Footage/` + `02_Audio_Stems/` + `03_Motion_Layers/` + `04_Subtitles/` + `05_Fonts/`
- Cover Frame / Thumbnail (`/thumbnail`)
- `1:1` or `16:9` Reframe (`/reframe`)
- Caption text adjustments (Hinglish spelling tweaks in `words.json`)
