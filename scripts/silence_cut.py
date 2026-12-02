"""Automatic silence / dead-air trimmer for talking-head footage using FFmpeg silencedetect."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media


def detect_speech_segments(
    video: Path,
    noise_db: float = -35.0,
    min_silence_sec: float = 0.40,
    pad_sec: float = 0.08,
) -> tuple[list[tuple[float, float]], float]:
    """Return merged speech intervals [(start, end), ...] after removing silences."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    meta = probe_media(video)
    duration = float(meta["duration"])
    if duration <= 0.05 or not meta.get("audio_codec"):
        return [(0.0, max(duration, 0.1))], duration

    proc = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-i", str(video),
            "-af", f"silencedetect=noise={noise_db}dB:d={min_silence_sec}",
            "-f", "null", "-",
        ],
        text=True,
        capture_output=True,
    )
    log = proc.stderr or ""
    starts = [float(x) for x in re.findall(r"silence_start:\s*(\d+(?:\.\d+)?)", log)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(\d+(?:\.\d+)?)", log)]

    silences: list[tuple[float, float]] = []
    for idx, s in enumerate(starts):
        e = ends[idx] if idx < len(ends) else duration
        if e > s:
            silences.append((s, min(e, duration)))

    if not silences:
        return [(0.0, duration)], duration

    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for s_start, s_end in silences:
        seg_end = min(duration, s_start + pad_sec)
        if seg_end - cursor >= 0.12:
            keep.append((round(cursor, 3), round(seg_end, 3)))
        cursor = max(cursor, s_end - pad_sec)

    if duration - cursor >= 0.12:
        keep.append((round(cursor, 3), round(duration, 3)))

    if not keep:
        keep = [(0.0, duration)]

    # Merge overlapping/adjacent intervals
    merged: list[tuple[float, float]] = [keep[0]]
    for ks, ke in keep[1:]:
        ps, pe = merged[-1]
        if ks <= pe + 0.04:
            merged[-1] = (ps, max(pe, ke))
        else:
            merged.append((ks, ke))
    return merged, duration


def cut_silences(
    video: Path,
    out_mp4: Path,
    noise_db: float = -35.0,
    min_silence_sec: float = 0.40,
    pad_sec: float = 0.08,
) -> dict:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    segments, orig_dur = detect_speech_segments(video, noise_db, min_silence_sec, pad_sec)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Fast path if entire clip is continuous speech
    if len(segments) == 1 and segments[0][0] <= 0.05 and abs(segments[0][1] - orig_dur) <= 0.15:
        shutil.copy2(video, out_mp4)
        return {
            "status": "unchanged_no_long_silences",
            "original_duration": orig_dur,
            "trimmed_duration": orig_dur,
            "kept_segments": segments,
            "output": str(out_mp4),
        }

    fc_parts: list[str] = []
    concat_inputs: list[str] = []
    for i, (s, e) in enumerate(segments):
        fc_parts.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]")
        fc_parts.append(f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]")
        concat_inputs.append(f"[v{i}][a{i}]")

    fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(segments)}:v=1:a=1[vout][aout]")
    fc = ";".join(fc_parts)

    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error", "-i", str(video),
            "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )
    new_meta = probe_media(out_mp4)
    return {
        "status": "trimmed",
        "original_duration": orig_dur,
        "trimmed_duration": new_meta["duration"],
        "removed_sec": round(max(0.0, orig_dur - new_meta["duration"]), 3),
        "kept_segments": segments,
        "output": str(out_mp4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Remove dead-air pauses from talking-head video")
    parser.add_argument("--input", required=True, help="Source talking-head video")
    parser.add_argument("--out", required=True, help="Trimmed MP4 output path")
    parser.add_argument("--noise-db", type=float, default=-35.0, help="Silence threshold in dBFS")
    parser.add_argument("--min-silence", type=float, default=0.40, help="Minimum pause length in seconds")
    parser.add_argument("--pad", type=float, default=0.08, help="Padding preserved around speech edges")
    args = parser.parse_args()

    res = cut_silences(Path(args.input).resolve(), Path(args.out).resolve(), args.noise_db, args.min_silence, args.pad)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
