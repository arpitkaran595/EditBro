# Parameters (URL query of each template)

Machine-readable: `config/animations.json`. Lists use `|`. Brand keys (`color`, `fuente`, `archivo_fuente`) are
injected automatically from marca.json (subtitles never get the brand colour). `paleta=…` disables brand override.

| Template | Parameter | Meaning | Default (original) |
|---|---|---|---|
| all | `color` | accent colour | `#FD0000` (subtitulos `#FFFFFF`) |
| all | `fuente` | Google Font name or installed font; local file in `assets/fonts` or `~/.editbro/fonts` is used offline automatically | Helvetica Neue |
| all | `archivo_fuente` | path/URL to .ttf/.otf/.woff2 (relative paths are resolved like the original kit: `../fuentes/x.ttf`) | — |
| numero, perfil, orbita | `fondo` | `blanco` (white card) or `transparente` | `blanco` |
| numero | `numero` | the figure | `10%` |
| numero | `linea1` / `linea2` | light context line / bold key line | Spanish sample text |
| perfil | `nombre` | profile name | `Tu negocio` |
| perfil | `seguidores` | integer thousands (`100` → 100k) | `100` |
| perfil | `frase1`, `frase2`, `frase3` | intro (disappears at 1.52 s), light line, bold line | Spanish sample text |
| perfil | `idioma` *(EditBro)* | `en`/`hi` relabels UI | `es` |
| perfil | `exacto` *(EditBro)* | `1` = counter lands on the value | off |
| orbita | `titulo` | light title | `Con dinero puedes` |
| orbita | `centro` | centre emoji | 💸 |
| orbita | `frases` | up to 5 items | Spanish sample list |
| orbita | `emojis` | up to 5 emoji | 💵\|🎁\|💡\|👥\|⚠️ |
| ranking | `titulo`, `subtitulo` | texts under the tiles | `Mi ranking de IA` … |
| ranking | `logos` | subset/order of chatgpt\|claude\|gemini\|perplexity\|copilot\|anthropic (max 6) | all six |
| comentario | `texto` | typed comment | `Dime en los comentarios` |
| comentario | `foto` | avatar image path (brand `foto`) | coloured initial |
| comentario | `nombre` | initial for the avatar when no photo | `S` |
| comentario | `idioma` *(EditBro)* | `en`/`hi` relabels "Post"/"Add a comment…" | `es` |
| subtitulos | `datos` | word timings file (`palabras.js`) | — |
| subtitulos | `texto` | sample text when no `datos` | Spanish sample |
| subtitulos | `y`, `tam`, `color` | baseline Y (px), size (px), colour | 1300, 48, #FFFFFF |

## plan.json (componer.mjs interface — unchanged from the original)
```json
{ "animaciones": [ { "archivo": "animaciones/numero.html", "params": "numero=45%25&linea1=Our%20sales&linea2=grew", "inicio": 3.2 } ],
  "subtitulos": true }
```
Optional extras understood by the EditBro composer: `"palabras": "<path to palabras.js>"`, `"fps": 30`,
`"subtitulos": {"y": 1300, "tam": 48, "color": "#FFFFFF"}`, and a per-animation `"_meta"` object (ignored by
the renderer; used by reports/validation).

## marca.json
```json
{ "color": "#3B82F6", "fuente": "Inter", "archivo_fuente": "", "nombre": "Arpit Ak", "foto": "" }
```
Lookup: `--marca` → `<project>/marca.json` → `<project>/brand/marca.json` → EditBro `brand/design.json`
(`colors.accent`, `typography.body_font`, `brand_name`) → `config/marca.json` (empty = original styling).
