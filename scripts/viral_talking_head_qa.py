#!/usr/bin/env python3
"""
EditBro — Viral Talking Head EDITS Self-Checking QA Gate
Audits any rendered talking-head video against the user's script/timeline,
pacing laws, anti-slop visual hygiene, audio loudness/SFX density, and
mandatory layer-by-layer editable AE/Premiere project bundle.

Usage:
  python scripts/viral_talking_head_qa.py \
    --video deliverables/final.mp4 \
    --timeline work/timeline.json \
    --script work/script.txt \
    --project-dir deliverables/MyProject_EditBro_Project \
    --out-dir renders/qa
"""

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def ffprobe_meta(video_path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return {}
    data = json.loads(res.stdout)
    vs = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    aus = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    fps_str = vs.get("r_frame_rate", "30/1")
    num, den = (int(x) for x in fps_str.split("/")) if "/" in fps_str else (30, 1)
    return {
        "duration": float(data.get("format", {}).get("duration", 0) or 0),
        "width": int(vs.get("width", 0) or 0),
        "height": int(vs.get("height", 0) or 0),
        "fps": round(num / max(den, 1), 2),
        "has_audio": bool(aus),
    }


def measure_audio_loudness_and_sfx(video_path: Path, tmp_wav: Path) -> dict:
    # Loudness via ffmpeg ebur128
    cmd_ebur = [
        "ffmpeg", "-i", str(video_path), "-af", "ebur128=peak=true",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd_ebur, capture_output=True, text=True)
    stderr = res.stderr
    lufs_m = re.findall(r"I:\s*(-?\d+\.\d+)\s*LUFS", stderr)
    peak_m = re.findall(r"Peak:\s*(-?\d+\.\d+)\s*dBFS", stderr)
    lufs = float(lufs_m[-1]) if lufs_m else -99.0
    true_peak = float(peak_m[-1]) if peak_m else 0.0

    # Transient density & dead-air check via 16kHz mono wav
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video_path),
         "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(tmp_wav)],
        capture_output=True
    )
    dead_air_gaps = 0
    sfx_rate = 0.0
    if tmp_wav.exists():
        import scipy.io.wavfile as wavfile
        sr, sig = wavfile.read(str(tmp_wav))
        if sig.size > 0:
            sig = sig.astype(np.float32) / 32768.0
            win = int(sr * 0.05)
            n = max(1, len(sig) // win)
            env = np.array([np.sqrt(np.mean(sig[i*win:(i+1)*win]**2) + 1e-9) for i in range(n)])
            env_db = 20.0 * np.log10(env)
            # Dead air > 0.65s (13 consecutive 50ms windows < -40dB)
            silent = env_db < -40.0
            run = 0
            for s in silent:
                if s:
                    run += 1
                else:
                    if run >= 13:
                        dead_air_gaps += 1
                    run = 0
            diff = np.diff(env_db)
            transients = int(np.sum((diff > 7.0) & (env_db[1:] > -25.0)))
            sfx_rate = round(transients / max(len(sig) / sr, 0.1), 2)
        tmp_wav.unlink(missing_ok=True)

    return {
        "integrated_lufs": lufs,
        "true_peak_dbtp": true_peak,
        "dead_air_gaps_over_650ms": dead_air_gaps,
        "transient_hits_per_sec": sfx_rate,
    }


def inspect_visual_pacing_and_hygiene(video_path: Path, sheet_out: Path, meta: dict) -> dict:
    cap = cv2.VideoCapture(str(video_path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps = meta.get("fps", 30.0) or 30.0
    dur = meta.get("duration", total / fps)

    step = max(1, int(round(fps / 8.0)))
    prev = None
    cut_times = [0.0]
    hook_motion = []
    high_sat_frames = 0
    sampled = 0
    idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % step == 0:
            sampled += 1
            small = cv2.resize(frame, (160, 284))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            # Flag garish neon/fake-gradient over-saturation
            if float(np.mean(hsv[:, :, 1])) > 165.0:
                high_sat_frames += 1
            t = idx / fps
            if prev is not None:
                d = float(np.mean(cv2.absdiff(gray, prev)))
                if t <= 2.5:
                    hook_motion.append(d)
                if d > 22.0 and (t - cut_times[-1]) >= 0.3:
                    cut_times.append(round(t, 2))
            prev = gray
        idx += 1

    cut_times.append(round(dur, 2))
    holds = [round(cut_times[i+1] - cut_times[i], 2) for i in range(len(cut_times) - 1)]
    max_hold = max(holds) if holds else dur
    avg_hold = round(float(np.mean(holds)), 2) if holds else dur

    # Build 20-frame (5x4) QA contact sheet
    cols, rows = 5, 4
    tw, th = 216, 384
    sheet = Image.new("RGB", (cols * tw, rows * th + 42), (14, 15, 18))
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 12), f"EditBro Viral Talking Head QA | {video_path.name} | {dur:.1f}s | max_hold={max_hold:.1f}s", fill=(240, 240, 240))
    for i in range(cols * rows):
        f_pos = int(round((i + 0.5) * (total - 1) / (cols * rows)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(total - 1, f_pos)))
        ret, frame = cap.read()
        if not ret:
            continue
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        im.thumbnail((tw, th))
        tile = Image.new("RGB", (tw, th), (10, 10, 12))
        tile.paste(im, ((tw - im.width)//2, (th - im.height)//2))
        td = ImageDraw.Draw(tile)
        td.rectangle([4, 4, 62, 24], fill=(0, 0, 0))
        td.text((8, 7), f"{f_pos/fps:5.2f}s", fill=(255, 220, 110))
        r, c = divmod(i, cols)
        sheet.paste(tile, (c * tw, r * th + 42))
    cap.release()
    sheet.save(sheet_out, quality=85)

    return {
        "visual_change_count": max(0, len(cut_times) - 2),
        "avg_beat_hold_sec": avg_hold,
        "max_static_hold_sec": round(max_hold, 2),
        "hook_0_2p5s_motion": round(float(np.mean(hook_motion)), 2) if hook_motion else 0.0,
        "garish_oversat_pct": round(100.0 * high_sat_frames / max(sampled, 1), 1),
        "contact_sheet": str(sheet_out),
    }


def check_script_coverage(script_path: Path | None, timeline_path: Path | None) -> dict:
    if not script_path or not script_path.exists():
        return {"checked": False, "coverage_pct": None, "note": "No --script supplied"}
    script_words = re.findall(r"[a-zA-Z0-9']+", script_path.read_text(encoding="utf-8").lower())
    if not script_words:
        return {"checked": False, "coverage_pct": None, "note": "Empty script"}
    if not timeline_path or not timeline_path.exists():
        return {"checked": False, "coverage_pct": None, "note": "No --timeline supplied"}
    tl_text = timeline_path.read_text(encoding="utf-8").lower()
    tl_words = set(re.findall(r"[a-zA-Z0-9']+", tl_text))
    matched = sum(1 for w in set(script_words) if w in tl_words)
    cov = round(100.0 * matched / max(len(set(script_words)), 1), 1)
    return {"checked": True, "unique_script_words": len(set(script_words)), "coverage_pct": cov}


def check_editable_project(project_dir: Path | None) -> dict:
    if not project_dir:
        return {"checked": False, "has_ae_jsx": False, "has_aep": False, "has_premiere_xml": False}
    open_dir = project_dir / "00_OPEN_PROJECT"
    base = open_dir if open_dir.exists() else project_dir
    has_jsx = any(base.glob("*.jsx"))
    has_aep = any(base.glob("*.aep"))
    has_xml = any(base.glob("*.xml"))
    return {
        "checked": True,
        "has_ae_jsx": has_jsx,
        "has_aep": has_aep,
        "has_premiere_xml": has_xml,
    }


def main():
    ap = argparse.ArgumentParser(description="EditBro Viral Talking Head Self-Check QA Gate")
    ap.add_argument("--video", required=True, help="Path to rendered MP4")
    ap.add_argument("--timeline", default=None, help="Path to timeline.json or words.json")
    ap.add_argument("--script", default=None, help="Path to user script.txt")
    ap.add_argument("--project-dir", default=None, help="Path to exported editable AE/Premiere bundle")
    ap.add_argument("--out-dir", default="renders/qa", help="Directory for qa_report.json & contact sheet")
    args = ap.parse_args()

    video_path = Path(args.video)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = ffprobe_meta(video_path)
    audio = measure_audio_loudness_and_sfx(video_path, out_dir / "_tmp_qa.wav")
    visual = inspect_visual_pacing_and_hygiene(video_path, out_dir / "qa_contact_sheet.jpg", meta)
    script_cov = check_script_coverage(Path(args.script) if args.script else None, Path(args.timeline) if args.timeline else None)
    proj = check_editable_project(Path(args.project_dir) if args.project_dir else None)

    score = 100
    blockers = []
    fixes = []

    # 1. Hook & Pacing
    if visual["hook_0_2p5s_motion"] < 1.8:
        score -= 12
        fixes.append("Hook (0-2.5s) feels static: add behind-subject kinetic word pop or punch-in reframe at 0.0-1.5s.")
    if visual["max_static_hold_sec"] > 4.2:
        score -= 12
        fixes.append(f"Longest visual hold is {visual['max_static_hold_sec']}s (> 4.2s): add reframe punch-in, B-roll cutaway, or editorial polarity card.")
    # 2. Anti-Slop Hygiene
    if visual["garish_oversat_pct"] > 15.0:
        score -= 15
        blockers.append(f"High oversaturation/neon-wash detected in {visual['garish_oversat_pct']}% of frames (violates zero fake-gradient/glow rule).")
    # 3. Audio & SFX
    lufs = audio["integrated_lufs"]
    if lufs < -16.5 or lufs > -11.5:
        score -= 10
        fixes.append(f"Integrated loudness is {lufs} LUFS (target -12.8 to -14.5 LUFS): re-run audio_master.py.")
    if audio["true_peak_dbtp"] > -0.5:
        score -= 8
        blockers.append(f"True peak {audio['true_peak_dbtp']} dBTP risks clipping (must be <= -0.8 dBTP).")
    if audio["dead_air_gaps_over_650ms"] > 2:
        score -= 10
        fixes.append(f"{audio['dead_air_gaps_over_650ms']} dead-air gaps > 650ms found: tighten jump-cuts via silence_cut.py.")
    if audio["transient_hits_per_sec"] < 0.35:
        score -= 8
        fixes.append("Low tactile SFX density (<0.35 hits/s): add non-repeating CC0 clicks/pops/whooshes locked to graphic entrances.")
    # 4. Script Coverage
    if script_cov.get("checked") and (script_cov.get("coverage_pct") or 0) < 75.0:
        score -= 15
        blockers.append(f"Script alignment coverage is only {script_cov['coverage_pct']}% (<75%): verify timeline covers all key script beats.")
    # 5. Editable AE / Premiere Project Mandate
    if proj.get("checked") and (not proj["has_ae_jsx"] or not proj["has_premiere_xml"]):
        score -= 20
        blockers.append("Missing layer-by-layer editable AE (.jsx/.aep) or Premiere (.xml) bundle: run scripts/export_project.py --build-aep.")

    score = max(0, score)
    passed = score >= 85 and len(blockers) == 0

    report = {
        "score": score,
        "passed": passed,
        "verdict": "PASS — Ready for delivery" if passed else "NEEDS_POLISH — Fix blockers/recommendations before delivery",
        "meta": meta,
        "visual": visual,
        "audio": audio,
        "script_alignment": script_cov,
        "editable_project": proj,
        "blockers": blockers,
        "recommended_fixes": fixes,
    }
    out_json = out_dir / "qa_report.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    sys.exit(0 if passed else 2)


if __name__ == "__main__":
    main()
