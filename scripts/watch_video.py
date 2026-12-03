"""EditBro /watch engine: scene-change frames, 0-10s hook microscope, pacing metrics & local Whisper report.

Credits & MIT upstream inspiration: `taoufik123-collab/claude-watch` and `bradautomates/claude-video`.
Runs 100% local & free-first using FFmpeg + EditBro's fixed faster-whisper runner (no API key required).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media
from transcribe import apply_hinglish_transliteration, extract_wav, transcribe_with_faster_whisper


def is_url(target: str) -> bool:
    return bool(re.match(r"^https?://", target.strip(), re.IGNORECASE))


def download_video(url: str, out_dir: Path) -> Path:
    yt_dlp = shutil.which("yt-dlp")
    if not yt_dlp:
        raise RuntimeError("yt-dlp is not installed. Install via `pip install yt-dlp` or pass a local video path.")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_tpl = str(out_dir / "watched_source.%(ext)s")
    subprocess.run(
        [
            yt_dlp, "--no-playlist", "-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
            "--merge-output-format", "mp4", "-o", out_tpl, url,
        ],
        check=True,
    )
    matches = sorted(out_dir.glob("watched_source.*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise RuntimeError("yt-dlp completed without producing an output video file.")
    return matches[0]


def detect_scene_changes(video: Path, ffmpeg: str, duration: float, max_frames: int = 48) -> list[float]:
    """Extract sorted cut timestamps with adaptive scene threshold fallback."""
    for thresh in (0.28, 0.16, 0.08):
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{thresh})',showinfo", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        cuts = sorted({round(float(m), 3) for m in re.findall(r"pts_time:(\d+(?:\.\d+)?)", proc.stderr or "")})
        if len(cuts) >= 2 or thresh <= 0.08:
            if len(cuts) > max_frames:
                step = max(1, len(cuts) // max_frames)
                cuts = cuts[::step][:max_frames]
            return cuts
    return []


def compute_pacing_metrics(scene_times: list[float], duration: float) -> dict:
    """Compute shot distribution, cuts/min, and 0-10s hook density matching claude-watch grammar."""
    dur = max(0.5, float(duration))
    clean = sorted({t for t in scene_times if 0.08 < t < dur - 0.08})
    bounds = [0.0] + clean + [dur]
    shots = [round(bounds[i + 1] - bounds[i], 2) for i in range(len(bounds) - 1)]
    cuts_per_min = round((len(clean) / dur) * 60.0, 2)
    hook_cuts_10s = len([t for t in clean if t <= 10.0])
    med = round(statistics.median(shots), 2) if shots else round(dur, 2)
    profile = (
        "Hyper-Fast Short-Form" if med < 1.8 else
        "Tight Creator Pacing" if med < 3.2 else
        "Documentary / Explainer" if med < 6.0 else
        "Slow / Talking-Head Hold"
    )
    return {
        "total_cuts": len(clean),
        "cuts_per_minute": cuts_per_min,
        "hook_0_to_10s_cuts": hook_cuts_10s,
        "mean_shot_sec": round(statistics.mean(shots), 2) if shots else round(dur, 2),
        "median_shot_sec": med,
        "min_shot_sec": round(min(shots), 2) if shots else round(dur, 2),
        "max_shot_sec": round(max(shots), 2) if shots else round(dur, 2),
        "pacing_profile": profile,
        "shot_lengths_sec": shots[:40],
    }


def extract_watch_frames(video: Path, out_dir: Path, cuts: list[float], duration: float) -> dict:
    """Extract 0-10s dense hook contact sheet + scene-change keyframes."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found. Run `python scripts/doctor.py --auto-install`.")

    frames_dir = out_dir / "frames"
    hook_dir = out_dir / "hook_0_10s"
    frames_dir.mkdir(parents=True, exist_ok=True)
    hook_dir.mkdir(parents=True, exist_ok=True)

    # 1. Dense 0-10s hook microscope @ 2 fps + contact sheet
    hook_span = min(10.0, max(1.0, duration))
    hook_sheet = out_dir / "hook_microscope.jpg"
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error", "-t", f"{hook_span:.2f}", "-i", str(video),
            "-vf", "fps=2,scale=360:-1", str(hook_dir / "hook_%02d.jpg"),
        ],
        check=False,
    )
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error", "-t", f"{hook_span:.2f}", "-i", str(video),
            "-vf", "fps=2,scale=360:-1,tile=5x4:padding=4:color=0x111116", "-frames:v", "1", "-update", "1", str(hook_sheet),
        ],
        check=False,
    )

    # 2. Scene-change representative frames (or uniform fallback)
    samples = [0.2] + cuts[:24] if cuts else [round(duration * r, 2) for r in (0.05, 0.25, 0.5, 0.75, 0.92)]
    scene_paths: list[str] = []
    for idx, ts in enumerate(samples[:16], 1):
        fp = frames_dir / f"scene_{idx:02d}_{ts:.2f}s.jpg"
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=640:-1", str(fp)],
            check=False,
        )
        if fp.exists():
            scene_paths.append(str(fp))

    return {
        "hook_sheet": str(hook_sheet) if hook_sheet.exists() else None,
        "hook_frames": [str(p) for p in sorted(hook_dir.glob("*.jpg"))],
        "scene_frames": scene_paths,
    }


def watch_video(
    source: str,
    out_dir: Path,
    skip_transcribe: bool = False,
    hinglish: bool = False,
    model_size: str = "base",
) -> dict:
    """Download/open video, extract scene frames + 0-10s hook microscope, measure pacing & transcribe offline."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found. Run `python scripts/doctor.py --auto-install`.")

    out_dir.mkdir(parents=True, exist_ok=True)
    src_video = download_video(source, out_dir / "download") if is_url(source) else Path(source).resolve()
    if not src_video.exists():
        raise FileNotFoundError(f"Video not found: {src_video}")

    meta = probe_media(src_video)
    duration = float(meta.get("duration") or 0.0)
    cuts = detect_scene_changes(src_video, ffmpeg, duration)
    pacing = compute_pacing_metrics(cuts, duration)
    frames_info = extract_watch_frames(src_video, out_dir, cuts, duration)

    transcript = {"language": "unknown", "segments": [], "words": []}
    if not skip_transcribe:
        tmp_wav = out_dir / "_watch_16k.wav"
        try:
            extract_wav(src_video, tmp_wav)
            transcript = transcribe_with_faster_whisper(tmp_wav, model_size, "auto")
            if hinglish:
                transcript = apply_hinglish_transliteration(transcript)
        except Exception as exc:
            transcript = {"language": "error", "error": str(exc), "segments": [], "words": []}
        finally:
            if tmp_wav.exists():
                tmp_wav.unlink()

    hook_words = [w for w in transcript.get("words", []) if float(w.get("end", 0)) <= 10.5]
    hook_text = " ".join(w.get("word", "") for w in hook_words).strip()

    report_md = out_dir / "watch_report.md"
    md_lines = [
        f"# Video Watch Report — `{src_video.name}`",
        "",
        f"- **Resolution:** `{meta['width']}x{meta['height']}` @ `{meta['fps']} fps` · **Duration:** `{duration:.2f}s`",
        f"- **Pacing Profile:** `{pacing['pacing_profile']}` (`{pacing['cuts_per_minute']} cuts/min`, median shot `{pacing['median_shot_sec']}s`)",
        f"- **0–10s Hook Microscope:** `{pacing['hook_0_to_10s_cuts']}` scene cuts · `{len(frames_info['hook_frames'])}` dense frames (`{frames_info['hook_sheet'] or 'n/a'}`)",
        f"- **Opening 10s Spoken Hook:** {hook_text or '(no speech detected)'}",
        "",
        "## Scene Keyframes Extracted",
        *[f"- `{p}`" for p in frames_info["scene_frames"]],
        "",
        "## Full Transcript Segments",
        *[f"- `[{s['start']:.2f}s -> {s['end']:.2f}s]` {s['text']}" for s in transcript.get("segments", [])],
    ]
    report_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    summary = {
        "status": "watched",
        "source": str(src_video),
        "media": meta,
        "pacing": pacing,
        "scene_timestamps": cuts,
        "frames": frames_info,
        "transcript_segments": len(transcript.get("segments", [])),
        "transcript_words": len(transcript.get("words", [])),
        "hook_text_0_10s": hook_text,
        "report_md": str(report_md),
    }
    (out_dir / "watch_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Watch any local video or URL like an editor (scene frames + 0-10s hook + pacing + Whisper)")
    parser.add_argument("source", help="Local video path or HTTP(S) URL")
    parser.add_argument("--out-dir", required=True, help="Output folder for frames, hook microscope, and watch_report.md")
    parser.add_argument("--model", default="base", help="Local faster-whisper model size")
    parser.add_argument("--hinglish", action="store_true", help="Romanize Devanagari Hindi speech to Hinglish")
    parser.add_argument("--no-transcribe", action="store_true", help="Skip Whisper transcription (frames & pacing only)")
    args = parser.parse_args()

    res = watch_video(
        args.source,
        Path(args.out_dir).resolve(),
        skip_transcribe=args.no_transcribe,
        hinglish=args.hinglish,
        model_size=args.model,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
