# Reference-to-Animation Learning Workflow

Turn any motion-graphics reference (MP4, MOV, GIF, screen recording, frame folder, or public Pinterest/Instagram/YouTube/Vimeo URL) into a permanent, reusable EditBro animation template.

## 1. Deep Motion Analysis
```bash
python scripts/analyze_reference_motion.py "<video|gif|frames_dir|url>" --out-dir "<work>/ref_learn" --samples 12 --json
```
- If a URL is private/blocked/login-gated, the script exits cleanly with `status: "need_local_file"`. Ask the user to upload the downloaded video or screen recording — never claim to have analyzed an inaccessible video.
- Inspect `<work>/ref_learn/reference_contact_sheet.jpg` visually AND read `motion_analysis.md` / `motion_analysis.json` (dimensions, fps, duration, background hex, accents, motion curve, keyframes, foreground bbox/centroid trajectory).

## 2. Recreate as a Deterministic Reusable Template
Write `<work>/ref_learn/<id>.html` (1080×1920, 30 fps) implementing the EditBro interface:
- `window.LETRA` — loads brand font (`fuente` / `archivo_fuente`)
- `window.READY` — resolves when fonts/assets are ready
- `window.DUR` — exact duration in seconds
- `window.seek(t)` — **pure, deterministic** state at time `t` (no `requestAnimationFrame`-only state; seeking forward and backward must produce byte-identical pixels)
- Expose only parameters the animation truly supports (`texto`, `subtitulo`, `color`, `fondo`, `fuente`, `archivo_fuente`, `duracion`, `numero`, `imagen`, etc.), with defaults matching the reference.
- For complex 3D motion that cannot be recreated accurately in HTML/CSS/SVG/Canvas, evaluate Three.js or Blender — do not force inaccurate CSS 3D or install software without permission.

## 3. Visual Comparison & Refinement Loop
```bash
python scripts/compare_reference.py --reference "<ref_video>" --recreated "<work>/ref_learn/<id>.html" --out-dir "<work>/ref_learn/cmp_v1" --json
```
- Inspect `comparison_sheet.png` (Reference vs Recreated vs Diff Heatmap) AND `comparison_report.json` (MAE, colour correlation, edge IoU, centroid dx/dy).
- Fix observed differences (position, scale, colour, easing, timing, typography) and re-run comparison until visually close. Report any remaining limitations honestly.

## 4. Quality-Gated Permanent Registration
```bash
python scripts/library_manager.py register \
  --id "<id>" --html "<work>/ref_learn/<id>.html" --name "<Display Name>" \
  --category "typography|hook|emphasis|quote|callout|stat|counter|map|location|motion_graphic" \
  --layer "fullscreen_card|overlay_top|overlay_center|overlay_bottom" \
  --params "texto,color,fondo,fuente,archivo_fuente" --required "texto" \
  --keywords "k1,k2" --triggers "t1,t2" --contexts "c1,c2" \
  --test-params "texto=Custom Test&color=#3B82F6" --render-check
```
- Runs `qc_template.mjs` (interface, zero JS errors, deterministic `seek(t)`, clipping, alpha, custom params) + `render.mjs` smoke render.
- If QC fails, the file is saved to `assets/animations/drafts/` and **not** activated.
- Once registered, the animation is immediately live in `config/animations.json` and automatically considered by `sv_semantic.py` / `select_animations.py` / `auto_animate.py` on all future videos.

## 5. Library Management Commands
- Show library: `python scripts/library_manager.py list`
- Disable (keep file): `python scripts/library_manager.py disable <id>`
- Enable: `python scripts/library_manager.py enable <id>`
- Boost/lower frequency: `python scripts/library_manager.py set-priority <id> 1.4`
- Replace with improved version (archives old): `python scripts/library_manager.py update <id> --html <new.html> --render-check`
- Delete (only on explicit user request): `python scripts/library_manager.py delete <id> --confirm`
