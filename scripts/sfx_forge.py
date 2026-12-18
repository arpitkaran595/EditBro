"""Studio-grade CC0 SFX Kit + Stereo DSP Synthesizer (48 kHz stereo, zero paper grit).

Installs 30 curated real-world CC0 recordings (Freesound CC0 & Kenney CC0 from
`assets/sfx_cc0/` when present, decoded & normalized cleanly via FFmpeg) alongside
studio-grade vectorized numpy Stereo DSP chimes, silk air whooshes, tuned pops,
risers, and cinema impacts so EditBro never ships thin, papery, or repetitive SFX.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover - stdlib fallback only when numpy missing
    np = None  # type: ignore[assignment]

SAMPLE_RATE = 48000
REPO_SFX_CC0 = Path(__file__).resolve().parent.parent / "assets" / "sfx_cc0"

LEGACY_TO_REAL_CC0: dict[str, str] = {
    "whoosh_soft": "reel_card_swoosh_01.wav",
    "whoosh_whip": "reel_whoosh_title_pop.wav",
    "paper_slide": "reel_card_swoosh_01.wav",
    "pop_bubble": "reel_select_ui.wav",
    "ui_click": "reel_glass_ui_click_01.wav",
    "shutter_snap": "reel_camera_shutter_01.wav",
    "digital_blip": "reel_glitchy_button.wav",
    "sub_impact": "reel_sub_impact_combo.wav",
    "riser_tension": "reel_rip_bass_ocular.wav",
    "ui_chime": "reel_orbit_chime_01.wav",
}


def _write_wav_mono_fallback(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.88 / max(peak, 1e-6)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s * scale))
            iv = int(val * 32767)
            frames.extend(struct.pack("<hh", iv, iv))
        wf.writeframes(bytes(frames))


def _write_wav_stereo(path: Path, lr: "np.ndarray") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(lr))) or 1.0
    scaled = np.clip(lr * (0.88 / max(peak, 1e-6)), -1.0, 1.0)
    pcm = (scaled * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _stereo_reverb(sig_lr: "np.ndarray", decay: float = 0.44, wet: float = 0.30, tail_sec: float = 0.58) -> "np.ndarray":
    """Multi-tap stereo Haas hall reverb with damped high frequencies for plush air."""
    pad = int(SAMPLE_RATE * tail_sec)
    x = np.vstack([sig_lr, np.zeros((pad, 2), dtype=np.float64)])
    L, R = x[:, 0].copy(), x[:, 1].copy()
    wet_L = np.zeros_like(L)
    wet_R = np.zeros_like(R)
    taps = (
        (13, 0.24, 0.14), (21, 0.13, 0.23), (34, 0.18, 0.11), (49, 0.10, 0.18),
        (73, 0.14, 0.08), (97, 0.08, 0.14), (139, 0.09, 0.06), (191, 0.05, 0.08),
    )
    for ms, g_l, g_r in taps:
        d = int(SAMPLE_RATE * ms / 1000.0)
        if d < len(x):
            wet_L[d:] += x[:-d, 0] * (g_l * decay * 1.45)
            wet_R[d:] += x[:-d, 1] * (g_r * decay * 1.45)
    for mul, damp in ((1.4, 0.52), (2.25, 0.34), (3.3, 0.20), (4.7, 0.11)):
        d1 = int(SAMPLE_RATE * 0.049 * mul)
        d2 = int(SAMPLE_RATE * 0.055 * mul)
        if d1 < len(x):
            wet_L[d1:] += x[:-d1, 1] * (damp * decay * 0.50)
        if d2 < len(x):
            wet_R[d2:] += x[:-d2, 0] * (damp * decay * 0.50)
    kern = np.array([0.08, 0.18, 0.48, 0.18, 0.08])
    wet_L = np.convolve(wet_L, kern, mode="same")
    wet_R = np.convolve(wet_R, kern, mode="same")
    out = np.column_stack([(1.0 - wet * 0.25) * L + wet * wet_L, (1.0 - wet * 0.25) * R + wet * wet_R])
    fade = min(len(out), int(SAMPLE_RATE * 0.06))
    out[-fade:, :] *= (np.linspace(1.0, 0.0, fade)[:, None] ** 2)
    return out


def _silky_pink(n: int, seed: int = 1, tilt: float = 0.78) -> "np.ndarray":
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n)
    fft = np.fft.rfft(w)
    freqs = np.fft.rfftfreq(n, 1.0 / SAMPLE_RATE)
    mag = 1.0 / np.maximum(1.0, (freqs / 80.0)) ** tilt
    mag *= np.exp(-((np.maximum(0.0, freqs - 4200.0)) / 3200.0) ** 2)
    mag[freqs < 35.0] *= (freqs[freqs < 35.0] / 35.0) ** 1.5
    return np.fft.irfft(fft * mag, n=n)


def _lowpass_svf(sig: "np.ndarray", f_curve: "np.ndarray", res: float = 0.72) -> "np.ndarray":
    """12 dB/oct Chamberlin lowpass sweep (smooth camera/silk air glide without vowel whistle or paper fizz)."""
    n = len(sig)
    y = np.zeros(n, dtype=np.float64)
    bp = 0.0
    lp = 0.0
    inv_q = 1.0 / max(0.55, res)
    block = 16
    for i in range(0, n, block):
        f = 2.0 * math.sin(math.pi * min(12000.0, float(f_curve[i])) / SAMPLE_RATE)
        end = min(n, i + block)
        for j in range(i, end):
            hp = sig[j] - lp - inv_q * bp
            bp += f * hp
            lp += f * bp
            y[j] = lp
    return y


def _gen_satin_whoosh(dur: float, f_start: float, f_peak: float, pan_dir: float, seed: int, shimmer_hz: float = 0.0) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    u = np.linspace(0.0, 1.0, n, endpoint=False)
    env = (u ** 1.25) * np.exp(-3.4 * np.maximum(0.0, u - 0.34)) * np.minimum(1.0, (1.0 - u) / 0.14)
    env /= (np.max(env) + 1e-6)
    arch = np.sin(math.pi * (u ** 0.72)) ** 1.4
    f_curve = f_start + (f_peak - f_start) * arch

    air_l = _lowpass_svf(_silky_pink(n, seed, 0.76), f_curve, res=0.72)
    air_r = _lowpass_svf(_silky_pink(n, seed + 500, 0.76), f_curve * 1.04, res=0.72)
    sub_f = 36.0 + 36.0 * arch
    sub = 0.28 * np.sin(np.cumsum(2.0 * math.pi * sub_f / SAMPLE_RATE)) * (arch ** 1.3)
    shimmer = 0.0
    if shimmer_hz > 0.0:
        shimmer = 0.045 * np.sin(np.cumsum(2.0 * math.pi * (shimmer_hz * (0.95 + 0.12 * u)) / SAMPLE_RATE)) * (arch ** 2.0)

    pan = 0.5 + 0.28 * pan_dir * (u * 2.0 - 1.0)
    L = (air_l * 0.78 + sub + shimmer) * env * np.cos(pan * math.pi * 0.5)
    R = (air_r * 0.78 + sub + shimmer) * env * np.sin(pan * math.pi * 0.5)
    return _stereo_reverb(np.column_stack([L, R]), decay=0.44, wet=0.32, tail_sec=0.55)


def _gen_reverse_whoosh(dur: float, f_peak: float, seed: int) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    u = np.linspace(0.0, 1.0, n, endpoint=False)
    env = (u ** 2.35) * np.minimum(1.0, (1.0 - u) / 0.018)
    f_curve = 140.0 + (f_peak - 140.0) * (u ** 2.1)
    air_l = _lowpass_svf(_silky_pink(n, seed, 0.72), f_curve, res=0.78)
    air_r = _lowpass_svf(_silky_pink(n, seed + 1, 0.72), f_curve * 1.03, res=0.78)
    return _stereo_reverb(np.column_stack([air_l * env, air_r * env]), decay=0.26, wet=0.20, tail_sec=0.30)


def _gen_crystal_chime(notes: tuple[float, ...], spread: float = 0.040, dur: float = 0.95) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)
    for k, f0 in enumerate(notes):
        onset = k * spread
        dt = np.maximum(0.0, t - onset)
        active = t >= onset
        atk = 0.5 * (1.0 - np.cos(math.pi * np.minimum(1.0, dt / 0.0045)))
        mod = 0.14 * np.exp(-dt * 16.0) * np.sin(2.0 * math.pi * (f0 * 2.0) * dt)
        tone = (
            1.00 * np.sin(2.0 * math.pi * f0 * dt + mod) * np.exp(-dt * 3.5)
            + 0.30 * np.sin(2.0 * math.pi * (f0 * 2.001) * dt) * np.exp(-dt * 5.0)
            + 0.09 * np.sin(2.0 * math.pi * (f0 * 3.004) * dt) * np.exp(-dt * 9.0)
        ) * atk * active
        pan = 0.30 + 0.40 * (k / max(1, len(notes) - 1))
        L += tone * math.cos(pan * math.pi * 0.5) * 0.45
        R += np.roll(tone, 14) * math.sin(pan * math.pi * 0.5) * 0.45
    return _stereo_reverb(np.column_stack([L, R]), decay=0.65, wet=0.45, tail_sec=0.70)


def _gen_warm_pop(pitch_hz: float, dur: float = 0.14) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = pitch_hz * (0.56 + 0.50 * (1.0 - np.exp(-t * 155.0)))
    ph = np.cumsum(2.0 * math.pi * f / SAMPLE_RATE)
    atk = 0.5 * (1.0 - np.cos(math.pi * np.minimum(1.0, t / 0.0035)))
    env = np.exp(-t * 32.0) * atk
    sig = np.sin(ph) * 0.88 + 0.22 * np.sin(ph * 2.0) * np.exp(-t * 75.0)
    mono = sig * env
    return _stereo_reverb(np.column_stack([mono, np.roll(mono, 10)]), decay=0.22, wet=0.18, tail_sec=0.28)


def _gen_ui_tap(pitch_hz: float = 780.0, dur: float = 0.055) -> "np.ndarray":
    """Soft tactile glass-pad tap (warm wood/glass knock, zero harsh square click)."""
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    atk = 0.5 * (1.0 - np.cos(math.pi * np.minimum(1.0, t / 0.002)))
    f = pitch_hz * (0.65 + 0.35 * np.exp(-t * 140.0))
    ph = np.cumsum(2.0 * math.pi * f / SAMPLE_RATE)
    sig = (np.sin(ph) + 0.25 * np.sin(ph * 2.15) * np.exp(-t * 110.0)) * np.exp(-t * 72.0) * atk
    return _stereo_reverb(np.column_stack([sig, np.roll(sig, 6)]), decay=0.16, wet=0.14, tail_sec=0.20)


def _gen_sub_impact(f_hi: float = 115.0, f_lo: float = 36.0, dur: float = 0.65, seed: int = 44) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = f_lo + (f_hi - f_lo) * np.exp(-t * 15.0)
    ph = np.cumsum(2.0 * math.pi * f / SAMPLE_RATE)
    atk = 0.5 * (1.0 - np.cos(math.pi * np.minimum(1.0, t / 0.004)))
    sub = np.sin(ph) * np.exp(-t * 5.2) * atk
    puff = _lowpass_svf(_silky_pink(n, seed, 0.88), np.full(n, 640.0), res=0.7) * np.exp(-t * 38.0) * 0.32
    m = sub + puff
    return _stereo_reverb(np.column_stack([m, np.roll(m, 12)]), decay=0.38, wet=0.22, tail_sec=0.50)


def _gen_sub_drop_deep(dur: float = 1.45) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = 29.0 + 96.0 * np.exp(-t * 3.8)
    ph = np.cumsum(2.0 * math.pi * f / SAMPLE_RATE)
    atk = 0.5 * (1.0 - np.cos(math.pi * np.minimum(1.0, t / 0.006)))
    body = (np.sin(ph) + 0.20 * np.sin(ph * 2.0) * np.exp(-t * 5.0)) * np.exp(-t * 2.2) * atk
    puff = _lowpass_svf(_silky_pink(n, 77, 0.90), np.full(n, 520.0), res=0.7) * np.exp(-t * 24.0) * 0.25
    m = body + puff
    return _stereo_reverb(np.column_stack([m, np.roll(m, 14)]), decay=0.50, wet=0.28, tail_sec=0.65)


def _gen_riser_cinematic(dur: float = 1.30, seed: int = 123) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    u = np.linspace(0.0, 1.0, n, endpoint=False)
    env = (u ** 2.0) * np.minimum(1.0, (1.0 - u) / 0.035)
    f_curve = 110.0 + 4400.0 * (u ** 2.2)
    air_l = _lowpass_svf(_silky_pink(n, seed, 0.72), f_curve, res=0.80)
    air_r = _lowpass_svf(_silky_pink(n, seed + 2, 0.72), f_curve * 1.03, res=0.80)
    tone_f = 82.0 * (2.0 ** (u * 2.2))
    ph = np.cumsum(2.0 * math.pi * tone_f / SAMPLE_RATE)
    tone = 0.22 * np.sin(ph) * (u ** 1.6)
    L = (air_l * 0.75 + tone) * env
    R = (air_r * 0.75 + tone) * env
    return _stereo_reverb(np.column_stack([L, R]), decay=0.48, wet=0.34, tail_sec=0.50)


def _gen_shutter_soft(dur: float = 0.14) -> "np.ndarray":
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)
    p1 = np.exp(-((t - 0.008) ** 2) / (2 * 0.003 ** 2))
    p2 = 0.65 * np.exp(-((t - 0.048) ** 2) / (2 * 0.003 ** 2))
    mech = _lowpass_svf(_silky_pink(n, 55, 0.62), np.full(n, 3600.0), res=0.72) * (p1 + p2)
    tick = np.sin(2.0 * math.pi * 620.0 * t) * (p1 * 0.25 + p2 * 0.18)
    m = mech + tick
    return _stereo_reverb(np.column_stack([m, np.roll(m, 8)]), decay=0.20, wet=0.18, tail_sec=0.22)


def forge_all(out_dir: Path) -> dict[str, str]:
    """Generate 32 studio-grade stereo CC0 WAV SFX (multi-variation + legacy names)."""
    if np is None:  # minimal stdlib fallback
        rng = random.Random(42)
        written: dict[str, str] = {}
        for name in ("whoosh_soft", "whoosh_whip", "sub_impact", "sub_drop_deep", "riser_tension", "pop_bubble", "ui_click", "ui_chime", "shutter_snap", "paper_slide", "digital_blip", "sparkle_chord"):
            n = int(SAMPLE_RATE * 0.35)
            vals = [math.sin(2 * math.pi * 220 * i / SAMPLE_RATE) * math.exp(-i / SAMPLE_RATE * 8) * (0.9 + 0.1 * rng.random()) for i in range(n)]
            p = out_dir / f"{name}.wav"
            _write_wav_mono_fallback(p, vals)
            written[name] = str(p)
        return written

    catalog: dict[str, "np.ndarray"] = {
        # Silky Air Whooshes (zero paper hiss)
        "whoosh_satin_1": _gen_satin_whoosh(0.46, 175.0, 4100.0, 1.0, 11),
        "whoosh_satin_2": _gen_satin_whoosh(0.34, 220.0, 5100.0, -1.0, 22, shimmer_hz=987.77),
        "whoosh_satin_3": _gen_satin_whoosh(0.58, 120.0, 2800.0, 1.0, 33),
        "whoosh_satin_4": _gen_satin_whoosh(0.40, 195.0, 4600.0, -1.0, 44, shimmer_hz=1174.66),
        "whoosh_reverse_1": _gen_reverse_whoosh(0.58, 4800.0, 55),
        "whoosh_reverse_2": _gen_reverse_whoosh(0.42, 5400.0, 66),
        # Crystal & Harp Chimes
        "chime_crystal_1": _gen_crystal_chime((587.33, 880.00, 1174.66), 0.042, 0.92),
        "chime_crystal_2": _gen_crystal_chime((659.25, 987.77, 1318.51, 1661.22), 0.036, 1.00),
        "chime_crystal_3": _gen_crystal_chime((523.25, 783.99, 1046.50, 1318.51), 0.038, 0.96),
        "chime_crystal_4": _gen_crystal_chime((783.99, 1174.66, 1567.98), 0.040, 0.88),
        "sparkle_shimmer_1": _gen_crystal_chime((587.33, 783.99, 987.77, 1318.51, 1760.00), 0.030, 1.15),
        "sparkle_shimmer_2": _gen_crystal_chime((659.25, 880.00, 1174.66, 1479.98, 1975.53), 0.028, 1.15),
        # Warm Tuned Pops (pentatonic progression so reveals feel musical!)
        "pop_warm_1": _gen_warm_pop(349.23, 0.14),   # F4
        "pop_warm_2": _gen_warm_pop(440.00, 0.13),   # A4
        "pop_warm_3": _gen_warm_pop(523.25, 0.13),   # C5
        "pop_warm_4": _gen_warm_pop(587.33, 0.13),   # D5
        "pop_warm_5": _gen_warm_pop(698.46, 0.12),   # F5
        # Soft Glass Tactile Taps (no harsh digital buzz)
        "ui_tap_1": _gen_ui_tap(680.0, 0.055),
        "ui_tap_2": _gen_ui_tap(820.0, 0.052),
        "ui_tap_3": _gen_ui_tap(960.0, 0.050),
        "ui_tap_4": _gen_ui_tap(1120.0, 0.048),
        # Cinema Impacts, Drops & Risers
        "sub_impact_1": _gen_sub_impact(112.0, 36.0, 0.65, 44),
        "sub_impact_2": _gen_sub_impact(98.0, 32.0, 0.72, 77),
        "shutter_soft": _gen_shutter_soft(0.14),
        # Upgraded Legacy Names (drop-in backward compatibility, zero paper grit!)
        "whoosh_soft": _gen_satin_whoosh(0.50, 135.0, 3200.0, 1.0, 101),
        "whoosh_whip": _gen_satin_whoosh(0.32, 240.0, 5200.0, -1.0, 102, shimmer_hz=1046.50),
        "paper_slide": _gen_satin_whoosh(0.38, 160.0, 2900.0, 1.0, 103),
        "sub_impact": _gen_sub_impact(115.0, 36.0, 0.65, 104),
        "sub_drop_deep": _gen_sub_drop_deep(1.45),
        "riser_tension": _gen_riser_cinematic(1.30, 123),
        "pop_bubble": _gen_warm_pop(523.25, 0.14),
        "ui_click": _gen_ui_tap(860.0, 0.055),
        "ui_chime": _gen_crystal_chime((587.33, 880.00, 1174.66), 0.042, 0.90),
        "shutter_snap": _gen_shutter_soft(0.14),
        "digital_blip": _gen_ui_tap(1080.0, 0.055),
        "sparkle_chord": _gen_crystal_chime((523.25, 783.99, 1046.50, 1318.51), 0.036, 1.05),
    }

    written: dict[str, str] = {}
    for name, lr in catalog.items():
        p = out_dir / f"{name}.wav"
        _write_wav_stereo(p, lr)
        written[name] = str(p)

    # Decode curated real CC0 recordings from assets/sfx_cc0/ into clean 48 kHz stereo WAVs
    ffmpeg = shutil.which("ffmpeg")
    if REPO_SFX_CC0.exists() and ffmpeg:
        out_dir.mkdir(parents=True, exist_ok=True)
        for ogg in sorted(REPO_SFX_CC0.glob("*.ogg")):
            dst_wav = out_dir / f"{ogg.stem}.wav"
            try:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-v", "error", "-i", str(ogg),
                        "-af", "silenceremove=start_periods=1:start_threshold=-55dB:detection=peak,atrim=0:1.75,aformat=sample_rates=48000:channel_layouts=stereo",
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav),
                    ],
                    check=True,
                )
                written[ogg.stem] = str(dst_wav)
            except subprocess.CalledProcessError:
                continue
        for wav_src in sorted(REPO_SFX_CC0.glob("*.wav")):
            dst_wav = out_dir / wav_src.name
            try:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-v", "error", "-i", str(wav_src),
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav),
                    ],
                    check=True,
                )
                written[wav_src.stem] = str(dst_wav)
            except subprocess.CalledProcessError:
                shutil.copy2(wav_src, dst_wav)
                written[wav_src.stem] = str(dst_wav)
        # Upgrade canonical legacy SFX slots directly to real curated studio recordings when available
        for legacy_key, real_file in LEGACY_TO_REAL_CC0.items():
            real_wav = out_dir / f"{Path(real_file).stem}.wav"
            if real_wav.exists():
                dst = out_dir / f"{legacy_key}.wav"
                shutil.copy2(real_wav, dst)
                written[legacy_key] = str(dst)

    return written


def pick_variation(sfx_dir: Path, family: str, index: int = 0) -> Path:
    """Cycle cleanly through non-repeating real CC0 + studio pitch/timbre variations."""
    aliases = {
        "ui_click": "tap",
        "shutter_snap": "tap",
        "digital_blip": "pop",
        "pop_bubble": "pop",
        "sub_impact": "impact",
        "paper_slide": "whoosh",
        "whoosh_soft": "whoosh",
        "whoosh_whip": "whoosh",
        "riser_tension": "riser",
        "ui_chime": "chime",
    }
    family = aliases.get(family, family)
    families = {
        "whoosh": [
            "reel_whoosh_title_pop.wav", "reel_card_swoosh_01.wav",
            "swipe_clean.wav", "whoosh_quick.wav", "whoosh_air.wav", "whoosh_organic.wav",
            "whoosh_chop.wav", "whoosh_sweep.wav", "whoosh_satin_1.wav", "whoosh_satin_2.wav", "whoosh_satin_3.wav",
        ],
        "reverse": ["whoosh_reverse_1.wav", "whoosh_reverse_2.wav"],
        "chime": [
            "reel_orbit_chime_01.wav", "reel_hook_shimmer_01.wav",
            "chime_crystal_1.wav", "chime_bell.wav", "chime_crystal_2.wav",
            "chime_triangle.wav", "chime_crystal_3.wav", "chime_crystal_4.wav",
        ],
        "sparkle": ["reel_hook_shimmer_01.wav", "sparkle_shimmer_1.wav", "sparkle_shimmer_2.wav", "sparkle_chord.wav"],
        "pop": [
            "reel_select_ui.wav", "reel_glitchy_button.wav",
            "pop_in.wav", "pop_warm_2.wav", "pop_plop.wav", "pop_warm_3.wav",
            "pop_mouth.wav", "pop_drop1.wav", "pop_warm_4.wav", "pop_drop2.wav", "pop_soft.wav",
        ],
        "tap": [
            "reel_glass_ui_click_01.wav", "reel_camera_shutter_01.wav", "reel_camera_shutter_02.wav",
            "reel_typewriter_click_01.wav", "reel_typewriter_click_02.wav", "reel_typewriter_click_03.wav",
            "reel_select_menu_ticking.wav", "tick_crisp.wav", "select_1.wav", "tick_ui.wav", "click_classic.wav",
        ],
        "shutter": ["reel_camera_shutter_01.wav", "reel_camera_shutter_02.wav", "click_classic.wav"],
        "counter": ["reel_odometer_counter_roll.wav", "reel_select_menu_ticking.wav", "reel_mechanic_gear.wav"],
        "gear": ["reel_mechanic_gear.wav", "reel_gun_spin_round.wav"],
        "glitch": ["reel_glitchy_button.wav", "reel_rip_bass_ocular.wav"],
        "typewriter": ["reel_typewriter_click_01.wav", "reel_typewriter_click_02.wav", "reel_typewriter_click_03.wav"],
        "impact": ["reel_sub_impact_combo.wav", "reel_rip_bass_ocular.wav", "impact_soft.wav", "sub_impact_1.wav", "impact_cine.wav"],
        "riser": ["reel_rip_bass_ocular.wav", "riser_short.wav", "riser_tension.wav", "riser_chromatic.wav"],
    }
    candidates = [sfx_dir / fn for fn in families.get(family, []) if (sfx_dir / fn).exists()]
    if candidates:
        return candidates[index % len(candidates)]
    return sfx_dir / "whoosh_soft.wav"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 32 studio-grade stereo CC0 WAV sound effects")
    parser.add_argument("--out-dir", required=True, help="Output folder for SFX WAVs")
    args = parser.parse_args()
    written = forge_all(Path(args.out_dir).resolve())
    print(json.dumps({"status": "ok", "license": "CC0-1.0", "count": len(written), "files": written}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
