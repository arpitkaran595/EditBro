"""Unified Hindi/Multilingual Voiceover Engine Registry & Adapter.

Provides one clean interface:
    synthesize(text, voice_id, style, out_wav)

Engine fallback order:
    elevenlabs (if ELEVENLABS_API_KEY set & quota available) -> indic_parler -> indicf5 (if installed) -> edge-tts -> offline fallback

Outputs strict mono 48 kHz PCM WAV compatible with audio_master.py 50 Hz ducking & LUFS mastering.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hindi_text_prep
import tts_free
from _common import REPO_ROOT, USER_HOME, find_ffmpeg_pair, get_venv_python

logger = logging.getLogger("editbro.voice_engine")
if not logger.handlers:
    h = logging.StreamHandler(sys.stderr)
    h.setFormatter(logging.Formatter("[voice_engine] %(levelname)s: %(message)s"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

VENVS_DIR = USER_HOME / "venvs"
SRC_DIR = USER_HOME / "src"
DEFAULT_HF_HOME = USER_HOME / "hf_cache"
VOICE_PATHS_FILE = USER_HOME / "voice_paths.json"


def get_voice_storage_dirs() -> dict[str, Path]:
    """Resolve isolated voice venvs, source checkouts, and HF cache paths (honoring ~/.editbro/voice_paths.json)."""
    venvs_d = VENVS_DIR
    src_d = SRC_DIR
    hf_d = DEFAULT_HF_HOME
    if VOICE_PATHS_FILE.exists():
        try:
            cfg = json.loads(VOICE_PATHS_FILE.read_text(encoding="utf-8-sig"))
            if cfg.get("venvs_dir"):
                venvs_d = Path(cfg["venvs_dir"])
            if cfg.get("src_dir"):
                src_d = Path(cfg["src_dir"])
            if cfg.get("hf_home"):
                hf_d = Path(cfg["hf_home"])
        except Exception:
            pass
    if os.environ.get("EDITBRO_HF_HOME"):
        hf_d = Path(os.environ["EDITBRO_HF_HOME"])
    return {
        "venvs_dir": venvs_d,
        "parler_venv": venvs_d / "indic_parler",
        "indicf5_venv": venvs_d / "indicf5",
        "src_dir": src_d,
        "hf_home": hf_d,
    }


def _parler_venv_dir() -> Path:
    return get_voice_storage_dirs()["parler_venv"]


def _indicf5_venv_dir() -> Path:
    return get_voice_storage_dirs()["indicf5_venv"]


LAUNCH_VOICE_CONFIG_PATH = REPO_ROOT / "voices" / "launch_voice.json"
USER_DEFAULT_VOICE_PATH = USER_HOME / "default_voice.json"

INDIC_PARLER_MODEL_ID = "ai4bharat/indic-parler-tts"
INDICF5_MODEL_ID = "ai4bharat/IndicF5"

INDIC_PARLER_HINDI_SPEAKERS = ("Rohit", "Divya", "Aman", "Rani")

STYLE_PROMPTS = {
    "calm cinematic": (
        "{speaker} speaks in a calm, composed, grounded cinematic tone with clear articulation, "
        "moderate pace, steady pitch, and close studio-clean recording with no background noise."
    ),
    "energetic friend": (
        "{speaker} speaks like an energetic, expressive friend with crisp slightly fast pacing, "
        "natural warmth, bright inflection, and close studio-clean recording with no background noise."
    ),
    "warm explainer": (
        "{speaker} speaks in a warm, friendly, conversational explainer tone with clear diction, "
        "unhurried cadence, gentle expressivity, and studio-clean close recording with no noise."
    ),
}

ENGINE_ORDER = ("elevenlabs", "indic_parler", "indicf5", "edge-tts", "offline")

# Default multilingual ElevenLabs voice ID (Rachel / multilingual_v2; user can override via ELEVENLABS_VOICE_ID or voice_id)
DEFAULT_ELEVENLABS_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"
ELEVENLABS_NAMED_VOICES = {
    "rachel": "21m00Tcm4TlvDq8ikWAM",
    "adam": "pNInz6obpgDQGcFmaJgB",
    "antoni": "ErXwobaYiN019PkySvjV",
    "bella": "EXAVITQu4vr4xnSDxMaL",
    "josh": "TxGEqnHWrfWFTfGW9XjX",
}


def get_elevenlabs_api_key() -> str | None:
    key = (os.environ.get("ELEVENLABS_API_KEY") or "").strip()
    return key or None


def get_elevenlabs_quota(api_key: str | None = None, timeout: int = 8) -> dict[str, Any] | None:
    """Query ElevenLabs remaining monthly character credits without exposing the key."""
    key = api_key or get_elevenlabs_api_key()
    if not key:
        return None
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/user/subscription",
        headers={"xi-api-key": key, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        used = int(data.get("character_count", 0))
        limit = int(data.get("character_limit", 0))
        return {
            "tier": data.get("tier", "unknown"),
            "character_count": used,
            "character_limit": limit,
            "remaining_characters": max(0, limit - used),
        }
    except Exception:
        return None


def _venv_python_for(venv_dir: Path) -> Path | None:
    cand = (venv_dir / "Scripts" / "python.exe") if os.name == "nt" else (venv_dir / "bin" / "python")
    return cand if cand.exists() else None


def is_indic_parler_installed() -> bool:
    py = _venv_python_for(_parler_venv_dir())
    if not py:
        return False
    res = subprocess.run(
        [str(py), "-c", "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('parler_tts') and importlib.util.find_spec('torch') else 1)"],
        capture_output=True,
    )
    return res.returncode == 0


def is_indicf5_installed() -> bool:
    py = _venv_python_for(_indicf5_venv_dir())
    if not py:
        return False
    res = subprocess.run(
        [str(py), "-c", "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('f5_tts') or importlib.util.find_spec('indicf5') else 1)"],
        capture_output=True,
    )
    return res.returncode == 0


def build_parler_description(speaker: str, style: str) -> str:
    clean_spk = (speaker or "Rohit").strip() or "Rohit"
    key = (style or "calm cinematic").strip().lower()
    tpl = STYLE_PROMPTS.get(key)
    if tpl:
        return tpl.format(speaker=clean_spk)
    return (
        f"{clean_spk} speaks in a {style} tone with natural clear Hindi articulation, "
        "close studio-clean microphone quality, and zero background noise."
    )


def load_voice_config(prefer_launch_file: bool = True) -> dict[str, Any]:
    """Read locked project voice (voices/launch_voice.json) or user default (~/.editbro/default_voice.json)."""
    candidates = (
        [LAUNCH_VOICE_CONFIG_PATH, USER_DEFAULT_VOICE_PATH]
        if prefer_launch_file
        else [USER_DEFAULT_VOICE_PATH, LAUNCH_VOICE_CONFIG_PATH]
    )
    for p in candidates:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
    return {}


def save_user_default_voice(
    speaker_name: str,
    style_description: str = "calm cinematic",
    engine: str = "indic_parler",
    seed: int = 42,
    speed: float = 1.0,
) -> Path:
    """Persist user-level default Hindi voice preference in ~/.editbro/default_voice.json."""
    USER_HOME.mkdir(parents=True, exist_ok=True)
    data = {
        "engine": engine,
        "speaker_name": speaker_name,
        "style_description": style_description,
        "seed": int(seed),
        "speed": float(speed),
    }
    USER_DEFAULT_VOICE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return USER_DEFAULT_VOICE_PATH


def save_launch_voice(
    speaker_name: str,
    style_description: str,
    engine: str = "indic_parler",
    seed: int = 42,
    speed: float = 1.0,
    path: Path | None = None,
) -> Path:
    """Lock the launch voice specification cleanly to voices/launch_voice.json."""
    target = path or LAUNCH_VOICE_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "engine": engine,
        "speaker_name": speaker_name,
        "style_description": style_description,
        "seed": int(seed),
        "speed": float(speed),
    }
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def _normalize_to_mono_48k_wav(src_wav: Path, dst_wav: Path, speed: float = 1.0) -> float:
    """Standardize any audio output strictly to mono 48 kHz PCM s16le WAV (+ optional bounded atempo speed)."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found; run `python scripts/doctor.py --auto-install`.")
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    clamped_spd = max(0.92, min(1.08, float(speed)))
    filters = ["aformat=sample_rates=48000:channel_layouts=mono"]
    if abs(clamped_spd - 1.0) > 0.005:
        filters.insert(0, f"atempo={clamped_spd:.4f}")
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error",
            "-i", str(src_wav),
            "-af", ",".join(filters),
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(dst_wav),
        ],
        check=True,
    )
    with wave.open(str(dst_wav), "rb") as wf:
        return round(wf.getnframes() / float(max(1, wf.getframerate())), 3)


def get_hf_token() -> str | None:
    """Read HF_TOKEN from environment (checking Windows User Environment on nt if process env predates setx)."""
    tok = os.environ.get("HF_TOKEN")
    if tok:
        return tok.strip()
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                val, _ = winreg.QueryValueEx(key, "HF_TOKEN")
                if isinstance(val, str) and val.strip():
                    return val.strip()
        except OSError:
            pass
    return None


def _run_indic_parler_batch(
    jobs: list[dict[str, Any]],
    *,
    hf_home: str | None = None,
) -> dict[str, Any]:
    paths = get_voice_storage_dirs()
    py = _venv_python_for(paths["parler_venv"])
    if not py or not is_indic_parler_installed():
        raise RuntimeError(
            "Indic Parler-TTS is not installed in isolated voice venv. Run `python scripts/doctor.py --voices`."
        )
    token = get_hf_token()
    if not token:
        logger.info("HF_TOKEN env var not set; gated Hugging Face repos require HF_TOKEN after accepting model card terms.")

    worker = REPO_ROOT / "scripts" / "_parler_worker.py"
    with tempfile.TemporaryDirectory(prefix="editbro_parler_") as td:
        job_file = Path(td) / "jobs.json"
        job_file.write_text(json.dumps({"model_id": INDIC_PARLER_MODEL_ID, "jobs": jobs}, ensure_ascii=False), encoding="utf-8")
        env = dict(os.environ)
        env["HF_HOME"] = hf_home or str(paths["hf_home"])
        if token:
            env["HF_TOKEN"] = token
        res = subprocess.run([str(py), str(worker), "--batch-json", str(job_file)], env=env, capture_output=True, text=True)
        if res.returncode != 0:
            err_tail = (res.stderr or res.stdout or "").strip()[-600:]
            raise RuntimeError(f"indic_parler failed (rc={res.returncode}): {err_tail}")
        for line in reversed(res.stdout.strip().splitlines()):
            line = line.strip()
            if line.startswith("{"):
                return json.loads(line)
        raise RuntimeError(f"Unexpected indic_parler output: {res.stdout[-300:]}")


def _synth_indic_parler(
    text: str,
    voice_id: str,
    style: str,
    out_wav: Path,
    *,
    seed: int = 42,
    speed: float = 1.0,
    use_hindi_prep: bool = True,
    hf_home: str | None = None,
    **_: Any,
) -> dict[str, Any]:
    segments = (
        hindi_text_prep.prepare_hindi_segments(text, max_words=15, vo_respell=True)
        if use_hindi_prep
        else [{"text": text, "pause_after_ms": 200}]
    )
    desc = style if ("speaks" in style.lower() or "voice" in style.lower()) else build_parler_description(voice_id, style)
    with tempfile.TemporaryDirectory(prefix="editbro_p_raw_") as td:
        raw_wav = Path(td) / "raw.wav"
        meta = _run_indic_parler_batch(
            [{"text": text, "segments": segments, "description": desc, "raw_wav": str(raw_wav), "seed": seed, "speed": 1.0}],
            hf_home=hf_home,
        )
        dur = _normalize_to_mono_48k_wav(raw_wav, out_wav, speed=speed)
        r0 = (meta.get("results") or [{}])[0]
        return {
            "engine": "indic_parler",
            "speaker": voice_id,
            "style": style,
            "duration_sec": dur,
            "elapsed_sec": r0.get("elapsed_sec"),
            "device": meta.get("device"),
        }


def _synth_indicf5(
    text: str,
    voice_id: str,
    style: str,
    out_wav: Path,
    *,
    ref_audio: Path | str | None = None,
    ref_text: str | None = None,
    speed: float = 1.0,
    use_hindi_prep: bool = True,
    **_: Any,
) -> dict[str, Any]:
    py = _venv_python_for(_indicf5_venv_dir())
    if not py or not is_indicf5_installed():
        raise RuntimeError("IndicF5 is not installed in isolated indicf5 venv.")
    if not ref_audio or not Path(ref_audio).exists() or not ref_text:
        raise RuntimeError("IndicF5 requires permitted --ref-audio (3-10s clip) and --ref-text transcript.")

    prep_txt = hindi_text_prep.prepare_hindi_text(text, max_words=15) if use_hindi_prep else text
    with tempfile.TemporaryDirectory(prefix="editbro_f5_") as td:
        raw_wav = Path(td) / "f5.wav"
        code = (
            "import os, soundfile as sf; "
            "from transformers import AutoModel; "
            f"tok = os.environ.get('HF_TOKEN') or None; "
            f"m = AutoModel.from_pretrained({INDICF5_MODEL_ID!r}, trust_remote_code=True, token=tok); "
            f"aud = m({prep_txt!r}, ref_audio_path={str(ref_audio)!r}, ref_text={str(ref_text)!r}); "
            "aud = aud / 32768.0 if getattr(aud, 'dtype', None) == 'int16' else aud; "
            f"sf.write({str(raw_wav)!r}, aud, 24000)"
        )
        env = dict(os.environ)
        tok = get_hf_token()
        if tok:
            env["HF_TOKEN"] = tok
        env["HF_HOME"] = str(get_voice_storage_dirs()["hf_home"])
        res = subprocess.run([str(py), "-c", code], env=env, capture_output=True, text=True)
        if res.returncode != 0 or not raw_wav.exists():
            raise RuntimeError(f"indicf5 failed: {(res.stderr or res.stdout)[-400:]}")
        dur = _normalize_to_mono_48k_wav(raw_wav, out_wav, speed=speed)
        return {"engine": "indicf5", "speaker": voice_id or "cloned_ref", "style": style, "duration_sec": dur}


def _synth_edge_tts(
    text: str,
    voice_id: str,
    style: str,
    out_wav: Path,
    *,
    speed: float = 1.0,
    use_hindi_prep: bool = True,
    **_: Any,
) -> dict[str, Any]:
    prep_txt = hindi_text_prep.prepare_hindi_text(text, max_words=15) if use_hindi_prep else text
    voice_map = {
        "rohit": "hi-IN-MadhurNeural",
        "aman": "hi-IN-MadhurNeural",
        "divya": "hi-IN-SwaraNeural",
        "rani": "hi-IN-SwaraNeural",
    }
    chosen_edge = voice_map.get((voice_id or "").lower(), voice_id if "Neural" in (voice_id or "") else "hi-IN-MadhurNeural")
    pct = int(round((max(0.92, min(1.08, speed)) - 1.0) * 100))
    rate_str = f"{pct:+d}%"
    with tempfile.TemporaryDirectory(prefix="editbro_edge_") as td:
        tmp_mp3 = Path(td) / "edge.mp3"
        tmp_srt = Path(td) / "edge.srt"
        tmp_wav = Path(td) / "edge.wav"
        tts_free.synthesize_edge_tts(prep_txt, chosen_edge, tmp_mp3, tmp_srt, rate=rate_str)
        tts_free.mp3_to_wav(tmp_mp3, tmp_wav)
        dur = _normalize_to_mono_48k_wav(tmp_wav, out_wav, speed=1.0)
        return {"engine": "edge-tts", "speaker": chosen_edge, "style": style, "duration_sec": dur}


def _synth_offline(
    text: str,
    voice_id: str,
    style: str,
    out_wav: Path,
    *,
    speed: float = 1.0,
    use_hindi_prep: bool = True,
    **_: Any,
) -> dict[str, Any]:
    prep_txt = hindi_text_prep.prepare_hindi_text(text, max_words=15) if use_hindi_prep else text
    with tempfile.TemporaryDirectory(prefix="editbro_off_") as td:
        raw_wav = Path(td) / "off.wav"
        backend = tts_free.synthesize_offline(prep_txt, raw_wav)
        dur = _normalize_to_mono_48k_wav(raw_wav, out_wav, speed=speed)
        return {"engine": "offline", "backend": backend, "speaker": voice_id or "os", "style": style, "duration_sec": dur}


def _synth_elevenlabs(
    text: str,
    voice_id: str,
    style: str,
    out_wav: Path,
    *,
    speed: float = 1.0,
    **_: Any,
) -> dict[str, Any]:
    """Synthesize via ElevenLabs API (free 10k chars/month tier) and auto-fallback when quota is exhausted."""
    api_key = get_elevenlabs_api_key()
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY not set")

    needed_chars = len(text.strip())
    quota = get_elevenlabs_quota(api_key)
    if quota is not None and quota["character_limit"] > 0 and quota["remaining_characters"] < needed_chars:
        raise RuntimeError(
            f"ElevenLabs monthly quota exhausted (remaining {quota['remaining_characters']} < needed {needed_chars} chars)"
        )

    raw_vid = (voice_id or "").strip()
    env_vid = (os.environ.get("ELEVENLABS_VOICE_ID") or "").strip()
    if raw_vid.lower() in ELEVENLABS_NAMED_VOICES:
        el_voice_id = ELEVENLABS_NAMED_VOICES[raw_vid.lower()]
    elif len(raw_vid) >= 16 and raw_vid.isalnum():
        el_voice_id = raw_vid
    elif env_vid:
        el_voice_id = env_vid
    else:
        el_voice_id = DEFAULT_ELEVENLABS_VOICE_ID

    payload = json.dumps({
        "text": text,
        "model_id": os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }).encode("utf-8")

    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice_id}",
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            audio_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        raise RuntimeError(f"ElevenLabs HTTP {exc.code}: {body or exc.reason}") from exc

    with tempfile.TemporaryDirectory(prefix="editbro_el_") as td:
        raw_mp3 = Path(td) / "el.mp3"
        raw_mp3.write_bytes(audio_bytes)
        dur = _normalize_to_mono_48k_wav(raw_mp3, out_wav, speed=speed)
        return {
            "engine": "elevenlabs",
            "speaker": el_voice_id,
            "style": style,
            "duration_sec": dur,
            "remaining_characters": (
                max(0, quota["remaining_characters"] - needed_chars) if quota else None
            ),
        }


ENGINE_REGISTRY: dict[str, Callable[..., dict[str, Any]]] = {
    "elevenlabs": _synth_elevenlabs,
    "indic_parler": _synth_indic_parler,
    "indicf5": _synth_indicf5,
    "edge-tts": _synth_edge_tts,
    "offline": _synth_offline,
}


def synthesize(
    text: str,
    voice_id: str | None = None,
    style: str | None = None,
    out_wav: Path | str = "voice.wav",
    *,
    seed: int | None = None,
    speed: float | None = None,
    preferred_engine: str | None = None,
    ref_audio: Path | str | None = None,
    ref_text: str | None = None,
    use_hindi_prep: bool = True,
    hf_home: str | None = None,
) -> dict[str, Any]:
    """Synthesize speech to mono 48 kHz WAV via registered engine chain with transparent fallback."""
    cfg = load_voice_config(prefer_launch_file=True)
    eff_voice = (
        cfg.get("speaker_name") or cfg.get("voice_id") or "Rohit"
        if (not voice_id or voice_id in ("locked", "default"))
        else voice_id
    )
    eff_style = (
        cfg.get("style_description") or cfg.get("style") or "calm cinematic"
        if (not style or style in ("locked", "default"))
        else style
    )
    eff_seed = int(cfg.get("seed", 42) if seed is None else seed)
    eff_speed = float(cfg.get("speed", 1.0) if speed is None else speed)
    eff_engine = preferred_engine or cfg.get("engine")

    order = list(ENGINE_ORDER)
    if eff_engine != "elevenlabs" and not get_elevenlabs_api_key() and "elevenlabs" in order:
        order.remove("elevenlabs")
    if eff_engine and eff_engine in order:
        order.remove(eff_engine)
        order.insert(0, eff_engine)

    out_path = Path(out_wav).resolve()
    attempts: list[dict[str, str]] = []
    t0 = time.perf_counter()

    for eng_name in order:
        fn = ENGINE_REGISTRY[eng_name]
        try:
            res = fn(
                text,
                eff_voice,
                eff_style,
                out_path,
                seed=eff_seed,
                speed=eff_speed,
                ref_audio=ref_audio,
                ref_text=ref_text,
                use_hindi_prep=use_hindi_prep,
                hf_home=hf_home,
            )
            res["status"] = "ok"
            res["wav"] = str(out_path)
            res["sample_rate"] = 48000
            res["channels"] = 1
            res["attempts"] = attempts + [{"engine": eng_name, "status": "ok"}]
            res["total_wall_sec"] = round(time.perf_counter() - t0, 3)
            logger.info("Synthesized '%s' using engine=%s (%.2fs audio)", out_path.name, eng_name, res.get("duration_sec", 0.0))
            return res
        except Exception as exc:
            msg = str(exc)
            attempts.append({"engine": eng_name, "status": "failed", "reason": msg[:240]})
            logger.warning("Engine '%s' unavailable (%s); trying next fallback.", eng_name, msg[:160])

    raise RuntimeError(f"All voice engines failed: {json.dumps(attempts)}")


def synthesize_batch(
    jobs: list[dict[str, Any]],
    *,
    preferred_engine: str | None = None,
    use_hindi_prep: bool = True,
    hf_home: str | None = None,
) -> list[dict[str, Any]]:
    """Batch-synthesize multiple text items efficiently (loads Indic Parler-TTS weights once)."""
    if not jobs:
        return []

    cfg = load_voice_config(prefer_launch_file=True)
    eff_engine = preferred_engine or cfg.get("engine") or "indic_parler"
    if eff_engine == "indic_parler" and is_indic_parler_installed():
        try:
            with tempfile.TemporaryDirectory(prefix="editbro_batch_") as td:
                parler_jobs: list[dict[str, Any]] = []
                for idx, j in enumerate(jobs):
                    text = str(j["text"])
                    vid = j.get("voice_id") or cfg.get("speaker_name") or "Rohit"
                    sty = j.get("style") or cfg.get("style_description") or "calm cinematic"
                    segs = (
                        hindi_text_prep.prepare_hindi_segments(text, max_words=15, vo_respell=True)
                        if use_hindi_prep
                        else [{"text": text, "pause_after_ms": 200}]
                    )
                    desc = sty if ("speaks" in sty.lower() or "voice" in sty.lower()) else build_parler_description(vid, sty)
                    raw_wav = Path(td) / f"raw_{idx:03d}.wav"
                    parler_jobs.append({
                        "text": text,
                        "segments": segs,
                        "description": desc,
                        "raw_wav": str(raw_wav),
                        "seed": int(j.get("seed", cfg.get("seed", 42))),
                        "speed": 1.0,
                    })
                meta = _run_indic_parler_batch(parler_jobs, hf_home=hf_home)
                out_results: list[dict[str, Any]] = []
                for idx, (j, r) in enumerate(zip(jobs, meta.get("results", []))):
                    raw_p = Path(parler_jobs[idx]["raw_wav"])
                    dst_p = Path(j["out_wav"]).resolve()
                    spd = float(j.get("speed", cfg.get("speed", 1.0)))
                    dur = _normalize_to_mono_48k_wav(raw_p, dst_p, speed=spd)
                    out_results.append({
                        "status": "ok",
                        "engine": "indic_parler",
                        "speaker": j.get("voice_id") or cfg.get("speaker_name") or "Rohit",
                        "style": j.get("style") or cfg.get("style_description") or "calm cinematic",
                        "wav": str(dst_p),
                        "duration_sec": dur,
                        "elapsed_sec": r.get("elapsed_sec"),
                        "device": meta.get("device"),
                        "model_load_sec": meta.get("model_load_sec"),
                        "sample_rate": 48000,
                        "channels": 1,
                    })
                return out_results
        except Exception as exc:
            logger.warning("Batch indic_parler failed (%s); falling back per-item.", str(exc)[:200])

    return [
        synthesize(
            j["text"],
            voice_id=j.get("voice_id"),
            style=j.get("style"),
            out_wav=j["out_wav"],
            seed=j.get("seed"),
            speed=j.get("speed"),
            preferred_engine=preferred_engine,
            use_hindi_prep=use_hindi_prep,
            hf_home=hf_home,
        )
        for j in jobs
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro Hindi/Multilingual Voiceover Engine Adapter")
    parser.add_argument("--text", help="Hindi/Hinglish text to synthesize")
    parser.add_argument("--voice-id", default="locked", help="Named voice (Rohit/Divya/Aman/Rani) or 'locked'")
    parser.add_argument("--style", default="locked", help="Style ('calm cinematic', 'energetic friend', 'warm explainer') or 'locked'")
    parser.add_argument("--engine", choices=list(ENGINE_ORDER), help="Preferred engine override")
    parser.add_argument("--speed", type=float, help="Speed multiplier (bounded within +/-8% around 1.0)")
    parser.add_argument("--seed", type=int, help="Deterministic generation seed")
    parser.add_argument("--ref-audio", help="Permitted reference clip path for IndicF5 voice cloning")
    parser.add_argument("--ref-text", help="Reference clip transcript for IndicF5")
    parser.add_argument("--out", help="Output mono 48 kHz WAV path")
    parser.add_argument("--set-default-voice", nargs=2, metavar=("SPEAKER", "STYLE"), help="Save user-level default Hindi voice")
    parser.add_argument("--status", action="store_true", help="Print engine installation and config status")
    args = parser.parse_args()

    if args.set_default_voice:
        p = save_user_default_voice(args.set_default_voice[0], args.set_default_voice[1])
        print(json.dumps({"status": "ok", "saved_default": str(p), "config": load_voice_config(prefer_launch_file=False)}, indent=2))
        return 0

    if args.status or not args.text:
        print(json.dumps({
            "engine_order": list(ENGINE_ORDER),
            "elevenlabs_api_key_set": bool(get_elevenlabs_api_key()),
            "elevenlabs_quota": get_elevenlabs_quota(),
            "indic_parler_installed": is_indic_parler_installed(),
            "indicf5_installed": is_indicf5_installed(),
            "parler_speakers": list(INDIC_PARLER_HINDI_SPEAKERS),
            "styles": list(STYLE_PROMPTS.keys()),
            "hf_token_set": bool(get_hf_token()),
            "launch_voice_json": str(LAUNCH_VOICE_CONFIG_PATH) if LAUNCH_VOICE_CONFIG_PATH.exists() else None,
            "user_default_voice_json": str(USER_DEFAULT_VOICE_PATH) if USER_DEFAULT_VOICE_PATH.exists() else None,
            "active_config": load_voice_config(),
        }, indent=2, ensure_ascii=False))
        return 0

    out_wav = Path(args.out or "voice_out.wav")
    res = synthesize(
        args.text,
        voice_id=args.voice_id,
        style=args.style,
        out_wav=out_wav,
        seed=args.seed,
        speed=args.speed,
        preferred_engine=args.engine,
        ref_audio=args.ref_audio,
        ref_text=args.ref_text,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
