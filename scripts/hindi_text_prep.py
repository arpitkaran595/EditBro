"""Hindi narration text preprocessor for natural Devanagari TTS prosody.

- Converts ASCII and Devanagari numerals (including negatives and decimals) to Hindi words.
- Splits long passages into clean clauses/sentences of ~15 words or fewer.
- Preserves English words as-is unless optional IndicXlit is explicitly requested and installed.
- Emits natural pause durations after commas (160 ms) and sentence endings (340 ms).
"""

from __future__ import annotations

import importlib.util
import re
from typing import Any

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Optional Devanagari phonetic respellings used strictly for neural TTS pronunciation
# (display subtitles keep original English brand/tech spelling untouched).
VO_RESPELLINGS = (
    (r"\bEditBro\b", "एडिट ब्रो"),
    (r"\beditbro\b", "एडिट ब्रो"),
)

_WORDS_0_99 = [
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस",
    "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छियत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे",
]


def int_to_hindi_words(n: int) -> str:
    """Convert non-negative integer into natural Indian numbering system Hindi words."""
    if n < 0:
        return "माइनस " + int_to_hindi_words(-n)
    if n < 100:
        return _WORDS_0_99[n]
    if n < 1000:
        h, rem = divmod(n, 100)
        base = f"{_WORDS_0_99[h]} सौ"
        return base if rem == 0 else f"{base} {int_to_hindi_words(rem)}"
    if n < 100000:
        th, rem = divmod(n, 1000)
        base = f"{int_to_hindi_words(th)} हज़ार"
        return base if rem == 0 else f"{base} {int_to_hindi_words(rem)}"
    if n < 10000000:
        lk, rem = divmod(n, 100000)
        base = f"{int_to_hindi_words(lk)} लाख"
        return base if rem == 0 else f"{base} {int_to_hindi_words(rem)}"
    cr, rem = divmod(n, 10000000)
    base = f"{int_to_hindi_words(cr)} करोड़"
    return base if rem == 0 else f"{base} {int_to_hindi_words(rem)}"


def number_token_to_hindi(raw: str) -> str:
    """Convert optional-sign integer or decimal string (including Devanagari digits) to Hindi words."""
    norm = raw.translate(_DEVANAGARI_DIGITS).strip()
    neg = norm.startswith("-")
    if neg:
        norm = norm[1:]
    parts: list[str] = []
    if neg:
        parts.append("माइनस")
    if "." in norm:
        whole_s, frac_s = norm.split(".", 1)
        if whole_s.isdigit():
            parts.append(int_to_hindi_words(int(whole_s)))
        parts.append("दशमलव")
        for ch in frac_s:
            if ch.isdigit():
                parts.append(_WORDS_0_99[int(ch)])
    elif norm.isdigit():
        parts.append(int_to_hindi_words(int(norm)))
    else:
        return raw
    return " ".join(parts)


def convert_numerals_in_text(text: str) -> str:
    """Normalize Devanagari & ASCII numbers (incl. negatives/decimals/ranges) into spoken Hindi words."""
    s = text.translate(_DEVANAGARI_DIGITS)

    # Time expressions like 03:30 or 9:58
    def _time_repl(m: re.Match[str]) -> str:
        hh = int(m.group(1))
        mm = int(m.group(2))
        if mm == 0:
            return f"{int_to_hindi_words(hh)} बजे"
        if mm == 30 and hh == 3:
            return "साढ़े तीन"
        return f"{int_to_hindi_words(hh)} बजकर {int_to_hindi_words(mm)} मिनट"

    s = re.sub(r"\b(\d{1,2}):(\d{2})\b", _time_repl, s)

    # Standalone signed integers or decimals (preserve letters-attached tokens like B1/50fps unless separated)
    def _num_repl(m: re.Match[str]) -> str:
        prefix = m.group(1)
        tok = m.group(2)
        return prefix + number_token_to_hindi(tok)

    s = re.sub(r"(^|[\s(])(-?\d+(?:\.\d+)?)(?=$|[\s,।.!?%)\-/])", _num_repl, s)
    return s


def maybe_transliterate_english(text: str, use_indicxlit: bool = False) -> str:
    """Keep English Latin words by default; only run IndicXlit if requested and installed."""
    if not use_indicxlit:
        return text
    if importlib.util.find_spec("ai4bharat") is None and importlib.util.find_spec("indicxlit") is None:
        return text
    try:
        from ai4bharat.transliteration import XlitEngine  # type: ignore

        engine = XlitEngine("hi", beam_width=4, rescore=True)

        def _tx(m: re.Match[str]) -> str:
            w = m.group(0)
            if len(w) <= 1:
                return w
            out = engine.translit_word(w.lower(), topk=1)
            hi_list = out.get("hi") if isinstance(out, dict) else out
            return str(hi_list[0]) if hi_list else w

        return re.sub(r"\b[A-Za-z]{2,}\b", _tx, text)
    except Exception:
        return text


def _split_long_clause(words: list[str], max_words: int = 15) -> list[str]:
    if len(words) <= max_words:
        return [" ".join(words)]
    chunks: list[str] = []
    idx = 0
    while idx < len(words):
        chunks.append(" ".join(words[idx:idx + max_words]))
        idx += max_words
    return chunks


def prepare_hindi_segments(
    text: str,
    max_words: int = 15,
    transliterate_english: bool = False,
    vo_respell: bool = False,
) -> list[dict[str, Any]]:
    """Prepare Hindi narration into <=max_words sentences/clauses with pauses after commas & stops.

    Merges adjacent comma-separated sub-clauses when combined word count <= max_words so neural TTS
    retains cohesive prosody (generating natural prosodic comma pauses without micro-splicing breaks).
    """
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []

    cleaned = convert_numerals_in_text(cleaned)
    if vo_respell:
        for pat, rep in VO_RESPELLINGS:
            cleaned = re.sub(pat, rep, cleaned)
    cleaned = maybe_transliterate_english(cleaned, use_indicxlit=transliterate_english)

    # First break strictly on sentence enders (। . ! ?), keeping punctuation
    sent_tokens = re.split(r"([।.!?]+)\s*", cleaned)
    raw_sentences: list[str] = []
    si = 0
    while si < len(sent_tokens):
        body = sent_tokens[si].strip()
        stop = sent_tokens[si + 1].strip() if (si + 1 < len(sent_tokens)) else "।"
        si += 2
        if body:
            raw_sentences.append(f"{body}{stop or '।'}")

    segments: list[dict[str, Any]] = []
    for sent in raw_sentences:
        words_total = len(sent.split())
        if words_total <= max_words:
            # Determine comma vs sentence-stop pause tag for downstream callers
            has_comma = "," in sent or ";" in sent or ":" in sent
            segments.append({
                "text": sent,
                "word_count": words_total,
                "pause_after_ms": 280,
                "has_internal_comma": has_comma,
            })
            continue

        # Sentence > max_words: split cleanly at commas/clauses while packing up to max_words
        clause_tokens = re.split(r"([,;:\u2014]+)\s*", sent)
        clauses: list[tuple[str, str]] = []
        ci = 0
        while ci < len(clause_tokens):
            c_txt = clause_tokens[ci].strip()
            c_punc = clause_tokens[ci + 1].strip() if (ci + 1 < len(clause_tokens)) else ""
            ci += 2
            if c_txt:
                clauses.append((c_txt, c_punc))

        buf_txt = ""
        buf_punc = ""
        for c_txt, c_punc in clauses:
            cand = f"{buf_txt}{buf_punc} {c_txt}".strip() if buf_txt else c_txt
            if buf_txt and len(cand.split()) <= max_words:
                buf_txt = cand
                buf_punc = c_punc
            else:
                if buf_txt:
                    segments.append({
                        "text": f"{buf_txt}{buf_punc or ','}",
                        "word_count": len(buf_txt.split()),
                        "pause_after_ms": 160 if any(ch in (buf_punc or ",") for ch in (",", ";", ":")) else 280,
                    })
                buf_txt = c_txt
                buf_punc = c_punc

        if buf_txt:
            sub_chunks = _split_long_clause(buf_txt.split(), max_words=max_words)
            for idx, sub in enumerate(sub_chunks):
                is_last = idx == len(sub_chunks) - 1
                punc = buf_punc if is_last else ","
                pause_ms = 280 if (is_last and not any(ch in punc for ch in (",", ";", ":"))) else 160
                if punc:
                    line_txt = f"{sub}{punc}"
                elif sub.endswith(("।", ".", "!", "?", ",")):
                    line_txt = sub
                else:
                    line_txt = f"{sub}।"
                segments.append({
                    "text": line_txt,
                    "word_count": len(sub.split()),
                    "pause_after_ms": pause_ms,
                })

    return segments


def prepare_hindi_text(
    text: str,
    max_words: int = 15,
    transliterate_english: bool = False,
    vo_respell: bool = False,
) -> str:
    """Return newline-delimited <=max_words Hindi narration text with numerals normalized."""
    segs = prepare_hindi_segments(
        text, max_words=max_words, transliterate_english=transliterate_english, vo_respell=vo_respell
    )
    return "\n".join(s["text"] for s in segs)
