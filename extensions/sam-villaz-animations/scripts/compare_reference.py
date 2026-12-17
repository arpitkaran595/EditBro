"""sam-villaz-animations · Automatic Time-Aligned Visual Comparator (Reference vs Recreated).

Compares a reference video/GIF/frames against a recreated animation (.mp4, .mov, or .html template).
Never relies on a single score: reports luminance MAE, HSV colour correlation, edge structure overlap,
centroid/scale differences, AND renders a 3-row visual comparison sheet (Reference / Recreated / Diff)
for visual inspection.

Usage:
  python compare_reference.py --reference ref.mp4 --recreated anim.html [--params "..."] --out-dir cmp/ [--samples 8] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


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
        if cand.exists() and Path(sys.executable).resolve() != cand.resolve() and not os.environ.get("SV_CMP_REEXEC"):
            env = dict(os.environ, SV_CMP_REEXEC="1")
            raise SystemExit(subprocess.call([str(cand), str(Path(__file__).resolve()), *sys.argv[1:]], env=env))


def probe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0.0)


def extract_frame_rgb(video: Path, t: float, w: int, h: int):
    import numpy as np
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
         "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,format=rgb24",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if len(r.stdout) != w * h * 3:
        return None
    return np.frombuffer(r.stdout, dtype=np.uint8).reshape((h, w, 3))


def compare_pair(ref_rgb, rec_rgb) -> tuple[dict, object]:
    import cv2
    import numpy as np

    diff = np.abs(ref_rgb.astype(np.float32) - rec_rgb.astype(np.float32))
    mae = float(np.mean(diff) / 255.0)

    # HSV colour histogram correlation
    ref_hsv = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2HSV)
    rec_hsv = cv2.cvtColor(rec_rgb, cv2.COLOR_RGB2HSV)
    h1 = cv2.calcHist([ref_hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
    h2 = cv2.calcHist([rec_hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
    cv2.normalize(h1, h1)
    cv2.normalize(h2, h2)
    color_corr = float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL))

    # Edge structure similarity (dilated Canny IoU so 1-2 px anti-aliasing doesn't dominate)
    g1 = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY)
    g2 = cv2.cvtColor(rec_rgb, cv2.COLOR_RGB2GRAY)
    e1 = cv2.dilate(cv2.Canny(g1, 50, 150), np.ones((3, 3), np.uint8)) > 0
    e2 = cv2.dilate(cv2.Canny(g2, 50, 150), np.ones((3, 3), np.uint8)) > 0
    union = int(np.sum(e1 | e2))
    edge_iou = float(np.sum(e1 & e2) / union) if union > 0 else 1.0

    # Centroid shift of high-contrast / non-border foreground
    bg1 = np.median(ref_rgb[:8, :, :].reshape(-1, 3), axis=0)
    bg2 = np.median(rec_rgb[:8, :, :].reshape(-1, 3), axis=0)
    m1 = np.linalg.norm(ref_rgb.astype(np.float32) - bg1, axis=2) > 28
    m2 = np.linalg.norm(rec_rgb.astype(np.float32) - bg2, axis=2) > 28
    sh, sw = g1.shape
    ys1, xs1 = np.where(m1)
    ys2, xs2 = np.where(m2)
    if len(xs1) > 20 and len(xs2) > 20:
        dx = round(float(xs2.mean() - xs1.mean()) / sw, 3)
        dy = round(float(ys2.mean() - ys1.mean()) / sh, 3)
        area_ratio = round(float(len(xs2)) / max(1, len(xs1)), 3)
    else:
        dx, dy, area_ratio = 0.0, 0.0, 1.0

    # Heatmap (amplified 3x)
    heat_gray = np.clip(np.mean(diff, axis=2) * 3.0, 0, 255).astype(np.uint8)
    heat_bgr = cv2.applyColorMap(heat_gray, cv2.COLORMAP_INFERNO)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)

    metrics = {
        "mae": round(mae, 4),
        "color_corr": round(color_corr, 4),
        "edge_iou": round(edge_iou, 4),
        "centroid_dx": dx,
        "centroid_dy": dy,
        "fg_area_ratio": area_ratio,
    }
    return metrics, heat_rgb


def main() -> int:
    _reexec_in_venv_if_needed()
    from PIL import Image, ImageDraw

    ap = argparse.ArgumentParser(description="Time-aligned visual comparison between reference and recreated animation")
    ap.add_argument("--reference", required=True, help="Reference video/GIF path")
    ap.add_argument("--recreated", required=True, help="Recreated video (.mp4/.mov) OR template (.html)")
    ap.add_argument("--params", default="", help="Query params when --recreated is an .html template")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ref_path = Path(args.reference).resolve()
    rec_path = Path(args.recreated).resolve()
    if not ref_path.exists():
        print(f"Error: reference not found: {ref_path}", file=sys.stderr)
        return 2
    if not rec_path.exists():
        print(f"Error: recreated file not found: {rec_path}", file=sys.stderr)
        return 2

    # If HTML template provided, render preview via render.mjs first
    if rec_path.suffix.lower() == ".html":
        r = subprocess.run(
            ["node", str(SCRIPTS / "render.mjs"), str(rec_path), args.params,
             "--out-dir", str(out_dir / "render"), "--name", rec_path.stem, "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if r.returncode != 0:
            print(f"Error rendering template: {(r.stderr or r.stdout)[-600:]}", file=sys.stderr)
            return 4
        rdata = json.loads(r.stdout.strip().splitlines()[-1])
        rec_video = Path(rdata["preview"] or rdata["mov"])
    else:
        rec_video = rec_path

    ref_dur = probe_duration(ref_path)
    rec_dur = probe_duration(rec_video)
    dur = min(ref_dur, rec_dur) if (ref_dur > 0 and rec_dur > 0) else max(ref_dur, rec_dur, 1.0)
    n = max(4, min(args.samples, 12))
    times = [round((dur - 0.05) * i / max(1, n - 1), 3) for i in range(n)]
    W, H = 270, 480

    per_frame = []
    sheet = Image.new("RGB", (W * n, (H + 22) * 3), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)

    for i, t in enumerate(times):
        f_ref = extract_frame_rgb(ref_path, t, W, H)
        f_rec = extract_frame_rgb(rec_video, t, W, H)
        if f_ref is None or f_rec is None:
            continue
        metrics, heat = compare_pair(f_ref, f_rec)
        metrics["t"] = t
        per_frame.append(metrics)
        x0 = i * W
        sheet.paste(Image.fromarray(f_ref), (x0, 22))
        sheet.paste(Image.fromarray(f_rec), (x0, H + 44))
        sheet.paste(Image.fromarray(heat), (x0, 2 * H + 66))
        draw.text((x0 + 6, 4), f"REF t={t:.2f}s", fill=(230, 230, 235))
        draw.text((x0 + 6, H + 26), f"REC mae={metrics['mae']:.3f} col={metrics['color_corr']:.2f}", fill=(120, 240, 170))
        draw.text((x0 + 6, 2 * H + 48), f"DIFF edge={metrics['edge_iou']:.2f} dy={metrics['centroid_dy']:+.2f}", fill=(255, 200, 90))

    sheet_path = out_dir / "comparison_sheet.png"
    sheet.save(sheet_path)

    avg_mae = round(sum(f["mae"] for f in per_frame) / max(1, len(per_frame)), 4)
    avg_col = round(sum(f["color_corr"] for f in per_frame) / max(1, len(per_frame)), 4)
    avg_edge = round(sum(f["edge_iou"] for f in per_frame) / max(1, len(per_frame)), 4)
    max_dx = round(max((abs(f["centroid_dx"]) for f in per_frame), default=0.0), 3)
    max_dy = round(max((abs(f["centroid_dy"]) for f in per_frame), default=0.0), 3)

    notes = []
    if abs(ref_dur - rec_dur) > 0.25:
        notes.append(f"Duration mismatch: reference={ref_dur:.2f}s vs recreated={rec_dur:.2f}s")
    if avg_col < 0.75:
        notes.append(f"Colour palette differs (avg correlation {avg_col:.2f}); check background/accent hexes")
    if max_dx > 0.08 or max_dy > 0.08:
        notes.append(f"Element positioning offset detected (max dx={max_dx}, dy={max_dy})")
    if avg_edge < 0.25:
        notes.append(f"Layout/edge alignment differs (avg edge IoU {avg_edge:.2f}); visually inspect comparison_sheet.png")
    if avg_mae > 0.18:
        notes.append(f"High pixel difference (avg MAE {avg_mae:.3f}); check timing, scale, or background")
    if not notes:
        notes.append("Quantitative metrics are close; still inspect comparison_sheet.png visually before registering.")

    report = {
        "status": "ok",
        "reference": str(ref_path),
        "recreated": str(rec_video),
        "duration_reference": round(ref_dur, 3),
        "duration_recreated": round(rec_dur, 3),
        "summary": {"avg_mae": avg_mae, "avg_color_corr": avg_col, "avg_edge_iou": avg_edge, "max_dx": max_dx, "max_dy": max_dy},
        "observations": notes,
        "frames": per_frame,
        "comparison_sheet": str(sheet_path),
    }
    report_path = out_dir / "comparison_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(f"Comparison sheet -> {sheet_path}")
        print(f"Summary: MAE={avg_mae} | Color={avg_col} | EdgeIoU={avg_edge} | max_dx={max_dx} max_dy={max_dy}")
        for note in notes:
            print("  -", note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
