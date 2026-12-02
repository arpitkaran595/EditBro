# Workflow 10 — External Skills, Plug-ins & GitHub Updates (`/plugin`, `/update`)

## Part A: Plugging In Extra Skills (`/plugin`)
If the user installs another specialized skill (for example: an anime shader skill, a custom voice model, a Three.js scene generator, or a Canva/Figma connector):
1. Read `extensions/EXTENSION_GUIDE.md`.
2. Pass `<project>/brand/design.json` + `<project>/work/style.json` to that external skill so it follows EditBro's colors, fonts, FPS, and safe margins.
3. Have it output assets into `<project>/assets/broll/` or `<project>/assets/audio/`.
4. Run EditBro's finish pass (`captions` + `sound` + `reframe` + `QA`) on the resulting timeline.

## Part B: Safe Updating Without Losing Custom Styles (`/update`)
User customizations live outside the EditBro repo in:
- `~/.editbro/styles/` (cloned & custom styles)
- `~/.editbro/default_brand/` (user's personal brand design system)
- `~/.editbro/extensions/` (custom wrappers)

To update EditBro cleanly to the latest GitHub release:
- **Via `skills` CLI:** `npx skills update editbro`
- **Via built-in script:**
  ```bash
  python scripts/install_skill.py --update
  ```
- **Then verify tools:**
  ```bash
  python scripts/doctor.py
  ```
Check `VERSION` and `CHANGELOG.md` and summarize newly added styles/workflows for the user.
