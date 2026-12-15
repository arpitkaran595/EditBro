# EditBro Addon — Viral Talking Head EDITS

> **Addon ID:** `viral-talking-head-edits`
> **Parent Skill:** `editbro`
> **Status:** Living Addon — continuously expanded as new viral reference edits are reverse-engineered.

## Core Purpose
Upgrade EditBro's talking-head editing capability to agency-grade viral Instagram Reels / Shorts quality — grounded in forensic frame-by-frame analysis of real high-retention edits, while **always producing original, subtly tweaked variants** (never copy-pasted templates).

---

## Non-Negotiable Craft & Anti-Slop Laws
1. **Original Variants Only**: Extract pacing, camera physics, typographic hierarchy, and sound rhythm from references — then subtly adapt framing, palette, typography, and motion to fit the speaker and brand. Never clone specific reference gimmicks verbatim.
2. **Zero Fake / Cheap Visual Clutter**:
   - **NO** fake gradients or muddy multi-color neon washes.
   - **NO** fake/overblown glow around random UI or text.
   - **NO** random decorative stickers, badges, floating icons, or flat Canva/HTML boxes.
   - Every visual layer must have optical justification (real lighting, real depth/rotoscoping, clean editorial typography, subtle film texture).
3. **Real Camera Dynamics & Optical Motion**:
   - Razor-tight dead-air jump-cutting.
   - Natural multi-angle reframing (`1.00× ↔ 1.28×` punch-ins on emphasis phrases) + subtle handheld micro-float.
   - Real optical motion blur (directional / 5-tap radial zoom blur) on fast transitions and camera hits.
   - Speed-ramped B-roll cuts matched to spoken cadence.
4. **Frame-Locked Kinetic Typography**:
   - Lock every spoken word to exact Whisper timestamps.
   - Crisp setup-vs-hero typographic contrast (size, weight, or italic serif accent) with clean velocity entry — never whole-paragraph static blocks.
   - Use neural rotoscoping (`subject_matte.mp4` / `silueta.onnx`) when placing monumental typography or 3D/graphic elements physically behind the speaker.
5. **Disciplined Sound Design**:
   - Either **Zero-BGM + hyper-tactile foley** (clicks, mechanical snaps, subtle air whooshes) OR **minimal deep atmospheric underscore with real sidechain ducking (`-5 dB` to `-15 dB`) and dramatic dead-silence drops** on key punchlines.
   - **NEVER** use cheesy, repetitive stock synth loops.
   - Master cleanly to `-12.8` to `-14.5 LUFS`, `-0.8` to `-1.5 dBTP`.
6. **Mandatory Layer-by-Layer Editable AE & Premiere Project Delivery**:
   - Every edit produced under `Viral Talking Head EDITS` MUST ship with a self-contained, exact layer-by-layer editable project bundle via EditBro's `/export-project` pipeline (`scripts/export_project.py --build-aep`):
     - **Adobe After Effects**: Native `.aep` + `After_Effects_Builder.jsx` with separate editable footage cuts, camera/transform nulls, native editable Text Layers, adjustment layers, rotoscope Luma Track Mattes (`FG_Subject_Cutout` + `MATTE_Subject_Luma`), and separated audio/SFX tracks.
     - **Adobe Premiere Pro / DaVinci Resolve**: Linked multi-track `Premiere_DaVinci_Timeline.xml` (`V1` Cuts, `V2` B-Roll/Depth, `V3` Graphics/Text, `A1` Dialogue, `A2` SFX, `A3` Music).

---

## Sub-Archetypes Mined So Far (See `patterns.json`)
1. **`raw-foley-authority`** — Zero BGM, razor jump-cuts, hyper-tactile mechanical foley, clean minimal contrasty typography.
2. **`velocity-tech-cut`** — High-velocity optical blur transitions, crisp word-by-word pops, ultra-clean native UI inserts, tight whoosh/snap audio hits.
3. **`editorial-moody-luxe`** — Warm editorial color grade, deep minimal sub-bass underscore with real sidechain ducking + dead-silence punchline drops, refined serif/sans hierarchy, subtle rotoscoped depth.
4. **`high-contrast-dark-head`** — Zero BGM, dark studio contrast, center-locked high-legibility kinetic emphasis captions, punch-in reframing on hooks.

---

## Living Update Workflow
When new viral talking-head references are analyzed:
1. Run forensic breakdown (`rea-video` + isolated stems + 30fps frame-by-frame inspection).
2. Add the newly distilled sub-archetype (abstract craft rules only — zero copyrighted footage/assets) to `extensions/viral-talking-head-edits/patterns.json` & `ADDON.md` and refine `styles/viral-talking-head-edits/style.json`.
3. Validate with an original-variant demo render + full `/export-project` editable AE & Premiere Pro project bundle.
