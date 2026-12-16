---
name: sam-villaz-animations
description: >
  Context-aware motion graphics for EditBro using the six free Banco Sam Villaz animations (giant number,
  social profile, orbit, AI ranking, comment bar, thin word-level subtitles). Use automatically whenever a
  video is being edited and the narration has stats/percentages, follower milestones, spoken lists of
  benefits/features, AI tool mentions (ChatGPT, Claude, Gemini, Perplexity, Copilot, Anthropic) or a
  "comment below / batao" call-to-action — e.g. "edit this video", "make this reel engaging", "add motion
  graphics", "documentary-style edit", "add animated subtitles", "AI tools explainer". Works in English,
  Hindi and Hinglish. The user never needs to name templates or run node/python commands.
author: "Arpit Ak (EditBro) · animations: Banco Sam Villaz (free kit)"
version: "1.0.0"
---

# sam-villaz-animations (EditBro extension)

Transcript-driven animation engine. It transcribes the narration, finds real animation moments, fills
template parameters **only with spoken facts**, schedules them on real word timestamps, renders the
original HTML templates frame-by-frame and composites a final H.264 MP4 with the original audio.

## When to use (and when not)
- Use during any EditBro video edit when motion graphics would clarify or energise the narration.
- Do **not** force it: if `selection_report.md` says "No animation is needed", keep the clean edit.
- Templates are 1080×1920 (9:16). For 16:9 sources the composer crops (`--fit crop`, original behaviour) or
  letterboxes (`--fit pad`) — tell the user which.

## One command (run internally — never ask the user to type it)
```bash
python <this-skill>/scripts/auto_animate.py "<project>/raw/<video>" --project "<project>" --json
```
Useful flags: `--plan-only` (approval gate: plan + report, no render) · `--plan <edited plan.json>` ·
`--subtitles off` (when EditBro already burns captions) · `--hinglish` (Roman Hinglish subtitles) ·
`--transcript <work/words.json>` (reuse EditBro's transcript) · `--marca <marca.json>` · `--fit pad`.

Outputs: `work/sam_villaz/{palabras.json,palabras.js,transcripcion.txt,plan.json,selection_report.md,qa.json}`,
`deliverables/<video>_animated.mp4`, `renders/sam_villaz/<video>_animated_contact_sheet.jpg`.

## Agent workflow
1. Run `auto_animate.py … --plan-only --json`, read `work/sam_villaz/selection_report.md`.
2. Review like an editor: you may shorten/rephrase on-screen wording, drop a weak animation, or move a start
   time to another **real** word timestamp from `palabras.json`. Never change numbers, tools, list items or
   meaning; never add an animation the narration does not support. Save as plan and run
   `scripts/validate_plan.py plan.json --palabras palabras.json --video <video>` (must print PLAN OK).
3. Render: `auto_animate.py <video> --project <p> --plan work/sam_villaz/plan.json --json`.
4. Show the contact sheet / final MP4 to the user; report what was added and what was skipped (and why).

## Selection rules (summary — details in references/selection-rules.md)
Accuracy > relevance > visual clarity > storytelling > smooth timing. Negated, hypothetical or questioned
facts are never animated ("I don't have 100 followers", "ChatGPT is not my favorite"). Max ~1 animation per
7 s, ≥1 s gap, no overlaps, templates never sped up; an animation that does not fit is moved within a small
window around the spoken moment or skipped.

## Files
- `assets/animations/*.html` — the six templates (original code; `perfil`/`comentario` have optional
  `idioma`, `perfil` optional `exacto` — defaults reproduce the original exactly).
- `config/animations.json` — parameter registry · `config/marca.json` — brand (color, fuente, archivo_fuente,
  nombre, foto). A project `marca.json` or EditBro `brand/design.json` overrides it.
- `scripts/render.mjs` (single animation → alpha .mov + preview), `scripts/componer.mjs` (full video),
  `scripts/transcribir.py`, `scripts/select_animations.py`, `scripts/validate_plan.py`, `scripts/setup.py`.
- `references/` — catalog, selection rules, parameters, original-source provenance.
- Setup/health: `python scripts/setup.py` (check only; installs nothing without explicit flags/permission).
