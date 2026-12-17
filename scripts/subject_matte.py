"""Local CPU human foreground segmentation + wall-luminance & crown-anchor detector for behind-character compositing."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import USER_HOME, find_ffmpeg_pair, find_hardware_h264_encoder, get_venv_python, probe_media

SELFIE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"


def ensure_selfie_model() -> Path:
    model_path = USER_HOME / "models" / "selfie_segmenter.tflite"
    if model_path.exists() and model_path.stat().st_size > 50_000:
        return model_path
    model_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(SELFIE_MODEL_URL, headers={"User-Agent": "EditBro/3.4"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            model_path.write_bytes(resp.read())
    except Exception:
        pass
    return model_path


def _check_mediapipe_available() -> bool:
    py = get_venv_python() or sys.executable
    res = subprocess.run(
        [str(py), "-c", "from mediapipe.tasks.python import vision; assert hasattr(vision, 'ImageSegmenter')"],
        capture_output=True,
    )
    return res.returncode == 0


def probe_talking_head_scene(video_in: Path) -> dict:
    """Sample 5 frames in <0.8s to measure upper-wall luminance, auto-contrast ink, and head-crown Y-anchor."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return {
            "wall_luma": 120.0,
            "is_bright_wall": False,
            "crown_y_ratio": 0.17,
            "behind_y_ratio": 0.24,
            "auto_ink": "#F7F5EE",
            "auto_kicker": "#D4D4D8",
            "auto_accent": "#F2B544",
            "cutaway_theme": "paper",
        }

    model_path = ensure_selfie_model()
    meta = probe_media(video_in)
    dur = max(0.5, float(meta.get("duration") or 3.0))
    py = str(get_venv_python() or sys.executable)

    with tempfile.TemporaryDirectory(prefix="eb_scene_probe_") as td:
        td_p = Path(td)
        fps_expr = f"{min(5.0, max(1.0, 5.0 / dur)):.4f}"
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-t", f"{min(dur, 25.0):.2f}", "-i", str(video_in),
                "-vf", f"fps={fps_expr},scale=320:-2", "-frames:v", "5", "-q:v", "3",
                str(td_p / "s_%02d.jpg"),
            ],
            check=False,
        )
        code = f"""
import json, pathlib
import numpy as np
from PIL import Image

in_dir = pathlib.Path(r"{td_p}")
model_p = pathlib.Path(r"{model_path}")
files = sorted(in_dir.glob("s_*.jpg"))

seg = None
mp_mod = None
try:
    if model_p.exists():
        import mediapipe as mp
        from mediapipe.tasks import python as mp_py
        from mediapipe.tasks.python import vision as mp_vis
        opts = mp_vis.ImageSegmenterOptions(
            base_options=mp_py.BaseOptions(model_asset_path=str(model_p)),
            output_confidence_masks=True,
        )
        seg = mp_vis.ImageSegmenter.create_from_options(opts)
        mp_mod = mp
except Exception:
    seg = None

lumas = []
crowns = []
for fp in files:
    arr = np.asarray(Image.open(fp).convert("RGB"))
    mh, mw = arr.shape[:2]
    luma_map = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    top_h = max(8, int(mh * 0.38))
    if seg is not None and mp_mod is not None:
        mp_img = mp_mod.Image(image_format=mp_mod.ImageFormat.SRGB, data=arr)
        res = seg.segment(mp_img)
        cmasks = getattr(res, "confidence_masks", None) or []
        if cmasks:
            raw_m = cmasks[-1].numpy_view()
            if raw_m.ndim == 3:
                raw_m = raw_m[:, :, 0]
            m = np.clip(raw_m.astype(np.float32), 0.0, 1.0)
            bg_top = luma_map[:top_h, :][m[:top_h, :] < 0.25]
            if bg_top.size > 40:
                lumas.append(float(np.median(bg_top)))
            else:
                lumas.append(float(np.median(luma_map[:top_h, :])))
            row_hits = np.where(np.max(m[:, int(mw*0.2):int(mw*0.8)], axis=1) > 0.55)[0]
            if row_hits.size > 0:
                crowns.append(float(row_hits[0]) / max(1.0, float(mh)))
            continue
    lumas.append(float(np.median(luma_map[:top_h, :])))
    crowns.append(0.17)

if seg is not None:
    seg.close()

wall_luma = float(np.median(lumas)) if lumas else 120.0
crown_y = float(np.clip(np.median(crowns) if crowns else 0.17, 0.07, 0.34))
print(json.dumps({{"wall_luma": round(wall_luma, 1), "crown_y_ratio": round(crown_y, 3)}}))
"""
        wall_luma = 120.0
        crown_y = 0.17
        try:
            proc = subprocess.run([py, "-c", code], text=True, capture_output=True, check=True)
            info = json.loads((proc.stdout or "{}").strip().splitlines()[-1])
            wall_luma = float(info.get("wall_luma", 120.0))
            crown_y = float(info.get("crown_y_ratio", 0.17))
        except Exception:
            pass

    is_bright = wall_luma >= 140.0
    # Anchor giant behind-head display type at crown height so top 72-78% of letters stay 100% legible
    # while bottom 22-28% tucks physically behind the speaker's hair/crown for unmistakable 3D depth
    behind_y = round(float(np.clip(crown_y - 0.008, 0.145, 0.275)), 3)
    return {
        "wall_luma": wall_luma,
        "is_bright_wall": is_bright,
        "crown_y_ratio": crown_y,
        "behind_y_ratio": behind_y,
        "auto_ink": "#14161E" if is_bright else "#F7F5EE",
        "auto_kicker": "#52525B" if is_bright else "#D4D4D8",
        "auto_accent": "#D9381E" if is_bright else "#F2B544",
        "cutaway_theme": "obsidian" if is_bright else "paper",
    }


def generate_subject_mask_video(
    video_in: Path,
    mask_mp4_out: Path,
    width: int | None = None,
    height: int | None = None,
    max_duration_sec: float | None = None,
) -> dict:
    """Create a grayscale foreground person matte MP4 (white=subject, black=background)."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    model_path = ensure_selfie_model()

    meta = probe_media(video_in)
    w = int(width or meta["width"] or 1080)
    h = int(height or meta["height"] or 1920)
    fps = float(meta["fps"] or 30.0)
    dur = float(min(meta["duration"] or 1.0, max_duration_sec)) if max_duration_sec else float(meta["duration"] or 1.0)
    mask_mp4_out.parent.mkdir(parents=True, exist_ok=True)

    py = str(get_venv_python() or sys.executable)
    with tempfile.TemporaryDirectory(prefix="eb_matte_") as td:
        td_p = Path(td)
        frames_in = td_p / "in"
        masks_out = td_p / "mask"
        frames_in.mkdir()
        masks_out.mkdir()

        sw = 480
        sh = max(2, int(round(sw * h / max(w, 1))))
        sh += sh % 2

        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-t", f"{dur:.3f}", "-i", str(video_in),
                "-vf", f"fps={fps:.2f},scale={sw}:{sh}", "-q:v", "3", str(frames_in / "f_%05d.jpg"),
            ],
            check=True,
        )

        code = f"""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

in_dir = pathlib.Path(r"{frames_in}")
out_dir = pathlib.Path(r"{masks_out}")
model_p = pathlib.Path(r"{model_path}")
files = sorted(in_dir.glob("f_*.jpg"))

engine = "salience_soft_fallback"
seg = None
mp_mod = None
try:
    if model_p.exists():
        import mediapipe as mp
        from mediapipe.tasks import python as mp_py
        from mediapipe.tasks.python import vision as mp_vis
        opts = mp_vis.ImageSegmenterOptions(
            base_options=mp_py.BaseOptions(model_asset_path=str(model_p)),
            output_confidence_masks=True,
        )
        seg = mp_vis.ImageSegmenter.create_from_options(opts)
        mp_mod = mp
        engine = "mediapipe_image_segmenter"
except Exception:
    seg = None

prev_mask = None
for fp in files:
    img = Image.open(fp).convert("RGB")
    arr = np.asarray(img)
    mh, mw = arr.shape[:2]
    if seg is not None and mp_mod is not None:
        mp_img = mp_mod.Image(image_format=mp_mod.ImageFormat.SRGB, data=arr)
        res = seg.segment(mp_img)
        cmasks = getattr(res, "confidence_masks", None) or []
        if cmasks:
            raw_m = cmasks[-1].numpy_view()
            if raw_m.ndim == 3:
                raw_m = raw_m[:, :, 0]
            m = np.clip(raw_m.astype(np.float32), 0.0, 1.0)
        else:
            m = np.zeros((mh, mw), dtype=np.float32)
        if prev_mask is not None:
            m = 0.72 * m + 0.28 * prev_mask
        prev_mask = m
        binary = np.clip((m - 0.34) / 0.32, 0.0, 1.0)
        mask_img = Image.fromarray((binary * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.4))
    else:
        mask_img = Image.new("L", (mw, mh), 0)
        draw = ImageDraw.Draw(mask_img)
        draw.ellipse([int(mw * 0.24), int(mh * 0.14), int(mw * 0.76), int(mh * 0.62)], fill=235)
        draw.ellipse([int(mw * 0.14), int(mh * 0.45), int(mw * 0.86), int(mh * 1.15)], fill=245)
        mask_img = mask_img.filter(ImageFilter.GaussianBlur(radius=14))
    mask_img.save(out_dir / (fp.stem + ".png"))

if seg is not None:
    seg.close()
print(json.dumps({{"engine": engine, "frames": len(files)}}))
"""
        proc = subprocess.run([py, "-c", code], text=True, capture_output=True, check=True)
        seg_info = json.loads((proc.stdout or "{}").strip().splitlines()[-1])

        v_enc, v_extra = find_hardware_h264_encoder(ffmpeg)
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-framerate", f"{fps:.2f}",
                "-i", str(masks_out / "f_%05d.png"),
                "-vf", f"scale={w}:{h}:flags=bilinear,format=yuv420p",
                "-c:v", v_enc, *v_extra, "-pix_fmt", "yuv420p", str(mask_mp4_out),
            ],
            check=True,
        )

    return {
        "status": "ok",
        "engine": seg_info.get("engine", "unknown"),
        "frames": seg_info.get("frames", 0),
        "mask_mp4": str(mask_mp4_out),
        "width": w,
        "height": h,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract local foreground person matte video for behind-subject graphics")
    parser.add_argument("--input", required=True, help="Source talking-head video")
    parser.add_argument("--out", help="Output grayscale matte MP4 path")
    parser.add_argument("--probe-scene", action="store_true", help="Only probe wall luminance, auto-contrast ink, and crown Y-anchor")
    parser.add_argument("--width", type=int, help="Optional target mask width")
    parser.add_argument("--height", type=int, help="Optional target mask height")
    args = parser.parse_args()

    if args.probe_scene:
        print(json.dumps(probe_talking_head_scene(Path(args.input).resolve()), indent=2))
        return 0
    if not args.out:
        parser.error("--out is required unless --probe-scene is passed")
    res = generate_subject_mask_video(Path(args.input).resolve(), Path(args.out).resolve(), args.width, args.height)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
