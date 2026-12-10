# Workflow 06 — Product/Portfolio Launch Video & Behance Case Study (`/brag`, `/behance`)

Turn any website, codebase, app, or portfolio into a polished launch film **AND** automatically convert its scenes/slides into a publication-ready **Behance Long-Scroll PNG** and **Social Carousels**.

## Part A: Launch Video (`/brag`)

1. **Read the Project Directly:** Inspect `package.json`, `README.md`, `DESIGN.md`/`PRODUCT.md`, `src/` routes/components, and screenshots/assets inside the user's repo (zero guesswork—only real product capabilities and real brand colors/fonts).
2. **Pull Fresh Launch References & Prompt Inspiration (`scripts/reference_library.py`):** Before designing beats, query `refs.video`, `promptmotion.org`, `createmotion.io`, `youmind.com`, and `motionvid.ai` (`python scripts/reference_library.py --query "<product category> launch" --category product-launch --fetch`) to gather real shot-by-cut pacing, kinetic typography, camera choreography, and UI staging ideas (`modules/reference-and-prompt-libraries.md`). Pair UI scenes with `unslop` / `unslop-anything` design rules so output looks bespoke rather than generic AI slop.
3. **Design a 5–7 Beat Storyboard (`15s–45s`):**
   - **Beat 1 (`0–3s` Hook):** Bold problem/positioning statement in the brand's own typography.
   - **Beat 2–4 (Craft / Features Showcase):** Interactive UI cards, code/terminal reveal, real screenshots inside tilted device/browser frames, kinetic metrics.
   - **Beat 5 (Closer):** Brand signature / URL lockup + crisp call to action.
3. **Render Engine:** Build HTML/CSS/GSAP/Canvas showcase (`1920x1080` @ 60fps or `1080x1920`) and render deterministically frame-by-frame via Chrome/Playwright/Remotion/HyperFrames, then apply sound pass (`scripts/sfx_forge.py` + beat-matched score).
4. **Take One Review Room & Frame Gates (Optional Companion):** If `talsiach/take-one` is installed (`python scripts/take_one_bridge.py --status`), run deterministic `gate.mjs` / `edge-audit.mjs` visual checks and open the local Review Room so frame-pinned notes drive the next take:
   ```bash
   python scripts/take_one_bridge.py --review-room "<project>/renders" --port 4400
   ```

## Part B: Behance Long-Scroll Page & Carousels (`/behance`)

*Whenever a launch or showcase video finishes, proactively ask: "Launch video ready hai — kya iske slides se **Behance Long-Scroll Case Study PNG** (`1400px` wide) aur **LinkedIn/Instagram Carousel Slides** bhi generate kar du?"*

Run `scripts/behance_builder.py`:
```bash
python scripts/behance_builder.py \
  --manifest "<project>/work/behance_spec.json" \
  --out-dir "<project>/deliverables"
```
This automatically outputs:
1. `deliverables/behance-case-study.png` — Seamless vertical `1400px`-wide Behance presentation (Hero header, metadata strip, numbered slides with narrative copy, feature frames/renders embedded cleanly, and footer signature lockup).
2. `deliverables/behance-case-study.html` — Editable source HTML so the user can tweak any copy/color in 10 seconds.
3. `deliverables/carousel_slides/` — Individual `1080x1350` (`4:5`) PNG slides ready for Instagram & LinkedIn PDF/carousel posting.
4. `deliverables/share-copy.txt` — Ready-to-paste launch captions for X/Twitter, LinkedIn, Instagram, and Behance tags.
