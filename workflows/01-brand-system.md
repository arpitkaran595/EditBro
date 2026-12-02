# Workflow 01 — Brand Design System & Project Setup (`/brand`)

Use this when starting with a new creator/client or when `<project>/brand/design.json` does not exist yet.

## Step 1: Detect Existing Brand First (Never Make the User Repeat Work)

Check if any of these already exist in the workspace or home folder:
- `./brand/design.json` or `./brand/design.md`
- `~/.editbro/default_brand/design.json`
- A Tailwind config, CSS theme, or Canva/Figma palette note mentioned by the user

If found, summarize it in 3 lines and ask: *"Purana brand system mil gaya hai — isi ko use karein ya naya tweak karein?"*

## Step 2: Quick Beginner-Friendly Interview (Max 1 Round, 5 Choices)

If no brand exists (or user wants a new one), ask cleanly in simple words:
1. **Creator / Brand Name** & primary language (`English`, `Hindi`, `Hinglish`, etc.).
2. **Vibe / Pick a Preset** (from `styles/` — e.g. `warm-paper-monograph`, `hormozi-kinetic-pop`, `iman-luxury-noir`, `vox-editorial-paper`, `dhruv-nitish-doc`) OR custom 3 colors (`background`, `text`, `accent`).
3. **Caption Style Preference** (show the 7 presets from `modules/captions-and-typography.md`).
4. **Target Platform(s)** (`Reels/Shorts 9:16`, `YouTube 16:9`, `LinkedIn/IG 4:5 or 1:1`).
5. **Hard "Never-Do" Rules** (e.g., *"no neon emojis"*, *"never cover face"*, *"no robotic TTS"*).

## Step 3: Scaffold Project & Persist Design System

Run:
```bash
python scripts/init_project.py --project "<project_dir>" --style "<style_id>" --brand-name "<name>"
```
This creates:
- `<project>/brand/design.json` (validated against `contracts/brand-design.schema.json`)
- `<project>/brand/design.md` (human-readable brand sheet)
- `<project>/raw/`, `work/`, `assets/`, `renders/`, `deliverables/`
- `<project>/work/timeline.json`

Ask if they also want to save this as `~/.editbro/default_brand/design.json` for future projects.
