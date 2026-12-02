"""Pure-NumPy + FFmpeg audio beat & energy-drop detector (zero librosa/heavy ML dependencies)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair


def detect_beats(audio_or_video: Path, min_gap_sec: float = 0.28) -> dict:
    """Decode audio to 22.05kHz mono WAV and detect transient onset/beat timestamps & estimated BPM."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    with tempfile.TemporaryDirectory(prefix="eb_beats_") as td:
        wav_path = Path(td) / "mono.wav"
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", str(audio_or_video), "-vn", "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le", str(wav_path)],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as wf:
            sr = wf.getframerate()
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

    dur = float(len(raw) / max(sr, 1))
    hop = 512  # ~23.2 ms per frame
    n_frames = len(raw) // hop
    if n_frames < 4:
        return {"duration": round(dur, 3), "estimated_bpm": None, "beat_timestamps": []}

    frames = raw[: n_frames * hop].reshape(n_frames, hop)
    energy = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-9)
    flux = np.maximum(0.0, np.diff(energy, prepend=energy[0]))

    # Adaptive local threshold
    win = max(5, int(0.45 * sr / hop))
    kernel = np.ones(win) / win
    local_mean = np.convolve(flux, kernel, mode="same")
    thresh = local_mean * 1.75 + np.std(flux) * 0.65

    min_frames = max(1, int(min_gap_sec * sr / hop))
    beats: list[float] = []
    last_idx = -min_frames
    for i in range(1, n_frames - 1):
        if flux[i] > thresh[i] and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]:
            if i - last_idx >= min_frames:
                beats.append(round(i * hop / sr, 3))
                last_idx = i

    bpm = None
    if len(beats) >= 3:
        intervals = np.diff(beats)
        valid = intervals[(intervals >= 0.25) & (intervals <= 1.25)]
        if len(valid):
            med = float(np.median(valid))
            raw_bpm = 60.0 / med
            while raw_bpm < 70.0:
                raw_bpm *= 2.0
            while raw_bpm > 175.0:
                raw_bpm *= 0.5
            bpm = round(raw_bpm, 1)

    return {"duration": round(dur, 3), "estimated_bpm": bpm, "beat_count": len(beats), "beat_timestamps": beats}


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect music beats and transient onset timestamps")
    parser.add_argument("media", help="Input audio or video file")
    parser.add_argument("--out", help="Optional JSON output path")
    parser.add_argument("--min-gap", type=float, default=0.28, help="Minimum gap in seconds between beats")
    args = parser.parse_args()

    res = detect_beats(Path(args.media).resolve(), min_gap_sec=args.min_gap)
    if args.out:
        out_p = Path(args.out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
