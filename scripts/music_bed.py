"""Zero-setup royalty-free (CC0) stereo background music generator + optional Wikimedia audio fetcher."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.parse
import urllib.request
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

SAMPLE_RATE = 48000
USER_AGENT = "EditBro-MusicBed/3.2 (https://github.com/arpitkaran595/EditBro)"

MOOD_PRESETS = {
    "tech_house_groove": {"bpm": 122.0, "root": 55.0, "chords": [(220.0, 261.63, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]},
    "saas_synth_uplift": {"bpm": 116.0, "root": 65.41, "chords": [(261.63, 329.63, 392.0), (293.66, 349.23, 440.0), (220.0, 261.63, 329.63), (246.94, 293.66, 392.0)]},
    "doc_pulse_warm": {"bpm": 96.0, "root": 49.0, "chords": [(196.0, 246.94, 293.66, 349.23), (174.61, 220.0, 261.63, 329.63), (146.83, 220.0, 261.63, 329.63)]},
    "lofi_creator_chill": {"bpm": 86.0, "root": 55.0, "chords": [(220.0, 261.63, 329.63, 392.0), (174.61, 220.0, 261.63, 349.23), (146.83, 174.61, 220.0, 261.63), (164.81, 196.0, 246.94, 329.63)]},
}


def generate_cc0_music(
    out_wav: Path,
    duration_sec: float = 30.0,
    mood: str = "tech_house_groove",
    seed: int = 101,
) -> Path:
    """Synthesize a clean 48 kHz stereo CC0-1.0 instrumental music bed with kick, bass, hi-hat & vocal-friendly mids."""
    if mood not in MOOD_PRESETS:
        mood = "tech_house_groove"
    preset = MOOD_PRESETS[mood]
    dur = max(2.0, float(duration_sec))
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    if np is None:
        n = int(SAMPLE_RATE * dur)
        frames = bytearray()
        for i in range(n):
            t = i / SAMPLE_RATE
            val = 0.18 * math.sin(2.0 * math.pi * preset["root"] * t) + 0.08 * math.sin(2.0 * math.pi * preset["root"] * 4.0 * t)
            s = max(-32767, min(32767, int(val * 32767)))
            frames.extend(s.to_bytes(2, "little", signed=True) * 2)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(bytes(frames))
        return out_wav

    n = int(SAMPLE_RATE * dur)
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    beat_sec = 60.0 / preset["bpm"]
    bar_sec = beat_sec * 4.0

    # 1. Warm four-on-the-floor or broken kick + sidechain pump envelope
    phase_beat = np.mod(t, beat_sec) / beat_sec
    kick_pitch = 46.0 + 98.0 * np.exp(-phase_beat * 22.0)
    kick_env = np.exp(-phase_beat * 12.5) * (phase_beat < 0.45)
    kick = 0.42 * np.sin(2.0 * np.pi * kick_pitch * (phase_beat * beat_sec)) * kick_env
    sidechain = 0.42 + 0.58 * np.minimum(1.0, phase_beat * 2.2)

    # 2. Sub/mid bass tracking chord roots
    chord_idx = (t / bar_sec).astype(np.int32) % len(preset["chords"])
    bass = np.zeros(n, dtype=np.float32)
    pad_l = np.zeros(n, dtype=np.float32)
    pad_r = np.zeros(n, dtype=np.float32)
    bar_pos = np.mod(t, bar_sec) / bar_sec
    pad_env = np.sin(np.pi * np.clip(bar_pos, 0.0, 1.0)) ** 0.45

    for idx, chord in enumerate(preset["chords"]):
        mask = chord_idx == idx
        if not np.any(mask):
            continue
        tm = t[mask]
        f0 = chord[0] * 0.25
        bass[mask] = 0.26 * (np.sin(2.0 * np.pi * f0 * tm) + 0.35 * np.sin(4.0 * np.pi * f0 * tm))
        for j, hz in enumerate(chord):
            det = 1.0 + (j - 1) * 0.0022
            pan_w = np.sin(2.0 * np.pi * hz * tm)
            pad_l[mask] += 0.075 * pan_w * (1.0 - 0.18 * (j % 2))
            pad_r[mask] += 0.075 * np.sin(2.0 * np.pi * hz * det * tm) * (0.82 + 0.18 * (j % 2))

    # 3. Crisp 8th-note hi-hats / shakers
    sub_beat = np.mod(t + beat_sec * 0.5, beat_sec) / beat_sec
    hat_env = np.exp(-sub_beat * 34.0) * (sub_beat < 0.22)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    hihat_raw = noise - np.roll(noise, 1)
    hat_l = 0.095 * hihat_raw * hat_env
    hat_r = 0.095 * np.roll(hihat_raw, 5) * hat_env

    # 4. Bright melodic pluck on SaaS / doc moods
    pluck_step = beat_sec * 0.5
    p_pos = np.mod(t, pluck_step) / pluck_step
    p_idx = (t / pluck_step).astype(np.int32)
    scale = preset["chords"][0] + (preset["chords"][0][0] * 2.0,)
    pluck = np.zeros(n, dtype=np.float32)
    if mood in ("saas_synth_uplift", "doc_pulse_warm"):
        for step_note_i, hz in enumerate(scale):
            m = (p_idx % len(scale)) == step_note_i
            pluck[m] = 0.08 * np.sin(2.0 * np.pi * hz * 1.5 * t[m]) * np.exp(-p_pos[m] * 9.0)

    left = (kick + bass * sidechain + pad_l * pad_env * sidechain + hat_l + pluck * 0.9)
    right = (kick + bass * sidechain + pad_r * pad_env * sidechain + hat_r + np.roll(pluck, 120) * 0.9)

    # Clean fade-in & fade-out
    fade_in_n = min(n // 4, int(0.35 * SAMPLE_RATE))
    fade_out_n = min(n // 4, int(0.85 * SAMPLE_RATE))
    env = np.ones(n, dtype=np.float32)
    if fade_in_n > 0:
        env[:fade_in_n] = np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)
    if fade_out_n > 0:
        env[-fade_out_n:] = np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    stereo = np.column_stack([left * env, right * env])
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = np.clip(stereo / peak * 0.85, -0.98, 0.98)
    pcm = (stereo * 32767.0).astype("<i2")

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return out_wav


def fetch_wikimedia_music(query: str, out_dir: Path, count: int = 1) -> list[dict]:
    """Optional zero-key lookup for CC0/CC-BY instrumental audio on Wikimedia Commons."""
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{query} instrumental filetype:audio",
        "gsrnamespace": "6",
        "gsrlimit": str(max(count * 3, 6)),
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime",
    })
    req = urllib.request.Request(
        f"https://commons.wikimedia.org/w/api.php?{params}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    pages = list((data.get("query") or {}).get("pages", {}).values())
    saved: list[dict] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9\-]+", "_", query.lower()).strip("_")[:32] or "music"
    for page in pages:
        if len(saved) >= count:
            break
        info = (page.get("imageinfo") or [{}])[0]
        mime = info.get("mime", "")
        if not any(m in mime for m in ("audio/ogg", "audio/mpeg", "audio/wav", "application/ogg")):
            continue
        meta = info.get("extmetadata") or {}
        lic = str((meta.get("LicenseShortName") or {}).get("value", "")).lower()
        if not any(tag in lic for tag in ("cc0", "public domain", "cc by", "cc-by")):
            continue
        dl_url = info.get("url")
        if not dl_url:
            continue
        ext = ".mp3" if "mpeg" in mime else (".wav" if "wav" in mime else ".ogg")
        dest = out_dir / f"wm_{slug}_{len(saved) + 1}{ext}"
        try:
            dreq = urllib.request.Request(dl_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(dreq, timeout=12) as dresp:
                blob = dresp.read()
            if len(blob) > 4096:
                dest.write_bytes(blob)
                saved.append({"path": str(dest), "source": "Wikimedia Commons", "license": lic, "url": dl_url})
        except Exception:
            continue
    return saved


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro CC0 stereo music bed generator & fetcher")
    parser.add_argument("--mood", choices=list(MOOD_PRESETS.keys()), default="tech_house_groove")
    parser.add_argument("--duration", type=float, default=30.0)
    parser.add_argument("--out", required=True, help="Output WAV path")
    parser.add_argument("--seed", type=int, default=101)
    args = parser.parse_args()

    out_p = generate_cc0_music(Path(args.out).resolve(), duration_sec=args.duration, mood=args.mood, seed=args.seed)
    print(json.dumps({"status": "ok", "mood": args.mood, "duration_sec": args.duration, "license": "CC0-1.0", "path": str(out_p)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
