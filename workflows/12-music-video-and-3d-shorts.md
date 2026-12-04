# Workflow 12 — Music Videos, Hybrid Blender 3D Shorts & Physics (`3d-short`, `music-video`)

## 1. Hybrid 3D Storytelling Shorts (`/3d-short`)
Use when creating high-retention `9:16` (`1080×1920`) engineering/product explainers or Blender 3D cutaways:
1. **Generate Audio First:** Create narration (`tts_free.py`) + exact `words.json` so Blender camera cuts and keyframes align frame-for-frame to spoken words.
2. **Beat 1 Real-Photo Hook + X-Ray Scanner (`scripts/blender_outro.py --mode hook`):**
   - Map a `9:16` photo onto an unlit `ShaderNodeEmission` (`Strength=1.0`) plane with a subtle Ken Burns drift + cyan `XRayScannerBar` wipe transitioning into the 3D scene.
3. **3D Studio Physics (`engines/three_studio.js` or Blender 5.x `BLENDER_EEVEE`):**
   - For Three.js motion shots without Blender, import `stretchCurve`, `squishCurve`, `gravityJump`, `apartLayers`, `cubicBezierCamera`, and `LOOK_PALETTES` (`lit`, `clay`, `paper`, `blueprint`, `toon`, `chrome`, `neon`, `voxel`) and render via `frame_render.mjs` (`subframes=4..16` for motion blur & soft shadow averaging).
4. **3D Branded Subscribe Outro (`scripts/blender_outro.py --mode outro`):**
   - Renders procedural BlueprintGrid studio + 3D metallic emblem + brand title (`blender --background --python-exit-code 1`).

---

## 2. Beat- & Lyric-Aligned Music Videos (`/music-video`)
Use when cutting AI-generated, animated, or multi-clip footage tightly to a song track:
1. **Plan Beat & Lyric Cuts (`scripts/music_video_prep.py`):**
   ```bash
   python scripts/music_video_prep.py --audio song.mp3 --lyrics lyrics.txt --out-dir work/mv
   ```
   - Isolates beats cleanly (`beat_sync.py`), runs local Whisper vocal alignment (using optional `demucs` stem separation if available locally), and writes `work/mv/mv_plan.json`.
   - Plan consistent character/art descriptors and seamless match-cut end-frames (texture fill, pan wipe, silhouette dissolve) across every shot slot.
2. **Multi-Format Delivery & `< 20 MB` Mobile Cap (`scripts/reframe_safe.py --max-mb 18`):**
   - Export full `1920×1080` (`bt709`), framed `1080×1920` Reel showing artist & handle credits safely inside safe margins, and compressed shareable `< 20 MB` MP4 copies.
   - Preserve transparent AI disclosure notes & original song/artist attribution whenever posting.
