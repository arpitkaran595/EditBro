"""Generate 12 original procedural CC0 WAV sound effects (48 kHz mono/stereo) using Python stdlib only."""

from __future__ import annotations

import argparse
import json
import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 48000


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.90 / max(peak, 1e-6)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s * scale))
            frames.extend(struct.pack("<h", int(val * 32767)))
        wf.writeframes(bytes(frames))


def gen_whoosh(duration: float = 0.45, whip: bool = False) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(42 if not whip else 99)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / duration
        env = math.sin(math.pi * u) ** (1.4 if not whip else 2.2)
        cutoff = 0.04 + 0.55 * (math.sin(math.pi * u) ** 2)
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + cutoff * (noise - lp)
        tone = 0.14 * math.sin(2 * math.pi * (110 + 210 * u) * t)
        out.append((lp * 0.85 + tone) * env)
    return out


def gen_sub_impact(duration: float = 0.65) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    phase = 0.0
    rng = random.Random(7)
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 34.0 + 75.0 * math.exp(-t * 14.0)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        sub = math.sin(phase) * math.exp(-t * 5.2)
        click = rng.uniform(-0.35, 0.35) * math.exp(-t * 95.0)
        out.append(sub * 0.9 + click)
    return out


def gen_sub_drop_deep(duration: float = 1.45) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 30.0 + 95.0 * math.exp(-t * 3.8)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        body = math.sin(phase) * math.exp(-t * 2.1)
        harmonic = 0.25 * math.sin(phase * 2.0) * math.exp(-t * 4.5)
        out.append((body + harmonic) * min(1.0, t / 0.008))
    return out


def gen_riser(duration: float = 1.2) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    phase = 0.0
    rng = random.Random(123)
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / duration
        env = (u ** 1.8) * (1.0 - max(0.0, (u - 0.92) / 0.08))
        freq = 90.0 * (2.0 ** (u * 2.5))
        phase += 2 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + (0.05 + 0.35 * u) * (noise - lp)
        out.append((0.45 * math.sin(phase) + 0.55 * lp) * env)
    return out


def gen_pop(duration: float = 0.14) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 360.0 + 520.0 * min(1.0, t / 0.035)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 28.0) * min(1.0, t / 0.004)
        out.append(math.sin(phase) * env)
    return out


def gen_ui_click(duration: float = 0.06) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        s = (math.sin(2 * math.pi * 1600 * t) + 0.5 * math.sin(2 * math.pi * 3100 * t)) * math.exp(-t * 85.0)
        out.append(s)
    return out


def gen_ui_chime(duration: float = 0.55) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        f1 = math.sin(2 * math.pi * 880.0 * t) * math.exp(-t * 6.5)
        f2 = 0.6 * math.sin(2 * math.pi * 1318.5 * max(0.0, t - 0.06)) * (1.0 if t >= 0.06 else 0.0) * math.exp(-max(0.0, t - 0.06) * 5.5)
        out.append((f1 + f2) * min(1.0, t / 0.006))
    return out


def gen_shutter(duration: float = 0.12) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(55)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        p1 = math.exp(-((t - 0.005) ** 2) / (2 * 0.004 ** 2))
        p2 = 0.7 * math.exp(-((t - 0.045) ** 2) / (2 * 0.004 ** 2))
        out.append(rng.uniform(-1.0, 1.0) * (p1 + p2))
    return out


def gen_paper_slide(duration: float = 0.36) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(303)
    out: list[float] = []
    bp = 0.0
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / duration
        env = math.sin(math.pi * u) ** 1.15 * (1.0 - 0.4 * u)
        w = rng.uniform(-1.0, 1.0)
        lp = lp + 0.38 * (w - lp)
        bp = lp - 0.55 * bp
        out.append(bp * env)
    return out


def gen_digital_blip(duration: float = 0.09) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 1240.0 if t < 0.04 else 1860.0
        env = math.exp(-t * 32.0) * min(1.0, t / 0.002)
        out.append(math.sin(2 * math.pi * f * t) * env)
    return out


def gen_sparkle_chord(duration: float = 0.90) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    freqs = (523.25, 659.25, 783.99, 1046.50)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        val = 0.0
        for idx, f in enumerate(freqs):
            dt = max(0.0, t - idx * 0.045)
            if t >= idx * 0.045:
                val += math.sin(2 * math.pi * f * dt) * math.exp(-dt * 4.2) * 0.25
        out.append(val)
    return out


def forge_all(out_dir: Path) -> dict[str, str]:
    catalog = {
        "whoosh_soft": gen_whoosh(0.48, whip=False),
        "whoosh_whip": gen_whoosh(0.28, whip=True),
        "sub_impact": gen_sub_impact(0.65),
        "sub_drop_deep": gen_sub_drop_deep(1.45),
        "riser_tension": gen_riser(1.2),
        "pop_bubble": gen_pop(0.14),
        "ui_click": gen_ui_click(0.06),
        "ui_chime": gen_ui_chime(0.55),
        "shutter_snap": gen_shutter(0.12),
        "paper_slide": gen_paper_slide(0.36),
        "digital_blip": gen_digital_blip(0.09),
        "sparkle_chord": gen_sparkle_chord(0.90),
    }
    written: dict[str, str] = {}
    for name, samples in catalog.items():
        p = out_dir / f"{name}.wav"
        _write_wav(p, samples)
        written[name] = str(p)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 12 original procedural CC0 WAV sound effects")
    parser.add_argument("--out-dir", required=True, help="Output folder for SFX WAVs")
    args = parser.parse_args()
    written = forge_all(Path(args.out_dir).resolve())
    print(json.dumps({"status": "ok", "license": "CC0-1.0", "count": len(written), "files": written}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
