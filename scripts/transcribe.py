"""Local speech-to-word-timestamp transcription via faster-whisper + offline Devanagari-to-Hinglish transliterator."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, get_venv_python

_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "अं": "an", "अः": "ah",
}
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ं": "n", "ँ": "n", "ः": "h", "़": "",
}
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "क़": "q", "ख़": "kh",
    "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f", "य़": "y",
}


def devanagari_to_roman(text: str) -> str:
    """Convert Devanagari Hindi text into readable phonetic Roman Hinglish without external libraries."""
    if not text or not re.search(r"[\u0900-\u097F]", text):
        return text
    out: list[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in _CONS:
            base = _CONS[ch]
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == "्":  # Halant suppresses inherent 'a'
                out.append(base)
                i += 2
                continue
            if nxt in _MATRAS:
                mat = _MATRAS[nxt]
                out.append(base + mat)
                i += 2
                # Handle trailing anusvara/candrabindu right after matra
                if i < n and text[i] in ("ं", "ँ"):
                    out.append("n")
                    i += 1
                continue
            # Inherent schwa 'a' except word-final consonant before space/punct
            is_word_end = (i + 1 >= n) or (text[i + 1] in " .,!?;:\n\t\"'")
            out.append(base if is_word_end else base + "a")
            i += 1
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
            i += 1
        elif ch in _MATRAS:
            out.append(_MATRAS[ch])
            i += 1
        elif ch == "्":
            i += 1
        elif ch == "।":
            out.append(".")
            i += 1
        else:
            out.append(ch)
            i += 1
    return re.sub(r"a{3,}", "aa", "".join(out))


def _format_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms_rem = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_rem:03d}"


def extract_wav(src: Path, wav_out: Path) -> Path:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found. Run `python scripts/doctor.py --auto-install`.")
    wav_out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(src), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav_out)],
        check=True,
    )
    return wav_out


def transcribe_with_faster_whisper(audio_path: Path, model_size: str, lang: str | None) -> dict:
    py = get_venv_python() or sys.executable
    lang_arg = "None" if not lang or lang in ("auto", "hinglish") else repr(lang)
    code = f"""
import json, wave
import numpy as np
from faster_whisper import WhisperModel
with wave.open(r"{audio_path}", "rb") as wf:
    pcm = wf.readframes(wf.getnframes())
    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
model = WhisperModel({model_size!r}, device="auto", compute_type="int8")
try:
    segs, info = model.transcribe(audio, language={lang_arg}, word_timestamps=True, vad_filter=True)
    segs = list(segs)
except RuntimeError as exc:
    if any(k in str(exc).lower() for k in ("cublas", "cudnn", "cuda")):
        model = WhisperModel({model_size!r}, device="cpu", compute_type="int8")
        segs, info = model.transcribe(audio, language={lang_arg}, word_timestamps=True, vad_filter=True)
        segs = list(segs)
    else:
        raise
words = []
segments = []
for s in segs:
    segments.append({{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}})
    for w in (s.words or []):
        words.append({{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "prob": round(float(w.probability), 3)}})
print(json.dumps({{"language": info.language, "duration": round(info.duration, 3), "segments": segments, "words": words}}))
"""
    res = subprocess.run([str(py), "-c", code], text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"faster-whisper failed ({res.returncode}): {res.stderr.strip() or res.stdout.strip()}")
    return json.loads(res.stdout)


def apply_hinglish_transliteration(data: dict) -> dict:
    out = json.loads(json.dumps(data))
    for seg in out.get("segments", []):
        seg["text"] = devanagari_to_roman(seg.get("text", ""))
    for w in out.get("words", []):
        w["word"] = devanagari_to_roman(w.get("word", ""))
    out["romanized_hinglish"] = True
    return out


def write_srt(segments: list[dict], srt_path: Path) -> None:
    lines = []
    for idx, seg in enumerate(segments, 1):
        lines.append(f"{idx}\n{_format_srt_time(seg['start'])} --> {_format_srt_time(seg['end'])}\n{seg['text']}\n")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate local word-level transcript JSON & SRT (supports Roman Hinglish)")
    parser.add_argument("media", help="Input audio or video file")
    parser.add_argument("--out", required=True, help="Output JSON path (e.g., work/words.json)")
    parser.add_argument("--model", default="base", help="Whisper model size (tiny, base, small, medium, large-v3)")
    parser.add_argument("--lang", default="auto", help="Language code (auto, en, hi, hinglish, etc.)")
    parser.add_argument("--hinglish", action="store_true", help="Convert any Devanagari Hindi words into Roman Hinglish captions")
    args = parser.parse_args()

    media_path = Path(args.media).resolve()
    out_json = Path(args.out).resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)

    temp_wav = out_json.parent / "_tmp_asr_16k.wav"
    try:
        extract_wav(media_path, temp_wav)
        data = transcribe_with_faster_whisper(temp_wav, args.model, args.lang)
    finally:
        if temp_wav.exists():
            temp_wav.unlink()

    if args.hinglish or args.lang == "hinglish":
        data = apply_hinglish_transliteration(data)

    out_json.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    srt_path = out_json.with_suffix(".srt")
    write_srt(data.get("segments", []), srt_path)
    print(json.dumps({"status": "ok", "words": len(data.get("words", [])), "hinglish": bool(data.get("romanized_hinglish")), "json": str(out_json), "srt": str(srt_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
