# Banco Sam Villaz · transcribir.py (EditBro adaptation) — word-by-word transcription with exact timestamps.
# Original usage still works:   python transcribir.py "<video>"
# Writes (in the current folder, or --out-dir): palabras.js (subtitles), palabras.json, transcripcion.txt
# plus transcripcion.json (segments + language, used by select_animations.py).
#
# Engine: faster-whisper, WhisperModel("small", device="cpu", compute_type="int8") like the original kit.
# If faster-whisper is not importable here, the script re-runs itself with EditBro's venv (~/.editbro/venv).
# Options: --model small  --lang auto|en|hi|...  --hinglish (Devanagari -> Roman Hinglish, uses EditBro's
#          transliterator)  --from-editbro <work/words.json> (convert an existing EditBro transcript, no re-ASR)
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EDITBRO_ROOT = SKILL_ROOT.parent.parent  # <editbro>/extensions/sam-villaz-animations


def editbro_venv_python() -> Path | None:
    home = Path.home() / ".editbro" / "venv"
    for cand in (home / "Scripts" / "python.exe", home / "bin" / "python"):
        if cand.exists():
            return cand
    return None


def romanizer():
    """Reuse EditBro's offline Devanagari -> Roman Hinglish transliterator when available."""
    try:
        sys.path.insert(0, str(EDITBRO_ROOT / "scripts"))
        from transcribe import devanagari_to_roman  # type: ignore
        return devanagari_to_roman
    except Exception:
        return None


def merge_number_fragments(words: list[dict]) -> list[dict]:
    """Whisper sometimes splits numbers: "100" + ",000" or "45" + "%" or "2" + ".5". Merge them (keeps real timings)."""
    import re
    out: list[dict] = []
    for w in words:
        if out and re.match(r"^[,.]\d{3}\b|^\.\d+|^%", w["w"]) and re.search(r"\d$", out[-1]["w"]):
            out[-1] = {"w": out[-1]["w"] + w["w"], "s": out[-1]["s"], "e": w["e"]}
        else:
            out.append(dict(w))
    return out


def write_outputs(words: list[dict], segments: list[dict], language: str, out_dir: Path, hinglish: bool) -> dict:
    words = merge_number_fragments(words)
    if hinglish:
        rom = romanizer()
        if rom is None:
            print("Aviso: EditBro transliterator not found; keeping original script.", file=sys.stderr)
        else:
            for w in words:
                w["w"] = rom(w["w"])
            for s in segments:
                s["text"] = rom(s["text"])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "palabras.json").write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "palabras.js").write_text("window.PALABRAS = " + json.dumps(words, ensure_ascii=False) + ";\n", encoding="utf-8")
    lines = [f"[{s['start']:6.2f} – {s['end']:6.2f}] {s['text'].strip()}" for s in segments]
    (out_dir / "transcripcion.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    meta = {"language": language, "hinglish_roman": bool(hinglish), "segments": segments, "words": len(words)}
    (out_dir / "transcripcion.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def from_editbro(path: Path) -> tuple[list[dict], list[dict], str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    words = [{"w": w["word"].strip(), "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3)}
             for w in data.get("words", []) if str(w.get("word", "")).strip()]
    segs = [{"start": round(float(s["start"]), 3), "end": round(float(s["end"]), 3), "text": s["text"].strip()}
            for s in data.get("segments", [])]
    return words, segs, data.get("language", "unknown")


def decode_with_ffmpeg(video: str):
    """Decode audio with FFmpeg to 16 kHz mono float32 (same approach as EditBro's transcribe.py). This avoids
    PyAV/faster-whisper version mismatches (e.g. 'open() got an unexpected keyword argument metadata_errors')."""
    import numpy as np  # noqa: PLC0415

    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg could not decode audio: {r.stderr.decode(errors='replace')[-300:]}")
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def run_whisper(video: str, model_size: str, lang: str | None) -> tuple[list[dict], list[dict], str]:
    from faster_whisper import WhisperModel  # noqa: PLC0415 (import here so --from-editbro works without it)

    try:
        audio = decode_with_ffmpeg(video)
    except (ImportError, FileNotFoundError):
        audio = video  # original behaviour: let faster-whisper decode the file itself
    if not isinstance(audio, str) and audio.size == 0:
        return [], [], "unknown"
    modelo = WhisperModel(model_size, device="cpu", compute_type="int8")
    partes, info = modelo.transcribe(audio, language=lang, word_timestamps=True, vad_filter=True)
    palabras, segmentos = [], []
    for p in partes:
        segmentos.append({"start": round(p.start, 3), "end": round(p.end, 3), "text": p.text.strip()})
        for w in p.words or []:
            t = w.word.strip()
            if t:
                palabras.append({"w": t, "s": round(w.start, 3), "e": round(w.end, 3)})
    return palabras, segmentos, info.language


def main() -> int:
    ap = argparse.ArgumentParser(description="Banco Sam Villaz word-level transcription (faster-whisper)")
    ap.add_argument("video", nargs="?", help="video or audio file")
    ap.add_argument("--out-dir", default=".", help="where palabras.js/json + transcripcion.txt are written")
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang", default="auto", help="auto (detect), en, hi, es, ...")
    ap.add_argument("--hinglish", action="store_true", help="Romanize Devanagari words (Hinglish subtitles)")
    ap.add_argument("--from-editbro", help="convert an existing EditBro transcribe.py JSON instead of running ASR")
    args = ap.parse_args()
    out_dir = Path(args.out_dir).resolve()

    if args.from_editbro:
        src = Path(args.from_editbro)
        if not src.exists():
            print(f"Error: transcript not found: {src}", file=sys.stderr)
            return 2
        words, segs, language = from_editbro(src)
    else:
        if not args.video:
            ap.print_usage()
            return 1
        video = Path(args.video)
        if not video.exists():
            print(f"Error: video not found: {video}", file=sys.stderr)
            return 2
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            venv = editbro_venv_python()
            if venv and Path(sys.executable).resolve() != venv.resolve() and not os.environ.get("SAM_VILLAZ_REEXEC"):
                env = dict(os.environ, SAM_VILLAZ_REEXEC="1")
                return subprocess.call([str(venv), str(Path(__file__).resolve()), *sys.argv[1:]], env=env)
            print("Error: faster-whisper is not installed. Run: python scripts/setup.py --install-python-deps", file=sys.stderr)
            return 3
        lang = None if args.lang in ("auto", "", "hinglish") else args.lang
        words, segs, language = run_whisper(str(video.resolve()), args.model, lang)

    if not words:
        print("Error: no speech detected (0 words). Nothing to subtitle or animate.", file=sys.stderr)
        write_outputs([], segs, language, out_dir, False)
        return 4
    meta = write_outputs(words, segs, language, out_dir, args.hinglish or args.lang == "hinglish")
    print(json.dumps({"status": "ok", "words": len(words), "language": meta["language"], "out_dir": str(out_dir),
                      "files": ["palabras.js", "palabras.json", "transcripcion.txt", "transcripcion.json"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
