# Workflow 11 — Self-Contained Collected Project Bundle & Visual Tweak Studio (`/export-project`)

Never deal with "Media Offline" errors, missing fonts, baked captions, or burned AI credits again. EditBro exports a **portable, self-contained per-video studio folder** with every single clip, stem, font, graphic layer, and native text subtitle collected cleanly alongside interactive `tweak.html`.

## Run `/export-project`

```bash
python scripts/export_project.py \
  --timeline "<project>/work/timeline.json" \
  --out-dir "<project>/deliverables/<Project>_EditBro_Project"
```
*(Add `--build-aep` on systems with Adobe After Effects installed to immediately generate the native binary `.aep` file headless.)*

## Self-Contained Folder Layout (Zero Missing/Offline Links)

```text
<Project>_EditBro_Project/
├── 00_OPEN_PROJECT/
│   ├── After_Effects_Builder.jsx     # Relative-linked AE builder (+ Track Matte depth & editable Sub_* Text Layers)
│   ├── Build_AEP_Now.bat             # 1-click Windows builder when After Effects is installed
│   ├── <Project>.aep                 # Generated directly when --build-aep or Build_AEP_Now.bat runs
│   ├── Premiere_DaVinci_Timeline.xml # Linked FCP7 XMEML v5 (V1 Cuts, V2 B-Roll, V3 Text, A1-A3 Audio)
│   ├── DaVinci_FinalCut_Timeline.fcpxml # FCPXML 1.10 with native editable <title> subtitle & headline layers
│   ├── tweak.html                    # Interactive Drag/Drop + Timeline + Browser MP4/WebM Video Downloader
│   └── project_params.json
├── 01_Footage/                       # Copied raw clips, B-roll media, and subject_matte.mp4
├── 02_Audio_Stems/                   # Voiceover, ducked Music stem, isolated stems & individual sfx/*.wav
├── 03_Motion_Layers/                 # Behind-subject cutouts, overlay PNGs, director_plan.json & layers_manifest.json
├── 04_Subtitles/                     # subtitles.srt, words.json & editable subtitles_layers.json
├── 05_Fonts/                         # Poppins-Bold.ttf, InterTight, PlayfairDisplay copied cleanly
└── manifest.json
```

## Inside After Effects / Premiere / DaVinci Resolve
- **Subtitles Stay Editable Text Layers:** Change font, weight, color, strip height (`109px` / `90%` opacity), position (`688px` bottom on `9:16` or `14.8%` pill on `4:5`), or wording natively.
- **Behind-Subject Depth Layers:** Whenever `behind_subject` layers are present alongside `01_Footage/subject_matte.mp4`, After Effects automatically wires `FG_Subject_Cutout` + `MATTE_Subject_Luma` (`TrackMatteType.LUMA`) above the text layers so you can freely adjust, animate, or swap background graphics behind the speaker.
- **Browser Visual Studio (`00_OPEN_PROJECT/tweak.html`):** Drag/reposition elements directly on canvas, add/delete/resize layers, slide Start/End bar edges on the timeline, change subtitle animations (`6 modes`), hit **Download Updated Video** directly in browser, or save `approved_moodboard.json` and run `python scripts/storyboard_studio.py --apply approved_moodboard.json --timeline work/timeline.json --out deliverables/final.mp4` for lossless 60fps output.
