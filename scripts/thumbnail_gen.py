"""Generate high-CTR 1280x720 YouTube Thumbnails & 1080x1920 Reel Cover PNGs."""

from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, load_style, probe_media, render_html_screenshot


def grab_frame(video: Path, timestamp: float, out_jpg: Path) -> Path:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-ss", f"{timestamp:.2f}", "-i", str(video), "-frames:v", "1", str(out_jpg)],
        check=True,
    )
    return out_jpg


def build_thumbnail_html(title: str, subtitle: str, badge: str, bg_img: Path | None, style: dict, fmt: str) -> tuple[str, int, int]:
    pal = style.get("palette", {})
    bg = pal.get("background", "#0F1117")
    # Dark scrim guarantees crisp contrast, so headline text must always use high-contrast light ink
    text = "#F8FAFC"
    accent = pal.get("accent", "#FACC15")
    w, h = (1280, 720) if fmt == "youtube" else (1080, 1920)
    img_css = f"background-image: url('{bg_img.resolve().as_uri()}'); background-size: cover; background-position: center;" if bg_img and bg_img.exists() else f"background: radial-gradient(circle at 75% 30%, {accent}33, {bg} 70%);"

    safe_box = (
        "top: 460px; bottom: 460px; left: 76px; right: 76px; justify-content: center; text-align: center; align-items: center;"
        if fmt == "reel"
        else "top: 72px; bottom: 72px; left: 72px; right: 72px; justify-content: center; align-items: flex-start;"
    )
    title_size = "96px" if fmt == "youtube" else "92px"

    doc = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: {w}px; height: {h}px; overflow: hidden; position: relative;
  font-family: 'Montserrat', 'Arial Black', system-ui, sans-serif;
  background-color: {bg}; color: {text}; {img_css}
}}
.scrim {{
  position: absolute; inset: 0;
  background: linear-gradient(95deg, rgba(10,12,16,0.92) 0%, rgba(10,12,16,0.68) 55%, rgba(10,12,16,0.22) 100%);
}}
.content {{ position: absolute; display: flex; flex-direction: column; gap: 22px; {safe_box} }}
.badge {{
  display: inline-block; padding: 10px 20px; border-radius: 999px;
  background: {accent}; color: #111111; font-weight: 900; font-size: 22px; letter-spacing: 0.08em; text-transform: uppercase;
}}
h1 {{
  font-size: {title_size}; font-weight: 900; line-height: 0.96; text-transform: uppercase;
  letter-spacing: -0.02em; text-shadow: 0 10px 32px rgba(0,0,0,0.65); max-width: {780 if fmt == 'youtube' else 920}px;
}}
.sub {{
  font-size: 34px; font-weight: 700; color: {accent};
  text-shadow: 0 4px 16px rgba(0,0,0,0.8);
}}
</style></head>
<body>
  <div class="scrim"></div>
  <div class="content">
    {f'<div class="badge">{html.escape(badge)}</div>' if badge else ''}
    <h1>{html.escape(title)}</h1>
    {f'<div class="sub">{html.escape(subtitle)}</div>' if subtitle else ''}
  </div>
</body></html>"""
    return doc, w, h


def render_thumbnail(
    title: str,
    subtitle: str,
    badge: str,
    style_id: str,
    fmt: str,
    out_png: Path,
    video_path: Path | None = None,
    image_path: Path | None = None,
    timestamp: float | None = None,
) -> dict:
    style = load_style(style_id)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    bg_img = image_path
    tmp_frame: Path | None = None

    if not bg_img and video_path and video_path.exists():
        meta = probe_media(video_path)
        ts = timestamp if timestamp is not None else max(0.2, meta["duration"] * 0.25)
        tmp_frame = out_png.with_suffix(".frame.jpg")
        bg_img = grab_frame(video_path, ts, tmp_frame)

    doc, w, h = build_thumbnail_html(title, subtitle, badge, bg_img, style, fmt)
    tmp_html = out_png.with_suffix(".thumb.html")
    tmp_html.write_text(doc, encoding="utf-8")

    ok = render_html_screenshot(tmp_html, out_png, w, h)

    if tmp_frame and tmp_frame.exists():
        tmp_frame.unlink()
    if tmp_html.exists():
        tmp_html.unlink()

    return {"status": "ok" if ok else "failed", "output": str(out_png), "size": f"{w}x{h}", "format": fmt}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate YouTube Thumbnails & Reel Cover frames")
    parser.add_argument("--title", required=True, help="Short punchy 2-5 word headline")
    parser.add_argument("--subtitle", default="", help="Optional accent subtitle")
    parser.add_argument("--badge", default="", help="Optional pill badge text")
    parser.add_argument("--video", help="Optional video to grab background still from")
    parser.add_argument("--image", help="Optional background image path")
    parser.add_argument("--timestamp", type=float, help="Seconds offset if grabbing from video")
    parser.add_argument("--style", default="hormozi-kinetic-pop")
    parser.add_argument("--format", choices=["youtube", "reel"], default="youtube")
    parser.add_argument("--out", required=True, help="Output PNG path")
    args = parser.parse_args()

    res = render_thumbnail(
        args.title,
        args.subtitle,
        args.badge,
        args.style,
        args.format,
        Path(args.out).resolve(),
        Path(args.video).resolve() if args.video else None,
        Path(args.image).resolve() if args.image else None,
        args.timestamp,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
