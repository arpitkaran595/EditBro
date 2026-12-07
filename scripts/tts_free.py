"""Free-first voiceover generator: online neural Edge-TTS with automatic offline Piper / OS Speech fallback."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import USER_HOME, find_ffmpeg_pair, get_venv_python

USER_VOICES_DIR = USER_HOME / "voices"

DEFAULT_VOICES = {
    "en": "en-US-AndrewNeural",
    "en-in": "en-IN-PrabhatNeural",
    "hi": "hi-IN-MadhurNeural",
    "hi-f": "hi-IN-SwaraNeural",
    "hinglish": "hi-IN-MadhurNeural",
}


def synthesize_edge_tts(text: str, voice: str, out_mp3: Path, out_vtt: Path, rate: str = "+0%") -> None:
    py = get_venv_python() or sys.executable
    code = f"""
import asyncio, edge_tts
async def run():
    comm = edge_tts.Communicate({text!r}, {voice!r}, rate={rate!r})
    sub = edge_tts.SubMaker()
    with open(r"{out_mp3}", "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                sub.feed(chunk)
    with open(r"{out_vtt}", "w", encoding="utf-8") as sf:
        sf.write(sub.get_srt())
asyncio.run(run())
"""
    subprocess.run([str(py), "-c", code], check=True)


def mp3_to_wav(src_mp3: Path, dst_wav: Path) -> None:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(src_mp3), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)],
        check=True,
    )


def _srt_time_to_sec(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])


def srt_to_words_json(srt_path: Path) -> dict:
    raw = srt_path.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"\r?\n\r?\n+", raw.strip())
    words: list[dict] = []
    segments: list[dict] = []
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        if len(lines) >= 3 and "-->" in lines[1]:
            s_str, e_str = lines[1].split("-->", 1)
            s_sec, e_sec = _srt_time_to_sec(s_str), _srt_time_to_sec(e_str)
            txt = " ".join(lines[2:])
            segments.append({"start": round(s_sec, 3), "end": round(e_sec, 3), "text": txt})
            toks = txt.split()
            if toks:
                step = max(0.04, (e_sec - s_sec) / len(toks))
                for idx, tok in enumerate(toks):
                    ws = s_sec + idx * step
                    words.append({"word": tok, "start": round(ws, 3), "end": round(ws + step, 3), "prob": 1.0})
    return {"language": "tts", "segments": segments, "words": words}


def estimate_words_json_from_wav(text: str, wav_path: Path, srt_out: Path) -> dict:
    """Derive word & SRT timings proportionally from offline-synthesized WAV duration."""
    with wave.open(str(wav_path), "rb") as wf:
        dur = max(0.3, wf.getnframes() / float(max(1, wf.getframerate())))
    toks = [w for w in text.strip().split() if w]
    if not toks:
        srt_out.write_text("", encoding="utf-8")
        return {"language": "offline", "segments": [], "words": []}

    weights = [max(1, len(re.sub(r"[^\w]", "", w)) or 1) + (2 if w.endswith((".", "!", "?")) else 0) for w in toks]
    total_w = float(sum(weights))
    words: list[dict] = []
    cur = 0.05
    usable = max(0.2, dur - 0.1)
    for w, wt in zip(toks, weights):
        wdur = usable * (wt / total_w)
        words.append({"word": w, "start": round(cur, 3), "end": round(cur + wdur, 3), "prob": 1.0})
        cur += wdur

    segments: list[dict] = []
    srt_lines: list[str] = []
    for idx in range(0, len(words), 5):
        grp = words[idx : idx + 5]
        s_t, e_t = grp[0]["start"], grp[-1]["end"]
        seg_txt = " ".join(x["word"] for x in grp)
        segments.append({"start": s_t, "end": e_t, "text": seg_txt})
        def _fmt(sec: float) -> str:
            ms = int(round(sec * 1000))
            h, rem = divmod(ms, 3600000)
            m, rem = divmod(rem, 60000)
            s, ms = divmod(rem, 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        srt_lines.append(f"{len(segments)}\n{_fmt(s_t)} --> {_fmt(e_t)}\n{seg_txt}\n")
    srt_out.write_text("\n".join(srt_lines), encoding="utf-8")
    return {"language": "offline", "segments": segments, "words": words}


def synthesize_offline(text: str, out_wav: Path, rate: str = "+0%", piper_model: Path | None = None) -> str:
    """Offline fallback using Piper CLI, Windows System.Speech, macOS say, or Linux espeak-ng."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    raw_tmp = out_wav.with_suffix(".offline_raw.wav")
    engine_used = None
    try:
        # 1. Piper neural offline TTS if installed
        piper_bin = shutil.which("piper") or shutil.which("piper.exe")
        model_p = piper_model
        if not model_p and USER_VOICES_DIR.exists():
            onnx_list = sorted(USER_VOICES_DIR.glob("*.onnx"))
            model_p = onnx_list[0] if onnx_list else None
        if piper_bin and model_p and model_p.exists():
            subprocess.run([piper_bin, "--model", str(model_p), "--output_file", str(raw_tmp)], input=text, text=True, check=True)
            engine_used = f"piper:{model_p.name}"
        elif platform.system() == "Windows":
            m_rate = re.search(r"([+-]?\d+)", rate or "0")
            sapi_rate = max(-6, min(6, round(int(m_rate.group(1)) / 10))) if m_rate else 0
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$s.Rate = {sapi_rate}; "
                f"$s.SetOutputToWaveFile('{str(raw_tmp).replace(chr(39), chr(39)*2)}'); "
                "$s.Speak($env:EDITBRO_TTS_TEXT); "
                "$s.Dispose()"
            )
            env = {**os.environ, "EDITBRO_TTS_TEXT": text}
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], env=env, check=True)
            engine_used = "windows_system_speech"
        elif platform.system() == "Darwin" and shutil.which("say"):
            aiff_tmp = out_wav.with_suffix(".offline.aiff")
            subprocess.run(["say", "-o", str(aiff_tmp), text], check=True)
            raw_tmp = aiff_tmp
            engine_used = "macos_say"
        else:
            espeak = shutil.which("espeak-ng") or shutil.which("espeak")
            if espeak:
                subprocess.run([espeak, "-w", str(raw_tmp), text], check=True)
                engine_used = Path(espeak).name

        if not engine_used or not raw_tmp.exists():
            raise RuntimeError("No offline TTS backend available (install Piper/espeak-ng or connect internet for Edge-TTS).")

        mp3_to_wav(raw_tmp, out_wav)
        return engine_used
    finally:
        for p in (out_wav.with_suffix(".offline_raw.wav"), out_wav.with_suffix(".offline.aiff")):
            if p.exists():
                p.unlink()


def generate_voiceover(
    text: str,
    out_wav: Path,
    lang: str = "en",
    voice: str | None = None,
    rate: str = "+0%",
    offline: bool = False,
    piper_model: Path | None = None,
) -> dict:
    """Synthesize speech WAV + SRT + word timings with automatic offline fallback."""
    out_wav = Path(out_wav).resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    chosen_voice = voice or DEFAULT_VOICES.get(lang.lower(), "en-US-AndrewNeural")

    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    srt_path = out_wav.with_suffix(".srt")
    words_path = out_wav.with_suffix(".words.json")
    engine_label = f"edge-tts:{chosen_voice}"
    words_data: dict | None = None

    if not offline:
        try:
            synthesize_edge_tts(text, chosen_voice, tmp_mp3, srt_path, rate)
            mp3_to_wav(tmp_mp3, out_wav)
            words_data = srt_to_words_json(srt_path)
        except Exception:
            words_data = None
        finally:
            if tmp_mp3.exists():
                tmp_mp3.unlink()

    if words_data is None:
        engine_label = synthesize_offline(text, out_wav, rate=rate, piper_model=piper_model)
        words_data = estimate_words_json_from_wav(text, out_wav, srt_path)

    words_path.write_text(json.dumps(words_data, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "status": "ok",
        "engine": engine_label,
        "voice": chosen_voice,
        "wav": str(out_wav),
        "srt": str(srt_path),
        "words_json": str(words_path),
        "words": words_data.get("words", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Free neural voiceover synthesis + word timing (Edge-TTS + Offline fallback)")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Direct narration text")
    src.add_argument("--text-file", help="Path to text file")
    parser.add_argument("--lang", default="en", help="Language preset (en, en-in, hi, hi-f, hinglish)")
    parser.add_argument("--voice", help="Explicit Edge-TTS voice override")
    parser.add_argument("--rate", default="+0%", help="Speech rate offset e.g. +8% or -5%")
    parser.add_argument("--offline", action="store_true", help="Force offline synthesis (Piper / OS Speech)")
    parser.add_argument("--piper-model", help="Optional path to local Piper .onnx voice model")
    parser.add_argument("--out", required=True, help="Output WAV path")
    args = parser.parse_args()

    text = args.text if args.text else Path(args.text_file).read_text(encoding="utf-8").strip()
    res = generate_voiceover(
        text,
        Path(args.out),
        lang=args.lang,
        voice=args.voice,
        rate=args.rate,
        offline=args.offline,
        piper_model=Path(args.piper_model).resolve() if args.piper_model else None,
    )
    print(json.dumps({k: v for k, v in res.items() if k != "words"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
