# Craft Module — Captions & Typography (`/captions`)

Captions are **30–50% of silent-autoplay retention**. Never slap default Arial yellow boxes on a video.

## Default Aspect Placement Specs (EditBro v3.0.0)
- **Vertical `9:16` (`1080×1920` default):** Bottom offset **`688px`** from bottom edge (`strip_height_px = 109px`, strip opacity **`90%`**, font **`Poppins Bold 77px`**) — keeps text cleanly above Reels UI chrome and lower hand gestures.
- **Portrait `4:5` (`1080×1350`) & Square `1:1` (`1080×1080`):** Centered inside lower inner action-safe guide (**`~14.8%`** from bottom, dark charcoal capsule pill `#18181A`, ~`48px` Poppins/Inter mixed-case white ink + golden `#FACC15` active spoken word).
- **Widescreen `16:9` (`1920×1080`):** Classic lower-third safe zone (`~8.5%` from bottom, `46px`).

## 6 Built-In Subtitle Animation Modes (`--sub-anim`)
1. `strip_banner_90` — `9:16` 109px white 90% opacity strip at `688px` bottom + Poppins Bold `77px`
2. `pill_capsule` — Charcoal semi-opaque pill (`4:5`/`1:1` default) with warm gold active spoken word
3. `pop_bounce` — Elastic spring scale-in (`118% -> 100%`) on active spoken words
4. `slide_up_fade` — Smooth upward `\move` + `\fad` line reveal
5. `karaoke_fill` — Progressive `\kf` word fill sweep
6. `word_slam` — Single kinetic word slam (`128% -> 100%`) with edge soften

## 7 Built-In EditBro Caption Style Presets

| Preset ID | Visual Signature | Best For | Safe Zone Y (1920h) |
| :--- | :--- | :--- | :--- |
| `hormozi_pop` | Heavy condensed ALL-CAPS (`Montserrat Black`/`Impact`/`Arial Black`), 1–3 words/beat, thick dark outline (`4px`), yellow/green active keyword highlight + subtle scale pop | Business Reels, aggressive hooks, tactical shorts | `1180–1380` |
| `iman_minimal` | Sleek lowercase/title-case sans, subtle weight shift or opacity highlight on active word, soft drop shadow, zero heavy boxes | Luxury, agency authority, moody cinematic reels | `1240–1410` |
| `glass_capsule` | Dark translucent rounded pill (`rgba(14,16,20,0.75)`), crisp white text + accent active word (`#FACC15` / `#00D4FF`) | 3D CGI (`Zack D` style), high-motion B-roll, tech demos | `1280–1420` |
| `hinglish_mix` | Italic serif/script lead-in (`"kyunki yeh..."`) paired with massive bold uppercase keyword (`"OVERCROWDED"`) | Hinglish/Hindi creator reels, relatable storytelling | `1160–1380` |
| `editorial_serif` | Clean sans + **gold italic serif** emphasis (`#C5A059` / `#D4A94E`), warm shadow, zero boxy bars | Warm Paper Editorial, documentaries, thoughtful podcasts | `1260–1420` |
| `typewriter_code` | Monospace (`JetBrains Mono` / `Consolas`), crisp cursor/terminal bracket, `#22C55E` or `#FACC15` accent | Developer showcases, `/brag` launches, SaaS walkthroughs | `1300–1430` |
| `cinema_sub` | Classic `16:9` bottom two-line subtitle (`42px`), crisp white `#F8FAFC` with soft `2px` shadow | Long-form YouTube documentaries, films, explainers | `920–1010` (1080h) |

## Typographic & Multilingual Rules
1. **Never Cover the Mouth or Eyes:** Inspect `contact_sheet.jpg` first. If the speaker sits low in frame, nudge `MarginV` cleanly under the chin or to the lower-safe boundary.
2. **Hinglish & Devanagari Readability:** For Romanized Hinglish (`"matlab"`, `"samjhe"`, `"paisa"`), keep standard English/Latin fonts (`Montserrat`, `Poppins`, `Inter`). For Devanagari (`हिंदी`), verify system font fallback (`Nirmala UI` on Windows, `Kohinoor Devanagari` on macOS, `Noto Sans Devanagari` on Linux) before burning ASS subtitles.
3. **Max Words & Punctuation:** Short-form captions should be **2–4 words per chunk** max (`<= 28 chars`). Never leave an orphan 1-letter word on a second line.
4. **ASS Subtitle Pitfall on Windows:** Escape colons and backslashes cleanly in FFmpeg `subtitles=` filter paths (`C\:/path/to/sub.ass` or run relative to working dir) — `edit_pipeline.py` handles this automatically across Windows/macOS/Linux!
