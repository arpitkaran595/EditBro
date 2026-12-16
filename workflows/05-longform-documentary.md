# Workflow 05 — Long-Form Documentary & YouTube Storytelling (`/doc`, `/youtube`)

Engineer 5–30+ minute documentaries, video essays, and explainers (Vox, Johnny Harris, Dhruv Rathee, Nitish Rajput, Ali Abdaal styles) that hold attention without viewer fatigue.

## Step 1: Narrative & Retention Blueprint
1. **Cold Open Hook (`0s–45s`):** Open with the sharpest paradox, question, or high-stakes visual sequence—never a slow 30-second channel bumper.
2. **Chapter Architecture:** Break the script into `4–8` clear chapters (`timeline.json`), each with:
   - A distinct **Chapter Title Card** (editorial parchment / dark dossier / telemetry style matching `style.json`)
   - A shifting emotional music bed (investigative pulse → tension drone → hopeful resolution)
3. **The "No Dead Frame" Pacing Rule:**
   - Talking-head A-roll never stays completely static for > `2.0–3.5s` (`max_hold_sec`).
   - Alternate cleanly between **A-roll + Lower-Third / Callout**, **Archival Document Zoom + Highlighter Sweep**, **Animated Map / Route Pin**, **Data Chart / Timeline Build**, and **Multi-Layer Cutout Collage**.

## Step 2: Signature Documentary Visual Techniques
- **Document & Tweet Highlighting:** Dim background (`rgba(0,0,0,0.65)`), zoom gently (`1.0 → 1.08`) into the quoted line, sweep yellow/gold highlighter (`#FACC15` or `#EAB308`) synced to the exact spoken phrase.
- **2.5D Parallax Cutouts:** Separate foreground subject from vintage paper/textured canvas (`#F4EFEA` or `#0B0E14`), apply subtle multi-plane drift (`cubic-bezier(0.25, 1, 0.5, 1)`).
- **Maps & Geo-Explainers:** Use SVG/Canvas/HTML animated SVG paths with pulsing target rings and clean coordinate tags.
- **J-Cuts & L-Cuts:** Let audio from the next scene lead `0.25s–0.5s` earlier (or trail `0.3s` into B-roll) so long-form pacing feels seamless.

## Step 2b (Automatic, Optional): Narration-Driven Motion Graphics (`extensions/sam-villaz-animations`)
The Banco Sam Villaz templates are **1080×1920 (9:16)**. Use them automatically on the vertical Shorts/Reels cutdowns of a documentary (stats → giant number, spoken lists → orbit, AI tools → ranking, follower milestones → profile, CTA → comment bar):
```bash
python extensions/sam-villaz-animations/scripts/auto_animate.py "<project>/deliverables/short_01.mp4" --project "<project>" --plan-only --json   # review selection_report.md
python extensions/sam-villaz-animations/scripts/auto_animate.py "<project>/deliverables/short_01.mp4" --project "<project>" --json
```
For a 16:9 master, do not force them (they would be cropped); prefer EditBro's own 16:9 chart/callout components.

## Step 3: Audio, Chapters & Packaging
1. Mix dialogue cleanly to `-16 LUFS` (`true peak <= -1.5 dBTP`), duck music `-18 dB` under voice, add subtle paper-turn / whoosh / sub-impact transitions at chapter boundaries.
2. Export `1920x1080` (or `3840x2160`) H.264 High Profile MP4 + `deliverables/chapters.txt` + `deliverables/youtube_seo.md` (3 title angles, description, tags).

## Step 4: Proactive Next Steps
Offer immediately after delivery:
1. **2 High-CTR YouTube Thumbnail Variants** (`/thumbnail`)
2. **3–5 Viral Vertical Shorts/Reels Cutdowns** extracted from peak moments (`/reframe`)
3. **SRT/VTT Subtitles** in primary + secondary language
