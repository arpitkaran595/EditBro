# Workflow 04 — Reference Style Cloner (`/clone-style`)

Reverse-engineer **abstract style grammar** from a user-provided reference video so EditBro can apply that exact look, pacing, and caption feel to the user's own videos—without storing or copying copyrighted footage.

*No local reference video yet?* Discover real launch/motion blueprints and prompt formulas across `refs.video`, `promptmotion.org`, `createmotion.io`, `youmind.com/en-US/prompts`, and `motionvid.ai/discover` first:
```bash
python scripts/reference_library.py --query "<desired vibe or niche>" --fetch
```
See `modules/reference-and-prompt-libraries.md` for live search patterns via `agent-reach`.

## Step 1: Verify Ownership / Lawful Reference Use
Only analyze a video file provided locally by the user for learning layout, pacing, color mood, and typography structure. Never download watermarked/DRM streams or redistribute the reference video.

## Step 2: Automated Technical, Visual & 7-Layer `VIDEO.md` Extraction
Run the cross-platform analyzer (add `--use-rea-video` when `rea-video` is installed for shot-level production-method forensics):
```bash
python scripts/analyze_reference.py "<reference_video_path>" \
  --out-dir "<project>/work/ref_analysis" \
  --save-style "<style_slug>"
```
This automatically measures and outputs:
- **`VIDEO.md` (7-Layer Recipe):** Audio loudness, Cuts/cadence, Footage dimensions/FPS, Color look + hex palette, Text rules, Motion pacing profile, and the **Story / Narrative Arc blueprint** (so you keep pacing & story structure while swapping topic, art style & footage).
- Scene-cut timestamps & cut cadence distribution (`min`, `median`, `max`, `cuts_first_3s`, `cuts_first_10s`, `cuts_per_minute`, `pacing_profile`)
- Audio loudness (`integrated_lufs`, `true_peak_dbtp`, `lra_lu`)
- Sampled color palette hexes with luminance-aware contrast text & inferred FFmpeg color look (`avg_luma`, `avg_saturation`, `inferred_look_id`)
- 4x2 Keyframe Contact Sheet (`contact_sheet.jpg`)

## Step 3: Visual Craft Inspection (Agent Eyes)
Read `contact_sheet.jpg` directly using your vision capability and refine the generated `style.json` & `STYLE.md`:
1. **Caption Anatomy:** Position (`bottom_safe`, `lower_third`, `center`), font category (`condensed_sans`, `editorial_serif`, `handwritten_mix`), casing (`ALL CAPS` vs mixed), highlight style (`word_pop`, `capsule_pill`, `yellow_accent`, `italic_serif_accent`), max words per line.
2. **Color & Surface:** Grade mood (`warm_tungsten`, `teal_orange`, `high_key_bright`, `parchment_paper`, `noir_crushed`), texture (`paper_grain`, `halftone`, `clean_flat`), depth masking (text behind speaker?).
3. **Motion & B-Roll Grammar:** Zoom punch frequency, card style (tilted browser, polaroid, thin `1.5px` vector icon, 3D cutaway), transition types (`hard_cut`, `scale_punch`, `whip_pan`, `cross_dissolve`).

## Step 4: Save Permanently to User's Custom Library
Save the finalized `style.json` + `STYLE.md` into `~/.editbro/styles/<style_slug>/` (so future EditBro updates never erase it!). Confirm with the user and offer to immediately run `/reel` or `/edit` on their own footage using this newly cloned style.

---

## Fast-Track Mode — Copy Any Person's Editing Style (`extensions/copy-video-style/`, MIT)
When the user pastes a single reference video (YouTube/Instagram/TikTok URL or local file) and says *"copy this person's editing style"*, *"steal this style"*, or *"make my video look like this"*:
1. Run EditBro's bundled **`copy-video-style`** forensic kit (`extensions/copy-video-style/kit/style.mjs`, read `extensions/copy-video-style/SKILL.md`):
   ```bash
   node extensions/copy-video-style/kit/style.mjs init "<project>/copy_style"
   node "<project>/copy_style/style.mjs" reference "<link_or_file>"
   node "<project>/copy_style/style.mjs" cuts
   node "<project>/copy_style/style.mjs" sheet
   node "<project>/copy_style/style.mjs" colors
   ```
2. **Pick up to 3 signature moves** from the overview sheets, then pull a **12 fps close-up burst** on each entrance/exit (`node style.mjs sheet --from <t1> --to <t2> --fps 12` + `node style.mjs frames --at <peak_t>`) to measure exact timing in seconds, easing curve, typography, margins, and hex palette.
3. Write the one-page **`style-card.md`** (real measured numbers, zero guesswork) and render an **original example video** in that style (new topic/words, never copying the reference's script or footage).
4. **EditBro Full-Studio Advantage:** Unlike standalone sample skills, immediately offer to save the measured `style-card.md` into `~/.editbro/styles/<style_slug>/` AND apply it directly to the user's **own raw footage** via `scripts/viral_ugc_fusion.py` or `scripts/edit_pipeline.py --director pro` with full Premiere/AE/Resolve/CapCut export.
