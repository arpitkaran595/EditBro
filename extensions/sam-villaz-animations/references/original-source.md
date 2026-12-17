# Original source — provenance

**Source:** Banco Express Sam Villaz — https://bancoanimacion.samvillaz2004.workers.dev/#banco (free section "gratis").
**Retrieved:** 2026-12-16 by the EditBro agent, via plain HTTP GET of the public page scripts (no login, no paywall).

## How the code was recovered
The page loads `gratis.js?v=6`, which defines `window.GRATIS = { instalar, animaciones[6], marca, contexto, cambiar }`.
Each entry is a copy-paste prompt for Claude containing exactly one fenced code block. The blocks were extracted
programmatically (regex over the JSON string values — no HTML scraping), so there are **no HTML entities or
hyperlink artifacts**; all JS files pass `node --check`.

| File | From | Size | Status |
|---|---|---|---|
| render.mjs | `GRATIS.instalar` block 1 | 4462 B | recovered verbatim → `references/original/render.mjs` |
| componer.mjs | `GRATIS.instalar` block 2 | 5123 B | recovered verbatim |
| transcribir.py | `GRATIS.instalar` block 3 | 1201 B | recovered verbatim |
| numero.html | `animaciones[0]` | 7881 B | recovered verbatim (embeds BancoCifras font, OFL) |
| perfil.html | `animaciones[1]` | 5444 B | recovered verbatim |
| orbita.html | `animaciones[2]` | 6084 B | recovered verbatim |
| ranking.html | `animaciones[3]` | 17248 B | recovered verbatim (embeds 6 logo SVGs + BancoCifras) |
| comentario.html | `animaciones[4]` | 4541 B | recovered verbatim |
| subtitulos.html | `animaciones[5]` | 4238 B | recovered verbatim |

The full prompts (Spanish instructions) are kept in `references/original/prompts/` and a snapshot of
`gratis.js` in `references/original/gratis.js.snapshot`. Nothing was missing — no replacement templates were
invented. Fidelity was checked by rendering every template with default parameters and comparing frames with
the official demo videos (`gratis/<id>.mp4`): layout, timing and motion match; only emoji glyphs differ
(Windows Segoe UI Emoji vs Apple Color Emoji).

## Changes made in `assets/animations/` (EditBro copies)
| Template | Change | Default behaviour |
|---|---|---|
| perfil.html | optional `idioma=en|hi` relabels posts/seguidores/seguidos/Seguir/Mensaje | `es` = original |
| perfil.html | optional `exacto=1` makes the counter land exactly on `seguidores` (original reaches ~90% at 2.8 s) | off = original |
| comentario.html | optional `idioma=en|hi` relabels "Publicar" / "Agrega un comentario…" | `es` = original |
| numero, orbita, ranking, subtitulos | none | identical to original |

## Changes made to the scripts (EditBro adaptations in `scripts/`)
- Dynamic paths: templates resolve next to the plan / cwd, then the skill's `assets/animations/`. No fixed
  "Videos/Banco Sam Villaz" folder; outputs go to the EditBro project (`renders/`, `deliverables/`).
- Browser: Puppeteer if installed, otherwise EditBro's existing `playwright-core` + system Chrome/Edge
  (same Chrome flags, same `window.LETRA/READY/DUR/seek` protocol, same PNG-per-frame capture).
- Encoders kept: macOS HEVC+alpha (VideoToolbox) or ProRes 4444 for `render.mjs` (premultiplied, like the
  original); ProRes 4444 straight alpha for `componer.mjs` layers (like the original); BT.709 matrix chain kept.
- Added: error handling (missing video/plan/transcript, failed FFmpeg), `--out`, `--json`, `--fit pad`,
  identical-frame reuse (faster, pixel-identical), output trimmed to the source duration.
- `transcribir.py`: same model/settings; decodes audio with FFmpeg (works around a PyAV/faster-whisper
  incompatibility found in EditBro's venv), `--out-dir`, `--hinglish`, `--from-editbro`, writes `transcripcion.json`.

## Licensing notes
The kit is distributed free by Sam Villaz for use with CapCut/Claude; keep this attribution. The embedded
BancoCifras font is Saira Expanded ExtraBold (© The Saira Project Authors, SIL OFL 1.1). The AI logos in
`ranking.html` are trademarks of their owners — use them only to refer to those products.
