# EditBro External Skill & Plugin Bridge

EditBro is designed so you never need extra skills—but if you discover an awesome specialized skill later (e.g., a custom Blender shader, AI voice model, or chart skill), it plugs directly into EditBro without conflicts.

## How Integration Works (Shared Contract Pattern)

1. **Discover:** Check if the external skill provides assets (audio, video clips, PNGs, HTML scenes, SRTs) or reads brand tokens.
2. **Feed EditBro's Brand Context:** Pass `<project>/brand/design.json` and `<project>/work/style.json` to the external skill so its colors, fonts, FPS, and resolution match your project (`1080x1920`, `1920x1080`, etc.).
3. **Standard Handoff Directory:** Instruct the external skill to write outputs into:
   - Video/image B-roll → `<project>/assets/broll/`
   - Voiceovers / music / SFX → `<project>/assets/audio/`
   - Transcripts / SRT → `<project>/work/`
4. **EditBro Takes Over Finish & QA:** Run EditBro's `scripts/edit_pipeline.py` or `workflows/08-sound-design.md` + `modules/qa-and-visual-gates.md` to apply captions, safe margins, color consistency, `-14/-16 LUFS` loudness, and visual frame verification.

## Registering Local Extensions

Add notes or custom wrappers in `<repo>/extensions/` (or `~/.editbro/extensions/` so they persist across updates). Never overwrite core `scripts/` when installing third-party helpers.
