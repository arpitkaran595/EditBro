# Workflow 02 — Talking-Head Video, Reels & Shorts (`/reel`, `/edit`)

Turn raw camera/phone footage (with pauses, retakes, or dead air) into a crisp, retention-engineered edit.

## Step 1: Preflight, Auto-Classify & Project Init
1. Verify tools via `python scripts/doctor.py`.
2. If the user gave raw footage with a short/vague prompt (e.g. *"isko next level edit kro"*), run `python scripts/auto_classify_footage.py "<raw_video>"` (zero LLM tokens) to auto-detect orientation, speech ratio, and cut cadence, defaulting vertical talking-head Reels to **`styles/moonshot-shortform-pro/`** (8 reverse-engineered short-form archetypes: behind-speaker depth, golden-hour serif, video-through-text cutout, mixed-weight aura/swiss, liquid-glass pill, editorial paper index card, podcast sticker outline, spatial orbit & big figure).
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

## Step 5: Proactive Follow-Ups
After delivering `<project>/deliverables/final.mp4`, offer:
- **Self-Contained Collected Project Bundle (`/export-project`)** -> `00_OPEN_PROJECT/` (After Effects `.jsx`/`.aep`, relative-linked Premiere/Resolve XML, FCPXML native `<title>` layers, interactive `tweak.html`) + `01_Footage/` + `02_Audio_Stems/` + `03_Motion_Layers/` + `04_Subtitles/` + `05_Fonts/`
- Cover Frame / Thumbnail (`/thumbnail`)
- `1:1` or `16:9` Reframe (`/reframe`)
- Caption text adjustments (Hinglish spelling tweaks in `words.json`)
