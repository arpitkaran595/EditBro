#!/usr/bin/env python3
"""
EditBro — Virtual Multi-Cam & Optical Motion-Blur Camera Choreographer
Transforms static tripod talking-head footage into agency-grade dynamic cinema:
  - Beat-locked multi-angle reframing (1.00x wide <-> 1.16x medium <-> 1.26x tight punch-in)
  - Smooth organic handheld micro-float (subtle dual-sine lens breathing, never robotic)
  - Real 5-tap radial zoom-blur whips (6 frames) on major beat transitions
  - Optional focus-point macro push-in (e.g., highlighting a ring/product in hand)
  - Subtle 35mm organic film grain & clean optical contrast curve (zero fake glow)

Run BEFORE subject_matte.py so rotoscope masks stay 100% pixel-locked to camera motion.
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


def radial_zoom_blur(frame: np.ndarray, strength: float, cx: float = 0.5, cy: float = 0.42) -> np.ndarray:
    """Fast 5-tap optical radial zoom blur (authentic AE CC Radial Fast Blur feel)."""
    if strength <= 0.002:
        return frame
    h, w = frame.shape[:2]
    acc = frame.astype(np.float32)
    taps = 5
    px, py = w * cx, h * cy
    for i in range(1, taps):
        s = 1.0 + strength * (i / taps)
        M = np.array([[s, 0, px * (1 - s)], [0, s, py * (1 - s)]], dtype=np.float32)
        warped = cv2.warpAffine(frame, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
        acc += warped.astype(np.float32)
    return np.clip(acc / taps, 0, 255).astype(np.uint8)


def default_beats_from_duration(dur: float) -> list[dict]:
    """Generates rhythmic multi-cam beats every ~2.8–3.8s if no custom schedule is passed."""
    scales = [1.02, 1.17, 1.05, 1.24, 1.03, 1.18, 1.06, 1.22]
    beats = []
    t = 0.0
    i = 0
    while t < dur:
        step = 2.8 if i == 0 else (3.4 if i % 2 == 1 else 3.0)
        t_end = min(dur, t + step)
        sc = scales[i % len(scales)]
        beats.append({
            "in_sec": round(t, 2),
            "out_sec": round(t_end, 2),
            "scale": sc,
            "cx": 0.50,
            "cy": 0.36 if sc > 1.12 else 0.42,
            "whip_in": i > 0 and abs(sc - scales[(i - 1) % len(scales)]) >= 0.12,
        })
        t = t_end
        i += 1
    return beats


def choreograph_video(
    input_path: Path,
    output_path: Path,
    beats: list[dict],
    target_w: int = 1080,
    target_h: int = 1920,
    target_fps: float = 30.0,
    grain_strength: float = 3.2,
    handheld_px: float = 3.5,
):
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {input_path}")

    src_fps = cap.get(cv2.CAP_PROP_FPS) or target_fps
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    dur = total_frames / src_fps
    if not beats:
        beats = default_beats_from_duration(dur)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_vid = output_path.with_suffix(".choreo_tmp.mp4")

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{target_w}x{target_h}", "-pix_fmt", "bgr24",
        "-r", f"{src_fps:.4f}", "-i", "-",
        "-i", str(input_path),
        "-map", "0:v:0", "-map", "1:a:0?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest", str(tmp_vid)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    rng = np.random.default_rng(42)

    # Pre-sort beats
    beats = sorted(beats, key=lambda b: float(b["in_sec"]))
    frame_idx = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            t = frame_idx / src_fps

            # Find active beat + previous beat for smooth expoOut camera interpolation (no abrupt 1-frame crop jumps)
            active_idx = 0
            for bi, b in enumerate(beats):
                if float(b["in_sec"]) <= t <= float(b["out_sec"]) + 0.05:
                    active_idx = bi
                    break
            active = beats[active_idx]
            prev_beat = beats[active_idx - 1] if active_idx > 0 else active

            t0 = float(active["in_sec"])
            t1 = max(t0 + 0.2, float(active["out_sec"]))
            local_u = max(0.0, min(1.0, (t - t0) / (t1 - t0)))

            target_sc = float(active.get("scale", 1.02)) + float(active.get("drift", 0.035)) * local_u
            prev_end_sc = float(prev_beat.get("scale", 1.02)) + float(prev_beat.get("drift", 0.035))
            # Smooth 260ms AE expoOut ease between beats (unless explicit hard_cut=True)
            ease_dur = 0.0 if active.get("hard_cut") else 0.26
            if active_idx > 0 and ease_dur > 0 and (t - t0) < ease_dur:
                eu = 1.0 - (2.0 ** (-10.0 * ((t - t0) / ease_dur)))
                sc = prev_end_sc + (target_sc - prev_end_sc) * eu
                cx = float(prev_beat.get("cx", 0.50)) + (float(active.get("cx", 0.50)) - float(prev_beat.get("cx", 0.50))) * eu
                cy = float(prev_beat.get("cy", 0.38)) + (float(active.get("cy", 0.38)) - float(prev_beat.get("cy", 0.38))) * eu
            else:
                sc = target_sc
                cx = float(active.get("cx", 0.50))
                cy = float(active.get("cy", 0.38))

            # Subtle organic handheld lens breathing
            hx = handheld_px * (0.65 * math.sin(t * 1.15) + 0.35 * math.cos(t * 2.41))
            hy = handheld_px * (0.65 * math.cos(t * 0.93) + 0.35 * math.sin(t * 1.87))

            # Fit & crop cleanly to target_w x target_h at scale `sc`
            sh, sw = frame.shape[:2]
            cover = max(target_w / sw, target_h / sh) * sc
            rw, rh = int(round(sw * cover)), int(round(sh * cover))
            resized = cv2.resize(frame, (rw, rh), interpolation=cv2.INTER_LINEAR)

            x0 = int(round((rw - target_w) * cx + hx))
            y0 = int(round((rh - target_h) * cy + hy))
            x0 = max(0, min(rw - target_w, x0))
            y0 = max(0, min(rh - target_h, y0))
            out = resized[y0:y0 + target_h, x0:x0 + target_w]

            # 6-frame optical radial zoom-blur whip on beat entry
            if active.get("whip_in") and (t - t0) < 0.20:
                whip_u = 1.0 - (t - t0) / 0.20
                out = radial_zoom_blur(out, strength=0.085 * (whip_u ** 1.5), cx=cx, cy=cy)

            # Subtle organic 35mm grain (breaks flat digital phone look without mud)
            if grain_strength > 0.1:
                noise = rng.normal(0, grain_strength, (target_h // 2, target_w // 2, 1)).astype(np.float32)
                noise_up = cv2.resize(noise, (target_w, target_h), interpolation=cv2.INTER_NEAREST)[:, :, None]
                out = np.clip(out.astype(np.float32) + noise_up, 0, 255).astype(np.uint8)

            proc.stdin.write(out.tobytes())
            frame_idx += 1
    finally:
        cap.release()
        if proc.stdin:
            proc.stdin.close()
        ret_code = proc.wait()
        if ret_code != 0:
            raise RuntimeError(f"FFmpeg failed with code {ret_code}")

    if output_path.exists():
        output_path.unlink()
    tmp_vid.replace(output_path)
    print(json.dumps({"status": "ok", "frames": frame_idx, "beats": len(beats), "out": str(output_path)}))


def main():
    ap = argparse.ArgumentParser(description="EditBro Virtual Multi-Cam & Motion-Blur Choreographer")
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--beats-json", default=None, help="Optional JSON file with list of {in_sec,out_sec,scale,cx,cy,whip_in}")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--grain", type=float, default=2.8)
    args = ap.parse_args()

    beats = []
    if args.beats_json and Path(args.beats_json).exists():
        beats = json.loads(Path(args.beats_json).read_text(encoding="utf-8"))
    choreograph_video(
        Path(args.input), Path(args.out), beats,
        target_w=args.width, target_h=args.height, grain_strength=args.grain
    )


if __name__ == "__main__":
    main()
