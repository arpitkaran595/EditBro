"""Beat- & Lyric-Aligned Music Video Shot Planner & Mobile Delivery Helper (/music-video).

Clean original EditBro pipeline for building synced multi-clip music videos and painted/animated song reels:
1. Parses line-by-line song lyrics + optional vocal stem separation (`demucs` when available locally).
2. Computes audio beats via `beat_sync.py` and maps spoken/sung lines cleanly via Whisper timing.
3. Plans overlapping clip slots with concealed match-cut end-frame guidance + multi-aspect exports (`16:9` + framed `9:16` + `<20MB` mobile share copy).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media
from beat_sync import detect_beats
from transcribe import extract_wav, transcribe_with_faster_whisper


def _separate_vocals_if_available(audio_path: Path, out_dir: Path) -> Path:
    """Use local Demucs if installed; otherwise return original audio cleanly without forced downloads."""
    demucs_bin = shutil.which("demucs")
    if demucs_bin:
        stems_out = out_dir / "demucs_stems"
        stems_out.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [demucs_bin, "--two-stems=vocals", "-o", str(stems_out), str(audio_path)],
            capture_output=True, text=True, check=False,
        )
        if proc.returncode == 0:
            cands = list(stems_out.rglob("vocals.wav"))
            if cands:
                return cands[0]
    return audio_path


def build_music_video_plan(
    audio_path: Path,
    lyrics_path: Path | None,
    out_dir: Path,
    use_demucs: bool = False,
    skip_transcribe: bool = False,
) -> dict:
    """Create deterministic beat + lyric shot plan for music videos."""
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = probe_media(audio_path)
    dur = max(1.0, float(meta.get("duration") or 30.0))

    beats_info = detect_beats(audio_path)
    beat_times = beats_info.get("beats_sec") or [round(i * 4.0, 2) for i in range(int(dur // 4) + 1)]

    vocal_src = _separate_vocals_if_available(audio_path, out_dir) if use_demucs else audio_path
    transcript = {"segments": [], "words": []}
    if not skip_transcribe:
        wav_tmp = out_dir / "_mv_16k.wav"
        try:
            extract_wav(vocal_src, wav_tmp)
            transcript = transcribe_with_faster_whisper(wav_tmp, "base", "auto")
        except Exception:
            transcript = {"segments": [], "words": []}
        finally:
            if wav_tmp.exists():
                wav_tmp.unlink()

    lines: list[str] = []
    if lyrics_path and lyrics_path.exists():
        lines = [ln.strip() for ln in lyrics_path.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    if not lines and transcript.get("segments"):
        lines = [s["text"].strip() for s in transcript["segments"] if s.get("text", "").strip()]
    if not lines:
        lines = [f"Verse {i+1}" for i in range(max(4, min(8, int(dur // 5))))]

    n_clips = len(lines)
    seg_dur = round(dur / max(1, n_clips), 2)
    clips: list[dict] = []
    segs = transcript.get("segments", [])

    for idx, line in enumerate(lines):
        if idx < len(segs):
            st = round(float(segs[idx]["start"]), 2)
            en = round(float(segs[idx]["end"]), 2)
        else:
            st = round(idx * seg_dur, 2)
            en = round(min(dur, (idx + 1) * seg_dur), 2)
        clips.append({
            "clip_id": f"clip_{idx+1:02d}",
            "lyric_line": line,
            "start_sec": st,
            "end_sec": max(st + 0.8, en),
            "suggested_cut_transition": "concealed_wipe_dissolve",
            "visual_note": "Keep character count <= 2 for visual consistency; end on close-up texture or motion wipe.",
        })

    plan = {
        "status": "planned",
        "audio": str(audio_path),
        "vocal_track_used": str(vocal_src),
        "duration_sec": dur,
        "bpm_estimate": beats_info.get("bpm"),
        "beat_count": len(beat_times),
        "deliverable_targets": ["16:9 1080p master", "9:16 framed reel with song credit", "mobile < 20 MB faststart share"],
        "clips": clips,
    }
    (out_dir / "mv_plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan beat- & lyric-synced music video cuts cleanly")
    parser.add_argument("--audio", required=True, help="Song MP3/WAV/MP4 path")
    parser.add_argument("--lyrics", help="Optional text file with one sung line per row")
    parser.add_argument("--out-dir", required=True, help="Output directory for mv_plan.json")
    parser.add_argument("--demucs", action="store_true", help="Run local demucs vocal stem isolation if installed")
    parser.add_argument("--no-transcribe", action="store_true", help="Skip Whisper alignment and align evenly by line count")
    args = parser.parse_args()

    res = build_music_video_plan(
        Path(args.audio).resolve(),
        Path(args.lyrics).resolve() if args.lyrics else None,
        Path(args.out_dir).resolve(),
        use_demucs=args.demucs,
        skip_transcribe=args.no_transcribe,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
