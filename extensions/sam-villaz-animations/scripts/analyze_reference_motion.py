"""sam-villaz-animations · Reference-to-Animation Deep Motion Analyzer.

Accepts:
  - Local video file (.mp4, .mov, .mkv, .webm) or animated .gif
  - A folder of ordered reference frame images (.png, .jpg, .jpeg, .webp)
  - A publicly accessible URL (uses yt-dlp or direct HTTP; respects access restrictions and
    cleanly returns status='need_local_file' if blocked — never fakes analysis)

Outputs (in --out-dir):
  - frames/                    extracted PNG frames (time-stamped)
  - reference_contact_sheet.jpg  labelled visual sheet for human + agent inspection
  - motion_analysis.json       quantitative metadata, palette, motion curve, keyframes, bbox trajectory
  - motion_analysis.md         concise human/agent summary

Usage:
  python analyze_reference_motion.py <video|gif|frames_dir|url> --out-dir <dir> [--samples 12] [--json]
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent


def _reexec_in_venv_if_needed() -> None:
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
        return
    except ImportError:
        pass
    home = Path.home() / ".editbro" / "venv"
    for cand in (home / "Scripts" / "python.exe", home / "bin" / "python"):
        if cand.exists() and Path(sys.executable).resolve() != cand.resolve() and not os.environ.get("SV_ANALYZE_REEXEC"):
            env = dict(os.environ, SV_ANALYZE_REEXEC="1")
            raise SystemExit(subprocess.call([str(cand), str(Path(__file__).resolve()), *sys.argv[1:]], env=env))


def is_url(src: str) -> bool:
    return bool(re.match(r"^https?://", src.strip(), re.I))


def fetch_url(url: str, out_dir: Path) -> tuple[Path | None, str | None]:
    """Attempt authorized retrieval of a public URL via direct download or yt-dlp.
    Respects site restrictions: never bypasses auth/CAPTCHAs; returns (None, reason) if blocked."""
    dl_dir = out_dir / "source"
    dl_dir.mkdir(parents=True, exist_ok=True)
    # 1) Direct media file URL
    if re.search(r"\.(mp4|mov|webm|gif)(\?.*)?$", url, re.I):
        ext = re.search(r"\.(mp4|mov|webm|gif)", url, re.I).group(1).lower()
        target = dl_dir / f"reference.{ext}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EditBro-ReferenceAnalyzer/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp, open(target, "wb") as f:
                shutil.copyfileobj(resp, f)
            if target.exists() and target.stat().st_size > 1024:
                return target, None
        except Exception as exc:
            return None, f"Direct download failed ({exc}). Please download the video/screen recording and provide the local file."

    # 2) Public platform URL via yt-dlp (if installed)
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        return None, "yt-dlp is not installed on PATH. Please upload/provide the downloaded MP4/MOV/GIF or screen recording."
    out_tpl = str(dl_dir / "reference.%(ext)s")
    r = subprocess.run(
        [ytdlp, "--no-playlist", "-f", "best[ext=mp4]/best", "--max-filesize", "150M", "-o", out_tpl, url],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        return None, f"Could not retrieve URL (site may require login or restrict downloads): {' | '.join(err)}. Please upload the video or a screen recording."
    files = sorted(dl_dir.glob("reference.*"), key=lambda p: p.stat().st_size, reverse=True)
    if not files:
        return None, "Download produced no media file. Please provide a local video or screen recording."
    return files[0], None


def probe_media(path: Path) -> dict:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,format_name:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,pix_fmt",
         "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {r.stderr.strip()}")
    data = json.loads(r.stdout)
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        raise RuntimeError(f"No video stream found in {path}")
    fps_s = v.get("r_frame_rate", "30/1")
    num, den = (fps_s.split("/") + ["1"])[:2]
    fps = round(float(num) / max(1.0, float(den)), 3)
    w, h = int(v["width"]), int(v["height"])
    dur = float(data.get("format", {}).get("duration") or 0)
    if dur <= 0 and v.get("nb_frames") and str(v["nb_frames"]).isdigit():
        dur = int(v["nb_frames"]) / max(1.0, fps)
    g = math.gcd(w, h) or 1
    aspect = f"{w // g}:{h // g}"
    # common friendly ratios
    ratio = w / max(1, h)
    if abs(ratio - 9 / 16) < 0.03:
        aspect = "9:16"
    elif abs(ratio - 16 / 9) < 0.03:
        aspect = "16:9"
    elif abs(ratio - 1.0) < 0.03:
        aspect = "1:1"
    elif abs(ratio - 4 / 5) < 0.03:
        aspect = "4:5"
    return {
        "width": w, "height": h, "aspect_ratio": aspect, "fps": fps,
        "duration": round(dur, 3), "codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"), "has_alpha": "a" in str(v.get("pix_fmt", "")).lower(),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def extract_frames_from_video(video: Path, meta: dict, frames_dir: Path, samples: int) -> list[tuple[float, Path]]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    dur = max(0.2, meta["duration"])
    n = max(6, min(samples, 30))
    # evenly spaced timestamps from 0.0 to dur - 1 frame
    end_t = max(0.0, dur - (1.0 / max(10.0, meta["fps"])))
    times = [round(end_t * i / max(1, n - 1), 3) for i in range(n)]
    out: list[tuple[float, Path]] = []
    for idx, t in enumerate(times):
        p = frames_dir / f"frame_{idx:02d}_{t:.2f}s.png"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(p)],
            check=True,
        )
        if p.exists():
            out.append((t, p))
    return out


def load_frames_from_dir(folder: Path, fps: float = 30.0) -> tuple[dict, list[tuple[float, Path]]]:
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts)
    if not files:
        raise RuntimeError(f"No image frames found in {folder}")
    from PIL import Image
    with Image.open(files[0]) as im:
        w, h = im.size
    dur = round(len(files) / max(1.0, fps), 3)
    meta = {"width": w, "height": h, "aspect_ratio": f"{w}x{h}", "fps": fps, "duration": dur,
            "codec": "image_sequence", "pix_fmt": "rgba", "has_alpha": True, "has_audio": False}
    out = [(round(i / max(1.0, fps), 3), p) for i, p in enumerate(files)]
    return meta, out


def rgb_to_hex(rgb) -> str:
    return "#{:02X}{:02X}{:02X}".format(int(rgb[0]), int(rgb[1]), int(rgb[2]))


def analyze_frames(frame_list: list[tuple[float, Path]], meta: dict, out_dir: Path) -> dict:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    imgs_rgb = []
    for t, p in frame_list:
        im = Image.open(p).convert("RGB")
        imgs_rgb.append((t, p, np.array(im, dtype=np.uint8)))

    h, w = imgs_rgb[0][2].shape[:2]
    # Border median across frames -> reliable background estimate
    border_pixels = []
    for _, _, arr in imgs_rgb:
        top, bot = arr[:max(4, h // 40), :, :].reshape(-1, 3), arr[-max(4, h // 40):, :, :].reshape(-1, 3)
        left, right = arr[:, :max(4, w // 40), :].reshape(-1, 3), arr[:, -max(4, w // 40):, :].reshape(-1, 3)
        border_pixels.append(np.vstack([top, bot, left, right]))
    all_border = np.vstack(border_pixels)
    bg_rgb = np.median(all_border, axis=0)
    bg_hex = rgb_to_hex(bg_rgb)
    bg_std = float(np.mean(np.std(all_border, axis=0)))
    bg_type = "solid" if bg_std < 12 else ("gradient_or_textured" if bg_std < 40 else "video_or_complex")

    # Dominant accent colours across all sampled frames (downscaled for speed)
    accent_buckets: dict[int, list[tuple[int, int, int, float]]] = {}
    for _, _, arr in imgs_rgb:
        small = cv2.resize(arr, (96, max(16, int(96 * h / w))), interpolation=cv2.INTER_AREA)
        diff_bg = np.linalg.norm(small.astype(np.float32) - bg_rgb.astype(np.float32), axis=2)
        fg = small[diff_bg > 28]
        for px in fg[::max(1, len(fg) // 600)]:
            r_, g_, b_ = int(px[0]), int(px[1]), int(px[2])
            hh, ss, vv = colorsys.rgb_to_hsv(r_ / 255.0, g_ / 255.0, b_ / 255.0)
            if ss > 0.25 and vv > 0.18:
                bk = int(hh * 18) % 18
                accent_buckets.setdefault(bk, []).append((r_, g_, b_, ss * vv))
    ranked_accents = sorted(
        accent_buckets.values(),
        key=lambda items: len(items) * (sum(x[3] for x in items) / len(items)),
        reverse=True,
    )
    accents = []
    for items in ranked_accents[:4]:
        mean_c = (sum(x[0] for x in items) / len(items), sum(x[1] for x in items) / len(items), sum(x[2] for x in items) / len(items))
        accents.append(rgb_to_hex(mean_c))

    # Motion curve + per-frame foreground bbox / centroid / area trajectory
    prev_gray = None
    timeline = []
    motion_energies = []
    # Also compute pixel-wise temporal std to separate static vs animated regions
    stack = np.stack([cv2.resize(arr, (180, max(32, int(180 * h / w))), interpolation=cv2.INTER_AREA).astype(np.float32)
                      for _, _, arr in imgs_rgb], axis=0)
    temp_std = np.mean(np.std(stack, axis=0), axis=2)
    animated_pixel_ratio = round(float(np.mean(temp_std > 8.0)), 4)
    static_fg_ratio = round(float(np.mean((temp_std <= 8.0) & (np.linalg.norm(np.median(stack, axis=0) - bg_rgb, axis=2) > 25))), 4)

    for idx, (t, p, arr) in enumerate(imgs_rgb):
        gray = cv2.cvtColor(cv2.resize(arr, (270, max(48, int(270 * h / w))), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
        sh, sw = gray.shape
        if prev_gray is None:
            energy = 0.0
        else:
            energy = round(float(np.mean(cv2.absdiff(gray, prev_gray))) / 255.0, 4)
        prev_gray = gray
        motion_energies.append(energy)

        # Foreground mask relative to estimated background
        small_rgb = cv2.resize(arr, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        dist = np.linalg.norm(small_rgb - bg_rgb.astype(np.float32), axis=2)
        mask = (dist > 26).astype(np.uint8)
        ys, xs = np.where(mask > 0)
        if len(xs) > 10:
            x0, x1 = float(xs.min()) / sw, float(xs.max()) / sw
            y0, y1 = float(ys.min()) / sh, float(ys.max()) / sh
            cx, cy = float(xs.mean()) / sw, float(ys.mean()) / sh
            area = float(len(xs)) / (sw * sh)
            bbox = [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)]
        else:
            cx, cy, area, bbox = 0.5, 0.5, 0.0, None
        timeline.append({
            "index": idx, "t": t, "file": p.name, "motion_energy": energy,
            "fg_area_ratio": round(area, 4), "fg_centroid": [round(cx, 3), round(cy, 3)], "fg_bbox": bbox,
        })

    # Detect keyframes (local motion peaks + first/mid/last)
    key_indices = {0, len(timeline) - 1}
    if len(motion_energies) >= 3:
        mean_e = sum(motion_energies) / len(motion_energies)
        for i in range(1, len(motion_energies) - 1):
            if motion_energies[i] >= motion_energies[i - 1] and motion_energies[i] >= motion_energies[i + 1] and motion_energies[i] > mean_e * 0.8:
                key_indices.add(i)
    keyframes = [timeline[i]["t"] for i in sorted(key_indices)]

    # Classify motion phases
    active = [row["t"] for row in timeline if row["motion_energy"] > 0.008]
    phases = {
        "first_motion_s": active[0] if active else 0.0,
        "last_motion_s": active[-1] if active else meta["duration"],
        "peak_motion_s": timeline[int(np.argmax(motion_energies))]["t"] if motion_energies else 0.0,
        "max_motion_energy": max(motion_energies) if motion_energies else 0.0,
    }

    # Build labelled contact sheet for visual inspection
    cols = min(6, len(imgs_rgb))
    rows = math.ceil(len(imgs_rgb) / cols)
    tw = 240
    th = max(120, int(tw * h / w))
    sheet = Image.new("RGB", (cols * tw, rows * (th + 24)), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, (t, _, arr) in enumerate(imgs_rgb):
        r_i, c_i = divmod(i, cols)
        thumb = Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS)
        x0, y0 = c_i * tw, r_i * (th + 24)
        sheet.paste(thumb, (x0, y0 + 24))
        e = timeline[i]["motion_energy"]
        tag = f"#{i:02d} {t:.2f}s  m={e:.3f}" + (" *" if t in keyframes else "")
        draw.text((x0 + 6, y0 + 5), tag, fill=(255, 220, 80) if t in keyframes else (220, 220, 225))
    sheet_path = out_dir / "reference_contact_sheet.jpg"
    sheet.save(sheet_path, quality=92)

    return {
        "metadata": meta,
        "background": {"hex": bg_hex, "rgb": [int(x) for x in bg_rgb], "type": bg_type, "border_std": round(bg_std, 2)},
        "dominant_accents": accents,
        "regions": {"animated_pixel_ratio": animated_pixel_ratio, "static_fg_ratio": static_fg_ratio},
        "phases": phases,
        "keyframes_s": keyframes,
        "timeline": timeline,
        "contact_sheet": str(sheet_path),
    }


def write_markdown(analysis: dict, out_md: Path) -> None:
    m = analysis["metadata"]
    bg = analysis["background"]
    ph = analysis["phases"]
    lines = [
        "# Reference Motion Analysis",
        "",
        f"- **Dimensions:** {m['width']}×{m['height']} ({m['aspect_ratio']}) · **FPS:** {m['fps']} · **Duration:** {m['duration']} s · **Alpha:** {m['has_alpha']}",
        f"- **Background:** `{bg['hex']}` ({bg['type']}, border std {bg['border_std']})",
        f"- **Dominant accents:** {', '.join(f'`{c}`' for c in analysis['dominant_accents']) or 'none detected'}",
        f"- **Motion regions:** animated={analysis['regions']['animated_pixel_ratio']*100:.1f}% · static foreground={analysis['regions']['static_fg_ratio']*100:.1f}%",
        f"- **Motion phases:** first motion {ph['first_motion_s']} s · peak {ph['peak_motion_s']} s (energy {ph['max_motion_energy']}) · last motion {ph['last_motion_s']} s",
        f"- **Keyframes:** {', '.join(f'{t:.2f}s' for t in analysis['keyframes_s'])}",
        f"- **Contact sheet:** `{analysis['contact_sheet']}`",
        "",
        "## Frame-by-frame trajectory",
        "",
        "| # | Time (s) | Motion | FG Area | Centroid (x, y) | BBox (x0, y0, x1, y1) |",
        "|---|---|---|---|---|---|",
    ]
    for row in analysis["timeline"]:
        bb = ", ".join(f"{v:.2f}" for v in row["fg_bbox"]) if row["fg_bbox"] else "—"
        lines.append(f"| {row['index']:02d} | {row['t']:.2f} | {row['motion_energy']:.4f} | {row['fg_area_ratio']:.3f} | {row['fg_centroid'][0]:.2f}, {row['fg_centroid'][1]:.2f} | {bb} |")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    _reexec_in_venv_if_needed()
    ap = argparse.ArgumentParser(description="Analyze a motion graphics reference video/GIF/frames/URL")
    ap.add_argument("source", help="Local video/GIF path, frames folder, or public URL")
    ap.add_argument("--out-dir", required=True, help="Directory for frames, contact sheet, and analysis JSON/MD")
    ap.add_argument("--samples", type=int, default=12, help="Number of sampled frames (6..30)")
    ap.add_argument("--fps", type=float, default=30.0, help="FPS assumption when input is a frames directory")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    src = args.source

    if is_url(src):
        local_path, err = fetch_url(src, out_dir)
        if not local_path:
            res = {"status": "need_local_file", "url": src, "message": err}
            print(json.dumps(res, ensure_ascii=False) if args.json else f"CANNOT ACCESS URL: {err}", file=sys.stderr if not args.json else sys.stdout)
            return 3
        media_path = local_path
    else:
        media_path = Path(src).resolve()
        if not media_path.exists():
            msg = f"Reference source not found: {media_path}"
            print(json.dumps({"status": "error", "error": msg}) if args.json else f"Error: {msg}", file=sys.stderr if not args.json else sys.stdout)
            return 2

    try:
        if media_path.is_dir():
            meta, frame_list = load_frames_from_dir(media_path, args.fps)
        else:
            meta = probe_media(media_path)
            frame_list = extract_frames_from_video(media_path, meta, out_dir / "frames", args.samples)
        if not frame_list:
            raise RuntimeError("No frames could be extracted from the reference.")
        analysis = analyze_frames(frame_list, meta, out_dir)
        analysis["source"] = str(media_path)
        analysis["source_original"] = src
        (out_dir / "motion_analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
        write_markdown(analysis, out_dir / "motion_analysis.md")
    except Exception as exc:
        msg = str(exc)
        print(json.dumps({"status": "error", "error": msg}) if args.json else f"Error: {msg}", file=sys.stderr if not args.json else sys.stdout)
        return 1

    out = {"status": "ok", "source": str(media_path), "analysis_json": str(out_dir / "motion_analysis.json"),
           "analysis_md": str(out_dir / "motion_analysis.md"), "contact_sheet": analysis["contact_sheet"],
           "metadata": meta, "background": analysis["background"]["hex"], "accents": analysis["dominant_accents"],
           "keyframes_s": analysis["keyframes_s"]}
    print(json.dumps(out, ensure_ascii=False) if args.json else
          f"OK -> {out['analysis_md']}\nContact sheet: {out['contact_sheet']}\n{meta['width']}x{meta['height']} {meta['fps']}fps {meta['duration']}s | bg {out['background']} | accents {out['accents']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
