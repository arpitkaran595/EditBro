"""Zero-token deterministic footage classifier & EditBro smart director router.

Inspects any raw video file locally (resolution, aspect ratio, duration, speech density
via FFmpeg silencedetect, scene-cut frequency, and optional face/person detection) and
returns a compact JSON recommendation so EditBro picks the exact right Capability Suite,
workflow, and pro style pack even when the user writes a 3-word prompt ("edit this").
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media


def _measure_speech_and_cuts(ffmpeg: str, video: Path, sample_sec: float = 25.0) -> dict:
    """Fast 1-pass FFmpeg probe on the first `sample_sec` seconds for silence ratio & scene changes."""
    cmd = [
        ffmpeg, "-v", "info", "-t", f"{sample_sec:.1f}", "-i", str(video),
        "-af", "silencedetect=noise=-35dB:d=0.45",
        "-vf", "select='gt(scene,0.32)',showinfo",
        "-f", "null", "-",
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    log = p.stderr or ""
    sil_durs = [float(m) for m in re.findall(r"silence_duration:\s*([0-9.]+)", log)]
    scene_hits = len(re.findall(r"Parsed_showinfo", log))
    total_sil = sum(sil_durs)
    return {
        "sampled_sec": sample_sec,
        "silence_segments": len(sil_durs),
        "silence_sec": round(total_sil, 2),
        "scene_cuts_in_sample": scene_hits,
    }


def _detect_person_present(ffmpeg: str, video: Path) -> bool | None:
    """Optional fast 1-frame check with MediaPipe if installed in isolated venv."""
    try:
        import mediapipe as mp  # type: ignore
        import numpy as np
        from PIL import Image
        import tempfile
    except Exception:
        return None

    with tempfile.TemporaryDirectory() as td:
        frame_p = Path(td) / "f.jpg"
        r = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", "1.0", "-i", str(video), "-frames:v", "1", str(frame_p)],
            capture_output=True,
        )
        if r.returncode != 0 or not frame_p.exists():
            return None
        img = np.array(Image.open(frame_p).convert("RGB"))
        try:
            with mp.solutions.face_detection.FaceDetection(min_detection_confidence=0.45) as fd:
                res = fd.process(img)
                return bool(res.detections)
        except Exception:
            return None


def classify_footage(video_path: Path) -> dict:
    ffmpeg, _ = find_ffmpeg_pair()
    info = probe_media(video_path)
    w = int(info.get("width") or 0)
    h = int(info.get("height") or 0)
    dur = float(info.get("duration") or 0.0)
    has_audio = bool(info.get("has_audio", True))
    aspect = "9:16" if (h > w and w > 0) else ("1:1" if (w == h and w > 0) else "16:9")

    sample_sec = min(25.0, max(3.0, dur if dur > 0 else 15.0))
    metrics = _measure_speech_and_cuts(ffmpeg, video_path, sample_sec=sample_sec)
    speech_ratio = max(0.0, 1.0 - (metrics["silence_sec"] / max(1.0, sample_sec))) if has_audio else 0.0
    cuts_per_min = round((metrics["scene_cuts_in_sample"] / max(1.0, sample_sec)) * 60.0, 1)
    person = _detect_person_present(ffmpeg, video_path)

    # Deterministic classification tree
    if person is True or (has_audio and speech_ratio >= 0.35 and cuts_per_min < 12.0 and dur <= 300.0):
        category = "talking_head"
        suite = "Suite 1 — Talking-Head & Viral Short-Form"
        workflow = "workflows/02-talking-head-reel.md"
        style_pack = "moonshot-shortform-pro" if aspect == "9:16" else "viral-talking-head-edits"
        rationale = "Continuous spoken delivery with low cut density / person in frame -> pro talking-head edit with silence trim, behind-speaker titles, pattern interrupts, and word-locked captions."
    elif aspect == "16:9" and has_audio and speech_ratio >= 0.30 and dur > 300.0:
        category = "longform_documentary"
        suite = "Suite 3 — Documentary, 3D & Code-Drawn Film"
        workflow = "workflows/05-longform-documentary.md"
        style_pack = "vox-editorial-paper"
        rationale = "Long-form landscape narration -> documentary pacing, archival boards, maps, counters, and chapter markers."
    elif aspect == "16:9" and cuts_per_min < 8.0 and person is not True:
        category = "screen_demo_or_saas"
        suite = "Suite 2 — Launch Film, SaaS & Kinetic Motion"
        workflow = "workflows/06-launch-and-behance.md"
        style_pack = "saas-launch-cinema"
        rationale = "Landscape UI/screen recording without face -> 60fps zoom choreography, cursor focus, bento callouts, and studio audio."
    else:
        category = "broll_montage"
        suite = "Suite 2 — Launch Film, SaaS & Kinetic Motion"
        workflow = "workflows/12-music-video-and-3d-shorts.md"
        style_pack = "iman-luxury-noir" if aspect == "9:16" else "warm-paper-monograph"
        rationale = "High visual cut density or silent B-roll -> beat-synced montage, kinetic typography, color cohesion, and engineered audio."

    return {
        "file": str(video_path),
        "width": w,
        "height": h,
        "aspect": aspect,
        "duration_sec": round(dur, 2),
        "has_audio": has_audio,
        "speech_ratio": round(speech_ratio, 2),
        "cuts_per_min": cuts_per_min,
        "person_detected": person,
        "category": category,
        "recommended_suite": suite,
        "recommended_workflow": workflow,
        "recommended_style_pack": style_pack,
        "rationale": rationale,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic zero-token raw footage classifier for EditBro")
    ap.add_argument("video", help="Path to raw video file")
    args = ap.parse_args()
    vp = Path(args.video).resolve()
    if not vp.exists():
        print(json.dumps({"error": f"File not found: {vp}"}))
        return 1
    print(json.dumps(classify_footage(vp), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
