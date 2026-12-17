"""sam-villaz-animations · local semantic analysis of a word-timed transcript.

Pure-Python, offline, deterministic. It does NOT just match keywords: every candidate is built from
sentence/clause structure and must pass fact-preservation checks:
  * negation scope (English forward scope; Hindi/Hinglish clause-level "nahi/mat/na")
  * hypotheticals ("if", "agar", "imagine", "what if") and non-achievement questions
  * every number / list item / tool shown on screen must literally come from the narration
  * numbers with time/date units, years, and context-free counts are rejected
The host AI agent (EditBro) may still review selection_report.md and refine wording — never facts.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
REG_PATH = SKILL_ROOT / "config" / "animations.json"
BUILTIN_IDS = {"numero", "perfil", "orbita", "ranking", "comentario", "subtitulos"}
RESERVED_KEYS = {"_comment", "canvas"}


def get_registry() -> dict:
    return json.loads(REG_PATH.read_text(encoding="utf-8"))


REGISTRY = get_registry()

# --------------------------------------------------------------------------------------------- lexicons
EN_NEG = {"not", "no", "never", "dont", "don't", "doesnt", "doesn't", "didnt", "didn't", "isnt", "isn't", "wasnt",
          "wasn't", "arent", "aren't", "werent", "weren't", "cant", "can't", "cannot", "couldnt", "couldn't", "wont",
          "won't", "wouldnt", "wouldn't", "shouldnt", "shouldn't", "havent", "haven't", "hasnt", "hasn't", "hadnt",
          "hadn't", "without", "nobody", "none", "neither", "nor", "zero", "barely", "hardly"}
HI_NEG = {"nahi", "nahin", "nahee", "nai", "nhi", "mat", "na", "naa", "नहीं", "नही", "मत", "न"}
NEG_EXCEPTIONS = [r"\bdon'?t forget\b", r"\bdo not forget\b", r"\bdon'?t miss\b", r"\bbhool(na|o)? mat\b",
                  r"\bmat bhool(na|o)?\b", r"\bnot only\b", r"\bno doubt\b", r"\bnahi to\b", r"\bkya nahi\b"]
CONTRAST = {"but", "however", "although", "though", "instead", "whereas", "lekin", "par", "magar", "balki", "parantu"}
HYPO = [r"\bif\b", r"\bagar\b", r"\bimagine\b", r"\bsuppose\b", r"\bwhat if\b", r"\bmaan lo\b", r"\bsocho\b",
        r"\bwould\b", r"\bcould be\b", r"\bmight\b", r"\bmaybe\b", r"\bshayad\b", r"\bdream\b", r"\bwish\b",
        r"\bgoal is\b", r"\bwant to (reach|hit|get|make)\b", r"\bplan to\b", r"\bhope\b", r"\bpossible\b"]
FILLER_LEAD = {"so", "and", "but", "basically", "actually", "um", "uh", "toh", "to", "matlab", "like", "okay", "ok",
               "now", "well", "yaar", "bhai", "guys", "dekho", "suno", "aur", "ki", "ke", "that", "because"}
TRAIL_PREP = {"by", "of", "to", "at", "is", "was", "are", "were", "the", "a", "an", "about", "around", "approximately",
              "roughly", "se", "ka", "ki", "ke", "me", "mein", "hai", "ho", "gaya", "gayi", "for", "in", "with", "and"}

METRIC = {"sales", "sale", "revenue", "profit", "profits", "growth", "grew", "grow", "grown", "increase", "increased",
          "increases", "decrease", "decreased", "drop", "dropped", "fell", "rise", "rose", "jump", "jumped", "boost",
          "boosted", "doubled", "tripled", "conversion", "conversions", "roi", "views", "subscribers", "users",
          "customers", "clients", "engagement", "retention", "traffic", "margin", "income", "earnings", "earned",
          "earn", "made", "discount", "off", "cheaper", "faster", "productivity", "performance", "efficiency",
          "reach", "impressions", "downloads", "signups", "leads", "orders", "budget", "cost", "costs", "price",
          "saved", "save", "savings", "percent", "percentage", "rate", "kamai", "kamaya", "kamaye", "munafa",
          "badha", "badhi", "badhe", "badh", "ghata", "ghati", "ghat", "growth", "paisa", "paise", "bikri",
          "statistics", "stats", "survey", "people", "companies", "startups", "students", "businesses"}
TIME_UNITS = {"second", "seconds", "sec", "secs", "minute", "minutes", "min", "mins", "hour", "hours", "hrs", "day",
              "days", "week", "weeks", "month", "months", "year", "years", "yrs", "saal", "sal", "din", "mahine",
              "mahina", "ghante", "ghanta", "minute", "baje", "am", "pm", "o'clock", "st", "nd", "rd", "th"}
FOLLOWER_NOUNS = {"followers", "follower", "subscribers", "subscriber", "subs", "fans", "audience", "family",
                  "followers.", "folowers", "follwers"}
ACHIEVE = {"reached", "reach", "hit", "crossed", "cross", "got", "gained", "gain", "have", "has", "now", "completed",
           "complete", "touched", "pahunch", "pahuch", "pahunche", "ho", "gaye", "gye", "hogaye", "milestone", "grew",
           "celebrating", "made", "built", "became", "kiye", "kar"}
NUM_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
             "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
             "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
             "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "das": 10, "bees": 20,
             "pachas": 50, "pachaas": 50, "sau": 100}
SCALES = {"k": 1e3, "thousand": 1e3, "hazaar": 1e3, "hazar": 1e3, "hajar": 1e3, "lakh": 1e5, "lac": 1e5, "lakhs": 1e5,
          "l": 1e5, "crore": 1e7, "crores": 1e7, "cr": 1e7, "million": 1e6, "m": 1e6, "mn": 1e6, "billion": 1e9,
          "b": 1e9, "bn": 1e9}
METRIC_VERBS = {"grew", "grow", "grown", "increase", "increased", "increases", "decrease", "decreased", "drop",
                "dropped", "fell", "rise", "rose", "jump", "jumped", "boost", "boosted", "doubled", "tripled", "earned",
                "earn", "made", "saved", "save", "went", "up", "down", "kamaya", "kamaye", "badha", "badhi", "badhe", "badh",
                "ghata", "ghati", "ghat", "gira", "giri", "hua", "hui", "huye", "gayi", "gaya", "gaye", "kamai", "achieved"}
HI_AUX = {"gayi", "gaya", "gaye", "hai", "hain", "tha", "thi", "the", "hua", "hui", "huye", "ho", "chuka", "chuki", "raha", "rahi"}
COMMENT_DROP = {"kaunsa", "kaunsi", "kaun", "sa", "hai", "hain", "is", "are", "the", "really", "exactly", "bhi", "to", "toh"}
PERCENT_WORDS = {"percent", "per", "pratishat", "pratishath", "fisadi", "feesdi", "%", "प्रतिशत"}
MULT_WORDS = {"x", "times", "guna", "gunaa", "gunah"}
CURRENCY = {"₹": "₹", "rs": "₹", "rs.": "₹", "inr": "₹", "rupees": "₹", "rupee": "₹", "rupaye": "₹", "rupay": "₹",
            "$": "$", "usd": "$", "dollars": "$", "dollar": "$", "bucks": "$"}

AI_TOOLS = {  # canonical id -> aliases (normalized, space separated)
    "chatgpt": ["chatgpt", "chat gpt", "chat-gpt", "chat g p t", "chad gpt", "chatgpt's", "gpt", "gpt 4", "gpt-4",
                "gpt4", "gpt-4o", "gpt 4o", "gpt-5", "gpt5"],
    "claude": ["claude", "claud", "clode", "claude's"],
    "gemini": ["gemini", "gemini's", "jemini"],
    "perplexity": ["perplexity", "perplexity's"],
    "copilot": ["copilot", "co-pilot", "co pilot", "github copilot"],
    "anthropic": ["anthropic", "anthropic's"],
}
UNSUPPORTED_TOOLS = ["midjourney", "mid journey", "grok", "deepseek", "deep seek", "llama", "mistral", "dall-e",
                     "dalle", "runway", "canva", "notion ai", "cursor", "meta ai", "bard", "jasper", "elevenlabs",
                     "eleven labs", "sora", "leonardo", "pika", "kling", "qwen", "kimi"]
RANK_WORDS = {"best", "top", "ranking", "rank", "ranked", "favorite", "favourite", "number", "first", "second",
              "third", "winner", "sabse", "pehla", "pehle", "doosra", "dusra", "teesra", "#1"}
ORDINALS = {"first": 1, "firstly": 1, "second": 2, "secondly": 2, "third": 3, "thirdly": 3, "fourth": 4, "fifth": 5,
            "sixth": 6, "pehla": 1, "pehli": 1, "pehle": 1, "doosra": 2, "dusra": 2, "doosri": 2, "teesra": 3,
            "tisra": 3, "teesri": 3, "chautha": 4, "paanchva": 5, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5}
LIST_CUES = [r"\bhelps? (you )?with\b", r"\bhelp(s)? in\b", r"\bcan (help|do|be used|use)\b", r"\bways\b",
             r"\bbenefits?\b", r"\badvantages?\b", r"\bfeatures?\b", r"\buses?\b", r"\buse (it )?for\b",
             r"\blike\b", r"\bsuch as\b", r"\bincluding\b", r"\bthings\b", r"\bopportunit", r"\bpossibilit",
             r"\becosystem\b", r"\bfayde\b", r"\bfaayde\b", r"\btarike\b", r"\btareeke\b", r"\bkaam\b",
             r"\bke liye\b", r"\bmein\b", r"\bistemal\b", r"\bkar sakte\b", r"\bpuedes\b", r"\bcan\b"]
COUNT_CUE = re.compile(r"\b(three|four|five|3|4|5|teen|chaar|paanch)\s+(ways|benefits|things|reasons|tips|features|"
                       r"advantages|uses|tools|steps|fayde|tarike|cheezein|cheeze|baatein)\b")
CTA_STRONG = [r"\bcomments?\b", r"\bcomment (karo|kar|kijiye|karna|kare|below|down)\b", r"\bcomment box\b",
              r"\bcomment section\b", r"\breply\b", r"\bcomments? (mein|me|main)\b", r"\bnice[- ]?comment\b"]
CTA_WEAK = [r"\btell me\b", r"\blet me know\b", r"\bbatao\b", r"\bbataiye\b", r"\bbata do\b", r"\bbatana\b",
            r"\bshare your (thoughts|opinion|view)\b", r"\bwhat do you think\b", r"\bopinion do\b",
            r"\bkya lagta hai\b", r"\bdrop (a|your)\b", r"\bwrite (it|down|below)\b", r"\blikho\b"]
SECOND_PERSON = {"you", "your", "you're", "yours", "aap", "aapka", "aapki", "aapke", "tum", "tumhara", "tumhari",
                 "tumhare", "apna", "apni", "apne", "tera", "teri", "which", "what", "kaunsa", "kaunsi", "kaun", "kya"}
CTA_STRIP = [r"\b(please|plz|zaroor|zarur|jaldi|abhi|now|also|guys|bhai|yaar|dosto|friends|everyone)\b",
             r"\b(tell me|let me know|share with me)\b", r"\b(down )?below\b", r"\bin the comments?( section| box)?\b",
             r"\b(in|on|to) (the )?comments?\b", r"\bcomments? (mein|me|main|section mein)\b",
             r"\bcomment (karo|kar ke|karke|kijiye|karna|kare|karein|down|below|box mein)\b",
             r"\b(drop|write|leave|put) (it |a |your |me a )?(comment)?\b", r"\b(batao|bataiye|bata do|batana|likho)\b",
             r"\b(reply karo|opinion do)\b", r"\bcomments?\b", r"\b(do|and|so|toh|to|aur|or)\s*$", r"^\s*(and|so|toh|aur)\b"]
EMOJI_MAP = [  # (regex on lowercase item, emoji)
    (r"writ|likh|blog|copy|script", "✍️"), (r"edit|video|reel|film", "🎬"), (r"research|search|khoj|find", "🔎"),
    (r"design|art|draw|paint|image|graphic", "🎨"), (r"automat|workflow|bot|robot", "⚙️"), (r"code|coding|program|develop", "💻"),
    (r"money|paisa|pay|salary|cash|income|earn|kamai", "💵"), (r"bonus|gift|reward", "🎁"), (r"idea|opportun|creativ|innov", "💡"),
    (r"people|team|communit|audience|client|customer|log", "👥"), (r"emergenc|risk|warning|alert", "⚠️"),
    (r"market|sales|sell|growth|grow", "📈"), (r"learn|study|educat|course|padhai|teach", "📚"), (r"email|mail|message", "✉️"),
    (r"time|fast|speed|quick|jaldi", "⏱️"), (r"music|audio|song|voice|sound", "🎵"), (r"translat|language|bhasha", "🌐"),
    (r"health|fitness|gym", "💪"), (r"travel|trip", "✈️"), (r"food|cook|recipe|khana", "🍳"), (r"data|analy|chart|report", "📊"),
    (r"social|instagram|youtube|post|content", "📱"), (r"photo|camera|thumbnail", "📸"), (r"plan|schedul|calendar|organi", "🗓️"),
    (r"chat|talk|baat|conversation|support", "💬"), (r"business|company|startup|office|work|job|naukri", "💼"),
    (r"save|saving|bachat", "🐷"), (r"home|ghar|house", "🏠"), (r"secur|safe|privacy|protect", "🔒"),
]
CENTER_MAP = [(r"\bai\b|artificial|chatgpt|gpt|claude|gemini", "🤖"), (r"money|paisa|dinero|cash|rich|wealth", "💸"),
              (r"business|company|startup|brand", "💼"), (r"social|instagram|youtube|creator", "📱"),
              (r"learn|study|skill|student", "🎓"), (r"health|fitness|body", "💪"), (r"design|creative|art", "🎨"),
              (r"video|edit|content|film", "🎬"), (r"code|software|app|developer", "💻")]
HINGLISH_MARKERS = {"hai", "hain", "ka", "ki", "ke", "mein", "main", "hum", "aap", "tum", "kya", "karo", "kar", "nahi",
                    "bhi", "toh", "yeh", "ye", "woh", "wo", "mera", "meri", "mere", "apna", "batao", "kaise", "kyun",
                    "aur", "lekin", "sab", "kuch", "bahut", "accha", "acha", "raha", "rahi", "gaya", "gayi", "hoga"}


# --------------------------------------------------------------------------------------------- data types
@dataclass
class Word:
    w: str
    s: float
    e: float
    i: int = 0

    @property
    def norm(self) -> str:
        return norm_token(self.w)


@dataclass
class Sentence:
    words: list[Word]
    idx: int = 0

    @property
    def s(self) -> float:
        return self.words[0].s

    @property
    def e(self) -> float:
        return self.words[-1].e

    @property
    def text(self) -> str:
        return " ".join(w.w for w in self.words)

    @property
    def low(self) -> str:
        return " ".join(w.norm for w in self.words)


@dataclass
class Candidate:
    animation: str
    params: dict
    score: float
    anchor: float                 # spoken time of the key idea
    sentence: Sentence
    reasons: list[str] = field(default_factory=list)
    lead_max: float = 0.5         # how much earlier than the preferred start we may place it
    lag_max: float = 0.6
    preferred_start: float = 0.0
    rejected: str | None = None

    @property
    def duration(self) -> float:
        reg = get_registry()
        return float(reg[self.animation]["duration"])


# --------------------------------------------------------------------------------------------- helpers
def norm_token(t: str) -> str:
    t = unicodedata.normalize("NFKC", t).lower().strip()
    t = t.replace("’", "'").replace("‘", "'")
    return re.sub(r"^[\"'“”(\[¿¡]+|[\"'“”)\]?!.,;:…]+$", "", t)


def clean_display(t: str) -> str:
    return re.sub(r"^[\"'“”(\[¿¡]+|[\"'“”)\]?!.,;:…]+$", "", t.strip())


def ends_sentence(tok: str) -> bool:
    return bool(re.search(r"[.?!।…]+[\"'”)]*$", tok.strip()))


def detect_language(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    toks = re.findall(r"[a-z']+", text.lower())
    if toks and sum(t in HINGLISH_MARKERS for t in toks) / len(toks) >= 0.12:
        return "hinglish"
    return "en"


def cap_first(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def fit_words(words: list[str], max_chars: int, from_end: bool = False) -> str:
    """Keep whole words up to max_chars (from start or from end)."""
    seq = list(reversed(words)) if from_end else list(words)
    out: list[str] = []
    for w in seq:
        if len(" ".join(out + [w])) > max_chars:
            break
        out.append(w)
    if from_end:
        out.reverse()
    return " ".join(out)


def strip_lead(words: list[str]) -> list[str]:
    while words and norm_token(words[0]) in FILLER_LEAD:
        words = words[1:]
    return words


def strip_trail(words: list[str]) -> list[str]:
    while words and norm_token(words[-1]) in TRAIL_PREP:
        words = words[:-1]
    return words


def segment_sentences(words: list[Word], max_gap: float = 0.8, max_words: int = 32) -> list[Sentence]:
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        if nxt is None or ends_sentence(w.w) or (nxt.s - w.e) > max_gap or len(cur) >= max_words:
            out.append(Sentence(cur, len(out)))
            cur = []
    return out


def negation_mask(sent: Sentence) -> list[bool]:
    """True for words inside a negated scope. English: from negator forward until a contrast word / clause end.
    Hindi/Hinglish: a negator anywhere in a clause (SOV order) negates the whole clause."""
    toks = [w.norm for w in sent.words]
    low = " ".join(toks)
    exempt: set[int] = set()
    for pat in NEG_EXCEPTIONS:
        for m in re.finditer(pat, low):
            start_tok = low[: m.start()].count(" ")
            for j in range(start_tok, start_tok + m.group(0).count(" ") + 1):
                exempt.add(j)
    # clause boundaries: contrast words and tokens ending with , ; :
    clauses, cur = [], []
    for j, w in enumerate(sent.words):
        if toks[j] in CONTRAST and cur:
            clauses.append(cur)
            cur = []
        cur.append(j)
        if re.search(r"[;:]$", w.w.strip()):
            clauses.append(cur)
            cur = []
    if cur:
        clauses.append(cur)
    mask = [False] * len(toks)
    for cl in clauses:
        hindi_neg = any(toks[j] in HI_NEG and j not in exempt for j in cl)
        if hindi_neg:
            for j in cl:
                mask[j] = True
            continue
        on = False
        for j in cl:
            if toks[j] in EN_NEG and j not in exempt:
                on = True
            if on:
                mask[j] = True
    return mask


def is_hypothetical(sent: Sentence) -> bool:
    low = sent.low
    return any(re.search(p, low) for p in HYPO)


def is_question(sent: Sentence) -> bool:
    return sent.words[-1].w.strip().endswith("?")


def rhetorical_fact(sent: Sentence) -> bool:
    return bool(re.search(r"\b(did you know|do you know|kya aap jaante|kya aapko pata|kya tumhe pata)\b", sent.low))


# --------------------------------------------------------------------------------------------- numbers
_NUM_RE = re.compile(r"^[₹$]?\d{1,3}(?:[,]\d{2,3})+(?:\.\d+)?$|^[₹$]?\d+(?:\.\d+)?$")


def parse_number_at(toks: list[str], j: int):
    """Return (value, end_index_exclusive, kind, display, raw_tokens) for a number starting at token j, or None.
    kind: percent | mult | currency | count."""
    t = toks[j]
    cur = None
    m = re.match(r"^([₹$])?(\d[\d,]*(?:\.\d+)?)(%|x|k|m|l|cr|b|bn|mn|lakh|crore)?$", t)
    if m and re.search(r"\d", t):
        cur = m.group(1)
        try:
            val = float(m.group(2).replace(",", ""))
        except ValueError:
            return None
        suf = m.group(3)
        k = j + 1
    elif t in NUM_WORDS and t not in {"do", "char", "ek"} or (t in {"do", "char", "ek"} and j + 1 < len(toks) and (toks[j + 1] in SCALES or toks[j + 1] in PERCENT_WORDS)):
        val = float(NUM_WORDS[t])
        k = j + 1
        if k < len(toks) and toks[k] in NUM_WORDS and NUM_WORDS[toks[k]] < 10 and val >= 20 and val % 10 == 0:
            val += NUM_WORDS[toks[k]]
            k += 1
        if k < len(toks) and toks[k] in ("hundred", "sau"):
            val *= 100
            k += 1
        suf = None
    else:
        return None
    if j > 0 and toks[j - 1] in CURRENCY and not cur:
        cur = CURRENCY[toks[j - 1]]
    kind, display_suffix, scale = "count", "", 1.0
    if suf == "%":
        kind = "percent"
    elif suf == "x":
        kind = "mult"
    elif suf:
        scale = SCALES.get(suf, 1.0)
    # following words
    if k < len(toks) and toks[k] in SCALES and toks[k] not in {"m", "b", "l"} and suf is None:
        scale = SCALES[toks[k]]
        suf = toks[k]
        k += 1
    if k < len(toks) and kind == "count" and toks[k] == "per" and k + 1 < len(toks) and toks[k + 1] == "cent":
        kind = "percent"
        k += 2
    elif k < len(toks) and toks[k] in PERCENT_WORDS and toks[k] != "per" and kind == "count":
        kind = "percent"
        k += 1
    elif k < len(toks) and toks[k] in MULT_WORDS and kind == "count":
        kind = "mult"
        k += 1
    if k < len(toks) and toks[k] in CURRENCY and not cur:
        cur = CURRENCY[toks[k]]
        k += 1
    if cur and kind == "count":
        kind = "currency"
    return {"value": val, "scale": scale, "suffix": suf, "end": k, "kind": kind, "currency": cur,
            "unit_after": toks[k] if k < len(toks) else ""}


def fmt_num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else (f"{v:.2f}".rstrip("0").rstrip("."))


def display_number(n: dict) -> str:
    v, suf = n["value"], (n["suffix"] or "")
    if n["kind"] == "percent":
        return f"{fmt_num(v)}%"
    if n["kind"] == "mult":
        return f"{fmt_num(v)}X"
    unit = {"k": "K", "thousand": "K", "hazaar": "K", "hazar": "K", "hajar": "K", "million": "M", "m": "M", "mn": "M",
            "billion": "B", "b": "B", "bn": "B", "lakh": "L", "lac": "L", "lakhs": "L", "l": "L", "crore": "Cr",
            "crores": "Cr", "cr": "Cr"}.get(suf, "")
    return f"{n['currency'] or ''}{fmt_num(v)}{unit}"


GLYPH_W = {"0": 310, "1": 181, "2": 285, "3": 286, "4": 307, "5": 293, "6": 313, "7": 268, "8": 320, "9": 313, "%": 390,
           "X": 321, "x": 264, "+": 231, "-": 168, ".": 143, ",": 143, "$": 245, "K": 320, "k": 268, "M": 405, "m": 392,
           " ": 121, "₹": 212, "L": 212, "C": 275, "r": 127, "B": 300}


def numero_width(s: str) -> int:
    return sum(GLYPH_W.get(c, 320) for c in s)


def find_numbers(sent: Sentence) -> list[dict]:
    toks = [w.norm for w in sent.words]
    found, j = [], 0
    while j < len(toks):
        n = parse_number_at(toks, j)
        if n:
            n["start"] = j
            found.append(n)
            j = n["end"]
        else:
            j += 1
    return found


def is_year_or_time(n: dict) -> bool:
    if n["kind"] in ("percent", "mult"):
        return False
    if n["kind"] == "count" and n["scale"] == 1 and 1900 <= n["value"] <= 2100 and float(n["value"]).is_integer():
        return True
    return n["unit_after"] in TIME_UNITS


# --------------------------------------------------------------------------------------------- analyzers
def _neg_any(mask: list[bool], a: int, b: int) -> bool:
    return any(mask[a:b])


def analyze_numero(sent: Sentence, lang: str) -> list[Candidate]:
    out = []
    mask = negation_mask(sent)
    toks = [w.norm for w in sent.words]
    disp = [clean_display(w.w) for w in sent.words]
    has_metric = any(t in METRIC for t in toks)
    for n in find_numbers(sent):
        a, b = n["start"], n["end"]
        c = Candidate("numero", {}, 0.0, sent.words[a].s, sent)
        if is_year_or_time(n):
            continue
        if n["kind"] == "count" and n["scale"] == 1 and not has_metric:
            continue  # bare count without a metric context ("I have 2 kids")
        if n["kind"] == "count" and n["scale"] == 1 and n["value"] < 10:
            continue
        if _neg_any(mask, a, b) or _neg_any(mask, max(0, a - 3), a):
            c.rejected = "negated statement"
        elif is_hypothetical(sent):
            c.rejected = "hypothetical / conditional statement"
        elif is_question(sent) and not rhetorical_fact(sent):
            c.rejected = "question, not a stated fact"
        numero = display_number(n)
        if numero_width(numero) > REGISTRY["numero"]["limits"]["numero_glyph_width_max"]:
            c.rejected = c.rejected or f"'{numero}' is too wide for the numero template (would overflow 1080 px)"
        # lines: subject (light) + verb / metric (bold)
        before = strip_trail(strip_lead(disp[:a]))
        raw_after = [w for w in disp[b:] if w]
        after = strip_trail(raw_after)
        verb_k = next((k for k in range(len(before) - 1, -1, -1) if norm_token(before[k]) in METRIC_VERBS), None)
        verb_after = next((k for k in range(min(len(raw_after), 4)) if norm_token(raw_after[k]) in METRIC_VERBS), None)
        if verb_k is not None and verb_k > 0:
            l1 = before[:verb_k]
            l2 = strip_trail(before[verb_k:])
        elif verb_after is not None and before:   # Hindi/Hinglish SOV: "sales 40 percent badh gayi"
            l1 = before
            end = verb_after + 1
            while end < len(raw_after) and end < verb_after + 3 and norm_token(raw_after[end]) in HI_AUX:
                end += 1
            l2 = raw_after[:end]
        else:
            l1, l2 = before, after[:3]
        if not l2 and after:
            l2 = after[:3]
        lim = REGISTRY["numero"]["limits"]
        linea1 = fit_words(l1, lim["linea1_chars"], from_end=True)
        linea2 = fit_words(l2, lim["linea2_chars"])
        score = 0.5 + (0.2 if n["kind"] in ("percent", "mult", "currency") else 0.0) + (0.15 if has_metric else 0.0)
        score += 0.1 if len(sent.words) <= 16 else 0.0
        c.score = round(min(score, 0.95), 3)
        c.params = {"numero": numero, "linea1": cap_first(linea1) or " ", "linea2": linea2 or " "}
        c.reasons = [f"number '{' '.join(disp[a:b])}' ({n['kind']}) stated as a fact", "metric context" if has_metric else "unit implies metric"]
        c.preferred_start = max(0.0, sent.words[a].s - 0.15)
        c.lead_max, c.lag_max = 0.4, 0.5
        out.append(c)
    return out


def analyze_perfil(sent: Sentence, lang: str) -> list[Candidate]:
    toks = [w.norm for w in sent.words]
    if not any(t in FOLLOWER_NOUNS for t in toks):
        return []
    mask = negation_mask(sent)
    disp = [clean_display(w.w) for w in sent.words]
    out = []
    for n in find_numbers(sent):
        a, b = n["start"], n["end"]
        foll = next((k for k in range(b, min(len(toks), b + 4)) if toks[k] in FOLLOWER_NOUNS), None)
        if foll is None:
            continue
        total = n["value"] * n["scale"]
        c = Candidate("perfil", {}, 0.0, sent.words[a].s, sent)
        k_val = total / 1000.0
        lim = REGISTRY["perfil"]["limits"]
        if _neg_any(mask, a, foll + 1) or _neg_any(mask, max(0, a - 4), a):
            c.rejected = "negated statement (e.g. 'I don't have ...')"
        elif is_hypothetical(sent):
            c.rejected = "hypothetical / goal, not an achievement"
        elif is_question(sent) and not rhetorical_fact(sent):
            c.rejected = "question, not a stated fact"
        elif not (lim["seguidores_min_k"] <= k_val <= lim["seguidores_max_k"]) or not float(k_val).is_integer():
            c.rejected = f"{fmt_num(total)} followers cannot be shown in the template's integer 'k' format"
        achieve = any(t in ACHIEVE for t in toks)
        pre = strip_trail(strip_lead(disp[:a]))
        mid = disp[a:b]
        post = disp[b:foll + 1]
        c.params = {
            "seguidores": str(int(k_val)) if float(k_val).is_integer() else fmt_num(k_val),
            "frase1": fit_words(pre, lim["frase_chars"], from_end=True) or " ",
            "frase2": fit_words(mid, lim["frase_chars"]) or " ",
            "frase3": fit_words(post, lim["frase3_chars"]) or " ",
            "exacto": "1",
            "idioma": "es" if lang == "es" else "en",
        }
        c.params["frase1"] = cap_first(c.params["frase1"])
        c.score = round(0.75 + (0.1 if achieve else 0.0), 3)
        c.reasons = [f"follower count '{' '.join(disp[a:foll + 1])}' stated", "achievement verb" if achieve else "audience context"]
        c.preferred_start = max(0.0, sent.s - 0.1)
        c.anchor = sent.words[a].s
        c.lead_max, c.lag_max = 0.3, 0.6
        out.append(c)
    return out


def _emoji_for(text: str, table, default: str) -> str:
    low = text.lower()
    for pat, em in table:
        if re.search(pat, low):
            return em
    return default


def analyze_orbita(sent: Sentence, lang: str) -> list[Candidate]:
    disp = [w.w.strip() for w in sent.words]
    chunks, cur = [], []
    for j, t in enumerate(disp):
        cur.append(j)
        if t.endswith(","):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    if len(chunks) < 3:
        return []
    mask = negation_mask(sent)
    conj = {"and", "or", "aur", "ya", "&", "plus", "y", "e"}
    mids = chunks[1:-1]
    if not mids or any(len(c) > 3 for c in mids):
        return []
    # last chunk: optional conjunction + item (<=3 words, stop at prepositions)
    last = [j for j in chunks[-1]]
    if last and norm_token(disp[last[0]]) in conj:
        last = last[1:]
    stop = {"in", "for", "with", "mein", "me", "ke", "ki", "ka", "and", "using", "through", "se", "sab", "all", "bhi"}
    last_item = []
    for j in last:
        if norm_token(disp[j]) in stop or len(last_item) >= 3:
            break
        last_item.append(j)
        if re.search(r"[.?!]$", disp[j]):
            break
    if not last_item:
        return []
    item_len = max(1, round(sum(len(c) for c in mids) / len(mids)))
    first = chunks[0]
    item1 = first[-item_len:]
    if norm_token(disp[item1[0]]) in conj | {"with", "like", "for"} and len(item1) > 1:
        item1 = item1[1:]
    title_idx = first[: len(first) - len(item1)]
    items_idx = [item1] + [[j for j in c if norm_token(disp[j]) not in conj] for c in mids] + [last_item]
    items_idx = [c for c in items_idx if c]
    low = sent.low
    c = Candidate("orbita", {}, 0.0, sent.words[items_idx[0][0]].s, sent)
    if len(items_idx) < 3:
        return []
    if any(mask[j] for c_ in items_idx for j in c_) or any(mask[j] for j in title_idx):
        c.rejected = "list is negated"
    elif is_hypothetical(sent):
        c.rejected = "hypothetical list"
    truncated = len(items_idx) > 5
    items_idx = items_idx[:5]
    lim = REGISTRY["orbita"]["limits"]
    items = [cap_first(fit_words([clean_display(disp[j]) for j in c_], lim["item_chars"])) for c_ in items_idx]
    if any(not it for it in items):
        return []
    title_words = strip_lead([clean_display(disp[j]) for j in title_idx])
    titulo = cap_first(fit_words(title_words, lim["titulo_chars"], from_end=True))
    cue = any(re.search(p, low) for p in LIST_CUES) or bool(COUNT_CUE.search(low))
    c.params = {
        "titulo": titulo or " ",
        "centro": _emoji_for(" ".join(title_words) + " " + low, CENTER_MAP, "✨"),
        "frases": "|".join(items),
        "emojis": "|".join(_emoji_for(it, EMOJI_MAP, "✨") for it in items),
    }
    c.score = round(min(0.6 + 0.07 * (len(items) - 3) + (0.12 if cue else -0.15) + (0.05 if titulo else -0.1), 0.92), 3)
    c.reasons = [f"spoken list of {len(items)} items" + (" (first 5 kept)" if truncated else ""), "list cue" if cue else "no list cue (lower confidence)"]
    tool_items = sum(1 for c_ in items_idx if any(" ".join(norm_token(disp[j]) for j in c_) in al for al in AI_TOOLS.values()))
    if tool_items >= 2:
        c.score = round(c.score - 0.3, 3)
        c.reasons.append("items are AI tools -> ranking is the better fit")
    t_title = sent.words[title_idx[0]].s if title_idx else sent.words[items_idx[0][0]].s
    c.preferred_start = max(0.0, t_title - 0.1)
    c.anchor = t_title
    c.lead_max, c.lag_max = 0.3, 0.8
    return [c]


def find_tools(sent: Sentence):
    toks = [w.norm for w in sent.words]
    hits, unsupported = [], []
    j = 0
    while j < len(toks):
        matched = False
        for span in (3, 2, 1):
            if j + span > len(toks):
                continue
            phrase = " ".join(toks[j:j + span])
            for tid, aliases in AI_TOOLS.items():
                if phrase in aliases:
                    hits.append((tid, j, j + span))
                    j += span
                    matched = True
                    break
            if matched:
                break
            if phrase in UNSUPPORTED_TOOLS:
                unsupported.append(phrase)
                j += span
                matched = True
                break
        if not matched:
            j += 1
    return hits, unsupported


def analyze_ranking(sents: list[Sentence], lang: str) -> list[Candidate]:
    """sents = one sentence or a short run of consecutive sentences that all mention tools."""
    hits_all, unsupported, negated = [], [], []
    for s in sents:
        mask = negation_mask(s)
        hits, uns = find_tools(s)
        unsupported += uns
        for tid, a, b in hits:
            if any(mask[a:b]):
                negated.append(tid)
            else:
                hits_all.append((tid, s, a))
    order, seen = [], set()
    for tid, s, a in hits_all:
        if tid not in seen and tid not in negated:
            seen.add(tid)
            order.append((tid, s, a))
    if len(order) + len(set(negated)) + len(unsupported) < 2:
        return []
    first_s = sents[0]
    c = Candidate("ranking", {}, 0.0, order[0][1].words[order[0][2]].s if order else first_s.s, first_s)
    low = " ".join(s.low for s in sents)
    if len(order) < 2:
        c.rejected = "fewer than 2 supported, non-negated AI tools" + (f" (unsupported: {', '.join(sorted(set(unsupported)))})" if unsupported else "")
    elif any(is_hypothetical(s) for s in sents):
        c.rejected = "hypothetical statement"
    # explicit ordinal ranking: "number one is Claude", "first ChatGPT, second Gemini"
    ranked = {}
    for tid, s, a in order:
        toks = [w.norm for w in s.words]
        window = toks[max(0, a - 4): a + 4]
        for k, t in enumerate(window):
            if t in ORDINALS:
                ranked[tid] = ORDINALS[t]
            elif t == "number" and k + 1 < len(window) and (window[k + 1] in NUM_WORDS or window[k + 1].isdigit()):
                ranked[tid] = NUM_WORDS.get(window[k + 1], int(window[k + 1]) if window[k + 1].isdigit() else 9)
    ids = [t for t, _, _ in order]
    explicit = len(ranked) >= 2
    if explicit:
        ids.sort(key=lambda t: ranked.get(t, 99))
    first_person = bool(re.search(r"\b(i|my|me|mera|meri|mere|main|mai|hum|we|our)\b", low))
    uses = bool(re.search(r"\b(use|uses|using|used|istemal|use karta|use karti|use karte)\b", low))
    rank_talk = explicit or any(t in RANK_WORDS for t in low.split())
    if rank_talk:
        titulo, sub = ("My AI Ranking", "in my order") if first_person else ("Top AI Tools", "as ranked in this video")
    elif first_person and uses:
        titulo, sub = "My AI Tools", "Tools I use"
    else:
        titulo, sub = "AI Tools", "mentioned in this video"
    c.params = {"titulo": titulo, "subtitulo": sub, "logos": "|".join(ids[:6])}
    c.score = round(min(0.72 + 0.05 * (len(ids) - 2) + (0.08 if explicit else 0.0), 0.95), 3)
    c.reasons = [f"{len(ids)} supported AI tools mentioned in spoken order" + (" (explicit ranking)" if explicit else "")]
    if unsupported:
        c.reasons.append(f"unsupported logos skipped: {', '.join(sorted(set(unsupported)))}")
    if negated:
        c.reasons.append(f"negated tools excluded: {', '.join(sorted(set(negated)))}")
    c.preferred_start = max(0.0, c.anchor - 0.2)
    c.lead_max, c.lag_max = 0.3, 0.8
    return [c]


def analyze_comentario(sent: Sentence, lang: str) -> list[Candidate]:
    low = sent.low
    strong = any(re.search(p, low) for p in CTA_STRONG)
    weak = any(re.search(p, low) for p in CTA_WEAK)
    second = any(t in SECOND_PERSON for t in low.split())
    if not (strong or (weak and second)):
        return []
    mask = negation_mask(sent)
    c = Candidate("comentario", {}, 0.0, sent.s, sent)
    cta_idx = [j for j, w in enumerate(sent.words) if re.match(r"comment|batao|reply|tell|let", w.norm)]
    if cta_idx and any(mask[j] for j in cta_idx):
        c.rejected = "negated call to action"
    text = " ".join(clean_display(w.w) for w in sent.words)
    t = text
    for pat in CTA_STRIP:
        t = re.sub(pat, " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" ,.-")
    t = re.sub(r"\b(hai|hain|h)$", "", t, flags=re.I).strip()
    lim = REGISTRY["comentario"]["limits"]["texto_chars"] + (2 if lang != "es" else 0)  # "Post" is shorter than "Publicar"
    question = bool(re.search(r"\b(your|you|aapka|aapki|tumhara|tumhari|which|what|kaunsa|kaunsi|kya|kaun|favou?rite)\b", t, re.I)) or text.endswith("?")
    if not t:
        t = fit_words([clean_display(w.w) for w in sent.words], lim - 1)
        question = False
    words_t = t.split()
    if len(t) > lim - (1 if question else 0):   # drop low-information words before truncating
        words_t = [w for w in words_t if norm_token(w) not in COMMENT_DROP] or words_t
    t = fit_words(words_t, lim - (1 if question else 0))
    texto = cap_first(t) + ("?" if question and not t.endswith("?") else "")
    c.params = {"texto": texto, "idioma": "es" if lang == "es" else "en"}
    c.score = round(0.8 + (0.1 if strong else 0.0), 3)
    c.reasons = ["explicit comment call-to-action" if strong else "audience question (tell me / batao)"]
    c.preferred_start = max(0.0, sent.s - 0.3)
    c.anchor = sent.s
    c.lead_max, c.lag_max = 1.2, 0.6
    return [c]


LEARNED_CATEGORY_CUES = {
    "typography": [r"\b(secret|truth|mistake|rule|lesson|never forget|remember|real reason|changed everything|game changer|most important|stop doing|listen|here is why|yeh sach hai|sabse bada|yaad rakho|asli wajah)\b"],
    "hook": [r"\b(stop doing|wait a second|watch this|did you know|nobody tells you|real secret|real luxury|biggest mistake|listen closely|suno|ruko|kya aapko pata)\b"],
    "emphasis": [r"\b(important|crucial|real reason|truth|secret|breakthrough|massive|critical|zaroori|asli)\b"],
    "quote": [r"\b(said|quote|remember|rule|principle|motto|mantra|kehte hain|kahawat)\b"],
    "callout": [r"\b(pro tip|warning|remember|hack|shortcut|bonus|dhyan do|tip hai)\b"],
    "stat": [r"\b(\d+%|\d+x|percent|growth|revenue|profit|sales|roi|views|subscribers|kamai|munafa|badha)\b"],
    "counter": [r"\b(\d+%|\d+x|\d+\s*(k|thousand|lakh|crore|million)|reached|crossed|grew|views|users)\b"],
    "map": [r"\b(country|countries|city|cities|travel|route|flight|location|india|usa|dubai|london|tokyo|delhi|mumbai|goa|world|global|shehar|desh)\b"],
    "location": [r"\b(in|from|to|at)\s+[A-Z][a-z]+|\b(country|city|travel|location|place|route|map)\b"],
    "workflow": [r"\b(workflow|pipeline|step by step|how it works|automated|end to end|process hai)\b"],
    "myth_vs_fact": [r"\b(people think|most people think|the truth is|myth|actually wrong|stop believing|log sochte hain)\b"],
    "radar": [r"\b(target audience|find clients|reach people|looking for clients|searching for|discover)\b"],
    "grid": [r"\b(four pillars|three pillars|key elements|main types|core skills)\b"],
    "chapter": [r"\b(step (one|two|three|1|2|3)|rule (one|two|three|1|2|3)|number (one|two|three|1|2|3)|pehla step|doosra step)\b"],
    "diagram": [r"\b(funnel|blueprint|architecture|framework|roadmap|marketing funnel)\b"],
    "comparison": [r"\b(versus|\bvs\b|old way|new way|difference between|compared to)\b"],
    "badges": [r"\b(depends on|comes down to|two things|three things|key pillars)\b"],
    "keyword_cta": [r"\b(comment the word|drop the word|send it to you|dm you|bhej dunga)\b"],
    "notification": [r"\b(got a message|notifications|new client|payment received|dm aaya)\b"],
    "dock": [r"\b(apps i use|editing apps|my stack|best tools|types of ads)\b"],
}


def analyze_learned(sent: Sentence, lang: str, reg: dict) -> list[Candidate]:
    """Evaluate all enabled learned animations in config/animations.json using semantic context + triggers."""
    out: list[Candidate] = []
    mask = negation_mask(sent)
    low = sent.low
    disp = [clean_display(w.w) for w in sent.words]
    if is_hypothetical(sent):
        return []
    # Skip sentences that are purely negated (except explicit "don't forget / never forget" emphasis)
    neg_ratio = sum(mask) / max(1, len(mask))

    for aid, spec in reg.items():
        if aid in BUILTIN_IDS or aid in RESERVED_KEYS or not isinstance(spec, dict) or "template" not in spec:
            continue
        if not spec.get("enabled", True) or spec.get("draft", False):
            continue
        cat = str(spec.get("category", "motion_graphic")).lower()
        kws = [str(k).lower() for k in (spec.get("keywords") or [])]
        trigs = [str(t).lower() for t in (spec.get("semantic_triggers") or [])]
        ctxs = [str(x).lower() for x in (spec.get("contexts") or [])]
        all_phrases = [p for p in kws + trigs + ctxs if p]

        reasons: list[str] = []
        score = 0.0
        # 1) Direct phrase / semantic trigger match in spoken text
        matched_phrases = [p for p in all_phrases if re.search(rf"\b{re.escape(p)}\b", low)]
        if matched_phrases:
            score += min(0.45, 0.25 + 0.1 * (len(matched_phrases) - 1))
            reasons.append(f"matches triggers: {', '.join(matched_phrases[:3])}")
        # 2) Category-level semantic cues
        cat_pats = LEARNED_CATEGORY_CUES.get(cat, [])
        cat_hit = any(re.search(p, low) for p in cat_pats)
        if cat_hit:
            score += 0.35
            reasons.append(f"fits {cat} semantic context")
        # 3) Hook position bonus (first sentence of video for hook/typography categories)
        if sent.idx == 0 and cat in ("hook", "typography", "emphasis") and 3 <= len(sent.words) <= 14 and (cat_hit or matched_phrases):
            score += 0.15
            reasons.append("opening hook sentence")
        # 4) Punchy short statement bonus for typography/emphasis/callout
        if cat in ("typography", "emphasis", "callout", "quote") and 3 <= len(sent.words) <= 12 and (cat_hit or matched_phrases):
            score += 0.12
            reasons.append("concise punchy statement")
        # 5) Number requirement if stat/counter category
        nums = find_numbers(sent)
        if cat in ("stat", "counter"):
            if not nums:
                continue
            score += 0.2
            reasons.append(f"contains figure {display_number(nums[0])}")

        if score <= 0.0:
            continue

        prio = float(spec.get("priority", 1.0))
        score = round(min(0.94, score * prio), 3)
        c = Candidate(aid, {}, score, sent.s, sent, reasons=reasons)
        if neg_ratio > 0.6 and not re.search(r"\b(never forget|don'?t forget|most important)\b", low):
            c.rejected = "negated statement"

        # Fill supported parameters strictly from spoken words (never invent)
        supported = set(spec.get("parameters") or [])
        lim = spec.get("limits") or {}
        clean_words = strip_lead([w for w in disp if w])
        params: dict[str, str] = {}
        if "texto" in supported:
            max_c = int(lim.get("texto_chars", 36))
            params["texto"] = cap_first(fit_words(clean_words, max_c)) or cap_first(fit_words(disp, max_c))
        if "titulo" in supported:
            max_c = int(lim.get("titulo_chars", 28))
            params["titulo"] = cap_first(fit_words(clean_words[:4], max_c))
        if "subtitulo" in supported:
            max_c = int(lim.get("subtitulo_chars", 42))
            rest = clean_words[4:] if "titulo" in supported and len(clean_words) > 4 else clean_words
            params["subtitulo"] = cap_first(fit_words(rest, max_c)) or " "
        if "linea1" in supported:
            mid = max(1, len(clean_words) // 2)
            params["linea1"] = cap_first(fit_words(clean_words[:mid], int(lim.get("linea1_chars", 28)))) or " "
        if "linea2" in supported:
            mid = max(1, len(clean_words) // 2)
            params["linea2"] = fit_words(clean_words[mid:], int(lim.get("linea2_chars", 24))) or " "
        if "numero" in supported and nums:
            params["numero"] = display_number(nums[0])
        elif "numero" in supported and cat == "chapter":
            m_ch = re.search(r"\b(1|2|3|4|5|one|two|three|four|five|pehla|doosra|teesra)\b", low)
            ch_map = {"one": "01", "two": "02", "three": "03", "four": "04", "five": "05", "pehla": "01", "doosra": "02", "teesra": "03"}
            if m_ch:
                raw_n = m_ch.group(1)
                params["numero"] = ch_map.get(raw_n, f"0{raw_n}" if raw_n.isdigit() and len(raw_n) == 1 else raw_n)
        if "palabra" in supported and cat == "keyword_cta":
            m_kw = re.search(r'(?:comment|drop|type)\s+(?:the\s+word\s+)?["\']?([A-Za-z0-9]+)["\']?', sent.text, re.I)
            if m_kw and m_kw.group(1).lower() not in {"below", "down", "here", "this", "your", "me", "in"}:
                kw = m_kw.group(1).upper()[:14]
                params["palabra"] = kw
                params["titulo"] = f'Comment "{kw}"'
                c.score = round(min(0.95, c.score + 0.2), 3)
        if "pasos" in supported or "items" in supported or "badges" in supported or "nodos" in supported:
            # Extract comma/colon/and separated spoken items if present
            txt_for_list = sent.text.split(":")[-1] if ":" in sent.text else " ".join(clean_words)
            raw_parts = [p.strip(" .?!") for p in re.split(r",|\band\b|\baur\b", txt_for_list) if p.strip()]
            short_parts = [cap_first(fit_words(p.split(), 18)) for p in raw_parts if 1 <= len(p.split()) <= 4]
            if len(short_parts) >= 2:
                key_list = next(k for k in ("pasos", "items", "badges", "nodos") if k in supported)
                params[key_list] = "|".join(short_parts[:4])
                if "emojis" in supported:
                    params["emojis"] = "|".join(_emoji_for(it, EMOJI_MAP, "✨") for it in short_parts[:4])
        if "texto1" in supported and "texto2" in supported and cat == "myth_vs_fact":
            parts = re.split(r"\b(but|however|actually|lekin|par)\b", " ".join(clean_words), maxsplit=1, flags=re.I)
            if len(parts) >= 3:
                params["texto1"] = cap_first(fit_words(parts[0].split(), 26))
                params["texto2"] = cap_first(fit_words(parts[2].split(), 26))
        if "izq_titulo" in supported and "der_titulo" in supported and cat == "comparison":
            parts = re.split(r"\b(vs|versus|instead of|compared to)\b", " ".join(clean_words), maxsplit=1, flags=re.I)
            if len(parts) >= 3:
                params["izq_titulo"] = cap_first(fit_words(parts[0].split()[-2:], 16))
                params["der_titulo"] = cap_first(fit_words(parts[2].split()[:2], 16))

        # Verify required parameters are populated
        missing_req = [r for r in (spec.get("required") or []) if not str(params.get(r, "")).strip()]
        if missing_req:
            continue
        c.params = params
        c.preferred_start = max(0.0, sent.s - 0.1)
        c.lead_max, c.lag_max = 0.4, 0.6
        out.append(c)
    return out


def analyze(sentences: list[Sentence], lang_hint: str | None = None) -> list[Candidate]:
    reg = get_registry()
    cands: list[Candidate] = []
    k = 0
    while k < len(sentences):
        s = sentences[k]
        lang = lang_hint or detect_language(s.text)
        per = analyze_perfil(s, lang) if reg.get("perfil", {}).get("enabled", True) else []
        cands += per
        perfil_nums = {c.anchor for c in per}
        if reg.get("numero", {}).get("enabled", True):
            cands += [c for c in analyze_numero(s, lang) if c.anchor not in perfil_nums or c.rejected]
        if reg.get("orbita", {}).get("enabled", True):
            cands += analyze_orbita(s, lang)
        if reg.get("comentario", {}).get("enabled", True):
            cands += analyze_comentario(s, lang)
        # ranking: merge consecutive sentences that each mention a tool (<= 1.5 s apart)
        if reg.get("ranking", {}).get("enabled", True):
            run = [s]
            while k + len(run) < len(sentences):
                nxt = sentences[k + len(run)]
                if find_tools(run[-1])[0] and find_tools(nxt)[0] and nxt.s - run[-1].e <= 1.5:
                    run.append(nxt)
                else:
                    break
            cands += analyze_ranking(run, lang)
        # Dynamic learned animations from config/animations.json
        cands += analyze_learned(s, lang, reg)
        k += 1
    # apply priority multipliers to built-in animations too
    for c in cands:
        if c.animation in BUILTIN_IDS:
            prio = float(reg.get(c.animation, {}).get("priority", 1.0))
            if prio != 1.0:
                c.score = round(min(0.98, c.score * prio), 3)
    # de-duplicate candidates produced from overlapping runs
    seen, uniq = set(), []
    for c in cands:
        key = (c.animation, round(c.anchor, 2), json.dumps(c.params, sort_keys=True, ensure_ascii=False))
        if key not in seen:
            seen.add(key)
            uniq.append(c)
    return uniq


def words_from_json(data) -> list[Word]:
    items = data if isinstance(data, list) else data.get("words", [])
    out: list[Word] = []
    for x in items:
        w = str(x.get("w", x.get("word", ""))).strip()
        if not w:
            continue
        s, e = float(x.get("s", x.get("start", 0))), float(x.get("e", x.get("end", 0)))
        # Whisper may split numbers ("100" + ",000", "45" + "%"): merge, keeping real timings
        if out and re.match(r"^[,.]\d{3}\b|^\.\d+|^%", w) and re.search(r"\d$", out[-1].w):
            out[-1] = Word(out[-1].w + w, out[-1].s, e, out[-1].i)
            continue
        out.append(Word(w, s, e, len(out)))
    return out


def words_from_text(text: str, start: float = 0.5, step: float = 0.36) -> list[Word]:
    """Synthetic timings (tests / dry runs only — never used for real videos)."""
    out, t = [], start
    for i, tok in enumerate(text.split()):
        out.append(Word(tok, round(t, 3), round(t + step - 0.06, 3), i))
        t += step + (0.35 if ends_sentence(tok) else 0.0)
    return out
