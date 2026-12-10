# Craft Module — SaaS Explainer Motion, Scriptwriting & Prompt Playbook

This module captures EditBro's battle-tested creative direction formulas so any user gets top-notch storytelling, zero-spoiler reveal pacing, and modern SaaS motion polish from plain prompts. Before drafting beats or visual scenes, pull fresh motion prompts & measured launch blueprints via `python scripts/reference_library.py --query "<topic>" --fetch` (`promptmotion.org`, `refs.video`, `createmotion.io`, `youmind.com`, `motionvid.ai` — see `modules/reference-and-prompt-libraries.md`) so no video ever falls back to generic AI slide cards.

---

## 1. Anti-Manual Scriptwriting Formula (Relatable, Entertaining, Never Flat)

Never write launch or explainer scripts like a documentation manual or dry feature list. Follow these 5 rules:

1. **Zero Command-Spoken Lines:** Never speak `/command` strings (like *"/reel"*, *"/effects"*, *"/doctor"*) in voiceovers unless making an explicit terminal tutorial. Say what happens humanly (*"drop in your raw take, and watch dead air disappear"*).
2. **Hook -> Pain -> Pattern-Interrupt Proof -> Twist/Closer:**
   - **0–3s Hook:** Call out the exact frustration with sharp wit (*"Spent 4 hours cutting pauses and your timeline still looks like a PowerPoint?"*).
   - **Relatable Humor / Mild Sarcasm:** Speak like an experienced creative editor talking to a friend, in the user's natural English, Hindi, or Hinglish rhythm.
   - **Proof Beat (2–4s per beat):** One clear statement (`<= 5` words on big title cards) backed by live moving UI, 3D depth, or real before/after transformation.
3. **Never Show All Cards Together (Zero Early Spoilers):** Lock every bullet row, badge, icon, or punchline strictly to the Whisper word timestamp (`wordReveal(t, targetTime)` in `engines/motion_core.js`) when that exact phrase is spoken.

---

## 2. SaaS Motion Choreography Tricks (`engines/motion_core.js`)

Use these exact deterministic JS primitives inside HTML/Chromium `window.seek(t)` scenes:

- **Shape Morphing (`morphInset`, `morphPolygonPath`):** Morph full-bleed dark canvases smoothly into rounded floating SaaS cards, pill badges, or vector polygons (`inset(0% 0% 0% 0% round 0px) -> inset(14% 12% 14% 12% round 28px)`).
- **Zoom-Cut Matching (`zoomMatchCut(t, cutTime, 0.26, 1.18)`):** Punch inward right before a scene boundary and settle outward right after the cut so cuts feel kinetically welded together.
- **Geometric Match-Cut Portals (`matchCutPortal`):** Carry a card/pill/logo's screen coordinates directly from the end of Scene A into its zoomed hero position in Scene B.
- **No Static Frames (`microBreathe`, `continuousFloat`, `shimmerSweep`):** Maintain subtle continuous `1.00 -> 1.035` camera breathing, organic float, and specular card light sweeps across every frame.
- **Palette Polarity Shifts:** Alternate dark studio stages with crisp warm archival paper (`#F7F3EA`), Swiss grid red highlights, and frosted glass surfaces so multi-scene explainers stay visually fresh.

---

## 3. Restrained Foley & Energetic Ducked Audio Stack

1. **Never Depend on Missing External Songs:** If the user doesn't supply a music file, generate an instant 48 kHz CC0 groove via `scripts/music_bed.py` (`tech_house_groove`, `saas_synth_uplift`, `doc_pulse_warm`, `lofi_creator_chill`).
2. **Vocal-Pocket Ducking (`scripts/audio_master.py`):** Music punches loudly in pauses and ducks cleanly (`-17 dB` envelope with 80 ms lookahead + `2.5 kHz` `-2.8 dB` pocket) under dialogue.
3. **Vary Every SFX (`scripts/sfx_forge.py` `pick_variation`):** Cycle across 30 real CC0 `.ogg` takes (`assets/sfx_cc0/`) + 32 DSP WAV variations—never repeat the exact same click/whoosh twice in a row, and keep SFX subtle (`gain 0.08–0.18`).

---

## 4. Reusable Prompt Recipes for Specialized Shots

- **SaaS Product Launch Film:**
  > *"Create a 45s 16:9 60fps SaaS explainer in `saas-launch-cinema` with witty storytelling, zoom match cuts, shape morphs, zero-spoiler Whisper-locked UI reveals, CC0 `tech_house_groove` ducked music, subtle non-repeating SFX, and editable AE/Premiere/CapCut export."*
- **Architectural / 3D Product Multi-Angle Showcase (`forma` / `three_studio.js`):**
  > *"Model the scene cleanly, then render a smooth 20s 60fps multi-angle cinematic sequence using slow inertia pans, push-in close-ups, and Bezier camera orbits with zero jagged jumps."*
- **Talking-Head Creator Reel (`--director pro`):**
  > *"Cut dead air cleanly, place big kinetic title text behind me via local subject matte, add 50/50 animated cutaways, `karaoke_box` 688px captions, and open `storyboard_studio.html` before final master."*
