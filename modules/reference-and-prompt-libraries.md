# Craft Module — Live Reference & Prompt Libraries (Anti-Slop Intelligence)

Before storyboarding a new video, editing a reel, designing motion UI, or generating B-roll/hero visuals, **never fall back to generic AI slide templates** (stacked dark boxes, purple/neon glows, `animate-pulse` fluff, or monotonous fade-ins). Pull fresh structural inspiration, pacing cadences, camera moves, and production prompts from these **5 curated libraries**, then synthesize an original execution tailored specifically to the user's product and voice.

> **Method, Never Footage:** Study shot cadence, hook mechanics, layout polarity, camera physics, and prompt architecture. **Never** copy proprietary brand assets, copyrighted clips, or third-party watermarks.

---

## The 5 Curated Inspiration & Prompt Libraries

| Platform | URL & Entry Points | Scale & What's Inside | Best Used For |
| :--- | :--- | :--- | :--- |
| **Prompt Motion** | `https://promptmotion.org/`<br>`https://promptmotion.org/prompts` | **230+ films & 1,721 prompts** across `Motion graphics`, `Product launch`, `Explainers`, `3D scenes`, `UI motion`, `Art`, `Games`, `Interactive`, `Music`. Pairs videos with exact prompts/skills & creator links. | Bespoke Claude/Remotion/HTML motion graphics, kinetic typography, interactive SVGs, 3D product reveals & UI walkthroughs. |
| **Refs.video** | `https://refs.video/`<br>`https://refs.video/archive?q=<query>&ai=1` | **6,711 launch & marketing films** measured **shot-by-cut** (`cuts/min`, avg shot length, first cut timestamp, beat timing, shot size/camera move, typography/color/layout, BPM & fill-in scripts). | SaaS launches, teasers, App Store previews, product demos & pacing architecture (`Product demos`, `Explainers`, `Interactive + 3D`, `Teasers`). |
| **Motif (`createmotion.io`)** | `https://createmotion.io/`<br>`https://createmotion.io/prompts/`<br>`https://createmotion.io/guides/` | **5,345 motion videos** from **3,791 creators** (904+ with source prompts). Filterable by category (`Product & UI`, `3D & Generative`, `Typography`, `Short Film`, `Explainers`) & stack (`Remotion`, `Three.js`, `Blender`, `HyperFrames`, `SVG`, `GSAP`). | Stack-specific motion techniques (GSAP, Three.js, SVG, HyperFrames, Remotion) & high-craft interaction motifs. |
| **YouMind Prompts** | `https://youmind.com/en-US/prompts` | **30,000+ free daily prompts** & curated packs: editorial watercolor/woodcut/torn-paper posters, extreme follow camera shots, product film B-roll, text-to-video & image-to-video formulas. | Generating custom hero artwork, tactile collages, textures, dynamic camera B-roll prompts (`image_gen` / `gemini-mcp` / `FreeVideo`). |
| **Motionvid** | `https://motionvid.ai/discover`<br>`https://motionvid.ai/use-cases`<br>`https://motionvid.ai/templates` | Community feed & structured use-case categories (`data-visualization-videos`, `logo-animation`, `short-form-video-hooks`, `explainer-videos`, `product-demo-videos`, `map-animation-videos`, `text-animation`). | Short-form opening hooks, infographic/map motion ideas, logo stings, and commercial pacing patterns. |
| **Moonshot (`makemoonshot.co`)** | `https://makemoonshot.co/` | Live short-form `Trends`, `Popular AI`, `AI Edits`, `Behind the Person`, `Spatial AI` & `Desi` showcases. | Zero-box behind-head serif, rotoscope color-wall swaps, 50/50 rounded split-screens & 3-tier typography. |
| **CreativeEdits.mov** | `https://www.instagram.com/creativeedits.mov/` | Viral talking-head motion-graphics benchmark. | Rotoscope depth, AE `expoOut` physics, editorial light/dark polarity cutaways, cascading card fans & 14-SFX grammar. |
| **DamnEdits Showcase** | `https://damnedits.com/` | Before/After raw-clip-to-finished-short visual looks (`poster`, `notebook`, `orbit`, `slate`, `split-screen`, `spotlight`, `velvet`, `marquee`, `paper-1`). | **Visual inspiration ONLY** (never install third-party skill or copy footage) for rotoscoped graphic poster backgrounds, tilted warm-paper speaker PiP, fluted-glass orbital arcs, feathered 50/50 split-screens & metallic slate node diagrams. |

---

## Mandatory Pre-Edit Research Protocol

Whenever a user asks to **create or edit a video** (`/script`, `/brag`, `/3d-short`, `/broll`, `/reel`, `/doc`, `/clone-style`) and wants next-level direction:

1. **Query the Library Router First:**
   ```bash
   python scripts/reference_library.py --query "<topic or visual vibe>" --category "<category>"
   ```
   *(Add `--fetch` when internet access is available to pull live entries directly via `agent-reach` / web read.)*
2. **Inspect 1–3 Fresh References (`agent-reach read <url>`):**
   - Look up relevant prompts on `promptmotion.org/prompts` or `createmotion.io/prompts/`.
   - Query `refs.video/archive?q=<short description>&ai=1` for shot-length / cut-rate targets and 1st-cut timing.
   - Pull visual texture/camera prompt vocabulary from `youmind.com/en-US/prompts` when creating AI stills, posters, or dynamic camera plates.
   - Cross-check hook & data-viz styles from `motionvid.ai/discover` and `motionvid.ai/use-cases`.
3. **Adapt & Unslop Before Rendering:**
   - Extract the **structure, rhythm, contrast, camera ease, and one signature visual moment** — tailor every color, font, word, and UI element to the user's real brand/project.
   - Pair with EditBro's `Anti-PPT Director Laws` (`modules/motion-and-engines.md`) and `unslop` / `unslop-anything` craft rules (zero purple glow spam, strict grid, real numbers, earned motion).
