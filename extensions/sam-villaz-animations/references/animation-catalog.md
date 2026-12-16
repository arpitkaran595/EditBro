# Animation catalog

All templates: 1080×1920, 30 fps default, driven by `window.seek(t)`; `window.DUR` = length.
"Card" = full-screen white background by default (`fondo=transparente` makes it an overlay).

| id | Name | Dur | Layer | Shows | Best for |
|---|---|---|---|---|---|
| numero | Giant number | 3.0 s | card | huge skewed gradient number + light line + bold line | %, growth, revenue, multipliers (3X), $/K/M figures |
| perfil | Social profile | 2.8 s | card | Instagram-style profile, follower counter (k), 3 phrases | follower / subscriber milestones (1k–999k) |
| orbita | Orbit | 6.5 s | card | title, centre emoji disc, up to 5 orbiting emoji + bold phrases | spoken lists of 3–5 benefits/uses/features |
| ranking | AI ranking | 3.0 s | overlay (top) | numbered tiles 1..N with pixel logos, title + subtitle | 2–6 AI tools mentioned (spoken order or explicit rank) |
| comentario | Comment bar | 5.0 s | overlay (bottom) | reactions bar, typing comment, heart | "comment below", "tell me…", "batao…" CTAs |
| subtitulos | Thin subtitles | whole video | subtitles (y=1300) | 1–3 word groups, thin white, black outline, rise + unblur | word-level captions in any language |

## Reveal timing inside each template (seconds from its start)
- numero: number 0.0 · linea1 0.63 (word by word, 0.2 s) · linea2 1.55 · exit blur last 0.12 s
- perfil: frase1 0.0–1.52 · frase2 1.52 · frase3 2.0 · counter 1k → value
- orbita: titulo 0.1 · items 1.2 / 2.6 / 3.2 / 4.2 / 5.4 · ring grows 0.75–1.6
- ranking: tiles 0.16 + 0.07·i · logos 0.52 + 0.07·i · titulo 0.2 · subtitulo 0.3
- comentario: card 0–0.35 · typing 0.9–2.4 · heart 3.3–4.2
- subtitulos: each word rises 50 px over 0.5 s, blur 5→0 px over 0.26 s; group shown until next group starts

## Known template limitations (respected by the selector)
- numero: BancoCifras subset covers `0-9 % X x + - . , $ K k M m`; ₹, L, Cr use the fallback font. Strings wider
  than ~1015 px of glyph advance (e.g. `100%`, `99.9%`) overflow → skipped.
- perfil: follower value is an integer in thousands with a `k` suffix; "posts 45" and "seguidos 67" are
  decorative constants of the original design.
- orbita: max 5 items; long items (> 22 chars) may run past the edges.
- ranking: only the 6 bundled logos; tiles are always numbered 1..N.
- comentario: ~24–26 visible characters in the input field.
