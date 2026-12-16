# Selection rules (implemented in scripts/sv_semantic.py + scripts/select_animations.py)

Priorities: **accuracy → relevance → visual clarity → storytelling → smooth timing.**

## 1. Understanding the narration
- Words (faster-whisper timestamps) → sentences (punctuation, pauses > 0.8 s, max 32 words) → clauses
  (contrast words: but/however/lekin/par/magar/balki; `;` `:`).
- Language per sentence: Devanagari → hi · Hinglish marker ratio ≥ 12 % → hinglish · else en.
- **Negation scope**: English negators (not, n't, never, no, without, …) negate the rest of their clause;
  Hindi/Hinglish negators (nahi, nahin, nhi, mat, na, नहीं) negate the whole clause (SOV order).
  Exceptions: "don't forget", "don't miss", "bhoolna mat", "not only", "no doubt".
- **Hypotheticals** (if, agar, imagine, suppose, would, might, maybe, shayad, plan to, hope, goal is…) and
  non-rhetorical questions are never presented as facts.

## 2. Per-animation analysers
| Animation | Fires when | Rejected when |
|---|---|---|
| numero | a number with %, X/times/guna, currency, or a scale (K/lakh/crore/M) **and** a metric context (sales, growth, revenue, views, badha, kamai…) | negated / hypothetical / question; years (1900–2100); durations (days, saal, mahine…); bare counts < 10 or without metric; too wide for the canvas |
| perfil | follower noun (followers, subscribers, subs, fans, audience) within 3 words after a number | negated ("I don't have…"), goal/hypothetical, value not an integer 1k–999k |
| orbita | comma-separated spoken list of ≥ 3 short items (≤ 3 words) + optional title before the first item | negated list; items are AI tools (→ ranking wins); no list cue lowers confidence |
| ranking | ≥ 2 supported AI tools in one sentence (or consecutive sentences ≤ 1.5 s apart) | < 2 supported non-negated tools; unsupported tools (Midjourney, Grok, DeepSeek…) are never drawn |
| comentario | "comment(s)", "comments mein", "reply", or tell me / let me know / batao + you/your/aap/tum/which/kya | negated CTA |

Order in `ranking`: explicit ordinals ("number one is Claude", first/second, pehla/doosra) else spoken order.
Titles: rank talk → "My AI Ranking"/"Top AI Tools"; first person + "use" → "My AI Tools"/"Tools I use"; else "AI Tools".

## 3. Parameters are extracted, not invented
- numero: `numero` = spoken figure formatted (45%, 3X, $10K, ₹5L); `linea1` = subject before the metric verb,
  `linea2` = the metric verb (or, in SOV Hindi, the verb + auxiliary after the number).
- perfil: `seguidores` = value in thousands, `frase1/2/3` = words before the number / the spoken number /
  the follower noun; `exacto=1`, `idioma=en`; `nombre` from marca.json (else neutral "Your Profile").
- orbita: `titulo` = words before item 1; `frases` = the spoken items (first 5); emojis from a keyword map.
- comentario: CTA phrases stripped from the sentence ("tell me", "in the comments", "batao"…), low-information
  words dropped if too long, "?" added for questions.
- Blank lines are sent as a single space (an empty string would make the template show its Spanish default).

## 4. Timeline
- Score threshold 0.6; candidates processed by score; one animation per sentence.
- Budget: max ≈ 1 per 7 s of video; per type: numero 3, perfil 1, orbita 2, ranking 2, comentario 1.
- Full-screen card time ≤ 45 % of the video (the first card is always allowed).
- Each template keeps its native duration (never sped up). Start window: preferred start (spoken moment −
  0.1…0.3 s) shifted by at most `lead_max`/`lag_max` (0.3–1.2 s) to avoid overlaps (≥ 1 s gap) and the video end.
  If nothing fits → skipped and listed in the report.
- Busy footage (> 0.8 hard cuts/s, FFmpeg scene score) lowers the score of overlay templates.
- Subtitles are layer 0 (under everything), from `palabras.js`, enabled by default (`--subtitles off` to skip).
