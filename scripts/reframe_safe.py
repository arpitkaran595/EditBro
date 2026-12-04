"""Cross-platform 16:9 / 9:16 / 1:1 / 4:5 smart reframe, subject salience tracking & safe-zone QA overlay."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media

TARGETS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}

SAFE_ZONES_9_16 = {
    "universal": (72, 240, 848, 1200),
    "reels": (60, 220, 880, 1280),
    "tiktok": (60, 180, 860, 1280),
    "shorts": (60, 190, 870, 1290),
}


def estimate_subject_x_ratio(src: Path) -> float:
    """Inspect sampled frames with Pillow + NumPy gradient energy to center on the primary horizontal subject."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return 0.5
    meta = probe_media(src)
    dur = float(meta.get("duration") or 1.0)
    with tempfile.TemporaryDirectory(prefix="eb_track_") as td:
        sample_ts = [round(dur * r, 2) for r in (0.15, 0.45, 0.75)]
        centers: list[float] = []
        for idx, ts in enumerate(sample_ts):
            jpg = Path(td) / f"f{idx}.jpg"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=160:-1", str(jpg)],
                check=False,
            )
            if not jpg.exists():
                continue
            arr = np.asarray(Image.open(jpg).convert("L"), dtype=np.float32)
            # Focus on upper-middle 70% vertically (typical face/subject zone) and weight horizontal gradient contrast
            h, w = arr.shape
            roi = arr[: max(2, int(h * 0.75)), :]
            gx = np.abs(np.diff(roi, axis=1, prepend=roi[:, :1]))
            col_weights = np.sum(gx ** 1.4, axis=0)
            total = float(np.sum(col_weights))
            if total > 1e-3:
                xs = np.arange(w, dtype=np.float32)
                cx = float(np.sum(xs * col_weights) / total) / max(1, w)
                centers.append(cx)
        if not centers:
            return 0.5
        return float(np.clip(np.median(centers), 0.15, 0.85))


def reframe_video(src: Path, out: Path, target: str, mode: str) -> None:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    tw, th = TARGETS[target]
    out.parent.mkdir(parents=True, exist_ok=True)

    if mode in ("smart-crop", "face-track"):
        cx_ratio = estimate_subject_x_ratio(src) if mode == "face-track" else 0.5
        # Scale up to cover target rectangle cleanly, then clamp horizontal crop around estimated subject center
        vf = (
            f"scale=w={tw}:h={th}:force_original_aspect_ratio=increase,"
            f"crop={tw}:{th}:x='min(iw-{tw},max(0,iw*{cx_ratio:.3f}-{tw}/2))':y='(ih-{th})/3',"
            "setsar=1"
        )
        cmd = [
            ffmpeg, "-y", "-v", "error", "-i", str(src), "-vf", vf,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out),
        ]
    else:  # blur-pad
        fc = (
            f"[0:v]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=24:6,eq=brightness=-0.12[bg];"
            f"[0:v]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]"
        )
        cmd = [
            ffmpeg, "-y", "-v", "error", "-i", str(src), "-filter_complex", fc, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out),
        ]
    subprocess.run(cmd, check=True)


def render_safe_guide(src: Path, out_png: Path, platform: str, timestamp: float = 1.0) -> None:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    meta = probe_media(src)
    w, h = meta["width"] or 1080, meta["height"] or 1920
    sx, sy, sw, sh = SAFE_ZONES_9_16.get(platform, SAFE_ZONES_9_16["universal"])
    rx, ry = w / 1080.0, h / 1920.0
    bx, by, bw, bh = int(sx * rx), int(sy * ry), int(sw * rx), int(sh * ry)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"drawbox=x=0:y=0:w={w}:h={by}:color=red@0.25:t=fill,"
        f"drawbox=x=0:y={by + bh}:w={w}:h={h - (by + bh)}:color=red@0.25:t=fill,"
        f"drawbox=x={bx + bw}:y={by}:w={w - (bx + bw)}:h={bh}:color=red@0.20:t=fill,"
        f"drawbox=x={bx}:y={by}:w={bw}:h={bh}:color=lime@0.9:t=4"
    )
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-ss", str(min(timestamp, max(0.1, meta["duration"] * 0.85))), "-i", str(src), "-vf", vf, "-frames:v", "1", str(out_png)],
        check=True,
    )


def compress_to_max_mb(src: Path, out: Path, max_mb: float) -> Path:
    """Re-encode cleanly under a strict file-size budget (e.g., 18 MB for mobile/WhatsApp sharing)."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    meta = probe_media(src)
    dur = max(1.0, float(meta.get("duration") or 1.0))
    total_kbps = max(250, int((max_mb * 8192.0 * 0.92) / dur))
    a_kbps = 128 if meta.get("audio_codec") else 0
    v_kbps = max(150, total_kbps - a_kbps)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y", "-v", "error", "-i", str(src),
        "-c:v", "libx264", "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.25)}k", "-bufsize", f"{v_kbps * 2}k",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if meta.get("audio_codec"):
        cmd.extend(["-c:a", "aac", "-b:a", f"{a_kbps}k"])
    cmd.extend(["-movflags", "+faststart", str(out)])
    subprocess.run(cmd, check=True)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Reframe video with optional subject salience tracking & inspect safe margins")
    parser.add_argument("--input", required=True, help="Input video file")
    parser.add_argument("--target", choices=list(TARGETS.keys()), default="9:16")
    parser.add_argument("--mode", choices=["smart-crop", "face-track", "blur-pad"], default="face-track")
    parser.add_argument("--out", help="Reframed MP4 output path")
    parser.add_argument("--max-mb", type=float, help="Optional target size cap in MB (e.g. 18 for <20MB mobile/WhatsApp delivery)")
    parser.add_argument("--guide-overlay", help="Optional safe-zone check PNG output path")
    parser.add_argument("--platform", choices=list(SAFE_ZONES_9_16.keys()), default="universal")
    args = parser.parse_args()

    src = Path(args.input).resolve()
    result: dict = {"input": str(src), "mode": args.mode}
    if args.out:
        out = Path(args.out).resolve()
        if args.max_mb and args.max_mb > 0:
            reframe_tmp = out.with_name(f"_precap_{out.name}")
            reframe_video(src, reframe_tmp, args.target, args.mode)
            compress_to_max_mb(reframe_tmp, out, args.max_mb)
            if reframe_tmp.exists():
                reframe_tmp.unlink()
            result["max_mb_target"] = args.max_mb
        else:
            reframe_video(src, out, args.target, args.mode)
        result["reframed"] = str(out)
        result["media"] = probe_media(out)
        result["size_mb"] = round(out.stat().st_size / (1024 * 1024), 2)
    if args.guide_overlay:
        guide = Path(args.guide_overlay).resolve()
        render_safe_guide(Path(result.get("reframed", src)), guide, args.platform)
        result["guide_overlay"] = str(guide)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
