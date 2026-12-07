"""Librosa-upgraded + Pure-NumPy audio beat, onset & spectral-energy detector."""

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


def _filter_min_gap(times: list[float], min_gap_sec: float) -> list[float]:
    filtered: list[float] = []
    for t in times:
        if not filtered or (t - filtered[-1]) >= min_gap_sec:
            filtered.append(round(float(t), 3))
    return filtered


def _detect_beats_librosa(wav_path: Path, dur: float, min_gap_sec: float) -> dict | None:
    try:
        import librosa  # type: ignore
    except Exception:
        return None

    y, sr = librosa.load(str(wav_path), sr=22050, mono=True)
    if y.size < 2048:
        return None
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, start_bpm=120.0)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr).tolist()
    beats = _filter_min_gap(beat_times, min_gap_sec)
    if len(beats) < 2:
        return None

    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr)
    onsets = _filter_min_gap(librosa.frames_to_time(onset_frames, sr=sr).tolist(), min_gap_sec * 0.6)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
    bpm_val = float(np.atleast_1d(tempo)[0]) if np.size(tempo) else 0.0
    return {
        "duration": round(dur, 3),
        "engine": "librosa",
        "estimated_bpm": round(bpm_val, 1) if bpm_val > 0 else None,
        "beat_count": len(beats),
        "beat_timestamps": beats,
        "onset_timestamps": onsets[:250],
        "spectral_centroid_hz": round(float(np.mean(centroid)), 1),
    }


def _detect_beats_numpy(raw: np.ndarray, sr: int, dur: float, min_gap_sec: float) -> dict:
    hop = 512  # ~23.2 ms per frame
    n_frames = len(raw) // hop
    if n_frames < 4:
        return {"duration": round(dur, 3), "engine": "numpy", "estimated_bpm": None, "beat_count": 0, "beat_timestamps": []}

    frames = raw[: n_frames * hop].reshape(n_frames, hop)
    energy = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-9)
    flux = np.maximum(0.0, np.diff(energy, prepend=energy[0]))

    win = max(5, int(0.45 * sr / hop))
    local_mean = np.convolve(flux, np.ones(win) / win, mode="same")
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
            raw_bpm = 60.0 / float(np.median(valid))
            while raw_bpm < 70.0:
                raw_bpm *= 2.0
            while raw_bpm > 175.0:
                raw_bpm *= 0.5
            bpm = round(raw_bpm, 1)

    return {"duration": round(dur, 3), "engine": "numpy", "estimated_bpm": bpm, "beat_count": len(beats), "beat_timestamps": beats}


def detect_beats(audio_or_video: Path, min_gap_sec: float = 0.28, engine: str = "auto") -> dict:
    """Decode audio to 22.05kHz mono WAV and detect beat timestamps & BPM via librosa or pure-NumPy fallback."""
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

        if engine in ("auto", "librosa"):
            lib_res = _detect_beats_librosa(wav_path, dur, min_gap_sec)
            if lib_res is not None:
                return lib_res

    return _detect_beats_numpy(raw, sr, dur, min_gap_sec)


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect music beats and transient onset timestamps")
    parser.add_argument("media", help="Input audio or video file")
    parser.add_argument("--out", help="Optional JSON output path")
    parser.add_argument("--min-gap", type=float, default=0.28, help="Minimum gap in seconds between beats")
    parser.add_argument("--engine", choices=("auto", "librosa", "numpy"), default="auto", help="Beat tracker backend")
    args = parser.parse_args()

    res = detect_beats(Path(args.media).resolve(), min_gap_sec=args.min_gap, engine=args.engine)
    if args.out:
        out_p = Path(args.out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
