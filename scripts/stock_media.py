"""Free-first, copyright-safe B-roll fetcher (zero-key Wikimedia Commons, optional Pexels API, & offline procedural plates)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, find_hardware_h264_encoder, load_style

USER_AGENT = "EditBro-StockMedia/2.1 (https://github.com/arpitkaran595/EditBro)"


def _hex_rgb(hex_str: str) -> tuple[int, int, int]:
    h = (hex_str or "#1E293B").lstrip("#")
    if len(h) != 6:
        return (30, 41, 59)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _safe_slug(txt: str) -> str:
    return re.sub(r"[^a-z0-9\-]+", "_", txt.lower()).strip("_")[:48] or "broll"


def _http_json(url: str, headers: dict | None = None, timeout: int = 8) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _download_file(url: str, dest: Path, headers: dict | None = None, timeout: int = 12) -> Path:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) < 1024:
        raise ValueError("Downloaded payload too small")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def fetch_wikimedia_commons(query: str, out_dir: Path, count: int = 2) -> list[dict]:
    """Search CC0 / CC-BY / Public Domain photos on Wikimedia Commons with zero API keys."""
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": str(max(count * 3, 6)),
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime",
        "iiurlwidth": "1440",
    })
    data = _http_json(f"https://commons.wikimedia.org/w/api.php?{params}")
    pages = list((data.get("query") or {}).get("pages", {}).values())
    saved: list[dict] = []
    slug = _safe_slug(query)

    for page in pages:
        if len(saved) >= count:
            break
        info = (page.get("imageinfo") or [{}])[0]
        mime = info.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        meta = info.get("extmetadata") or {}
        lic = str((meta.get("LicenseShortName") or {}).get("value", "")).strip()
        lic_l = lic.lower()
        if not any(tag in lic_l for tag in ("cc0", "public domain", "cc by", "cc-by")):
            continue
        dl_url = info.get("thumburl") or info.get("url")
        if not dl_url:
            continue
        ext = ".png" if "png" in mime else ".jpg"
        dest = out_dir / f"wm_{slug}_{len(saved) + 1}{ext}"
        try:
            _download_file(dl_url, dest)
            saved.append({
                "path": str(dest),
                "source": "Wikimedia Commons",
                "license": lic or "CC",
                "author": re.sub(r"<[^>]+>", "", str((meta.get("Artist") or {}).get("value", "Wikimedia Contributor"))).strip(),
                "url": info.get("descriptionurl") or dl_url,
            })
        except Exception:
            continue
    return saved


def fetch_pexels(query: str, out_dir: Path, count: int = 2, media_type: str = "photo") -> list[dict]:
    """Fetch royalty-free Pexels photos or videos if PEXELS_API_KEY is configured."""
    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    q = urllib.parse.urlencode({"query": query, "per_page": str(count)})
    hdr = {"Authorization": api_key}
    slug = _safe_slug(query)
    saved: list[dict] = []

    if media_type == "video":
        data = _http_json(f"https://api.pexels.com/videos/search?{q}", headers=hdr)
        for v in data.get("videos", [])[:count]:
            files = sorted(v.get("video_files", []), key=lambda f: f.get("width", 0), reverse=True)
            pick = next((f for f in files if f.get("width", 0) <= 1920 and f.get("file_type") == "video/mp4"), files[0] if files else None)
            if not pick or not pick.get("link"):
                continue
            dest = out_dir / f"pexels_{slug}_{len(saved) + 1}.mp4"
            _download_file(pick["link"], dest)
            saved.append({
                "path": str(dest),
                "source": "Pexels Video",
                "license": "Pexels Free License",
                "author": (v.get("user") or {}).get("name", "Pexels Creator"),
                "url": v.get("url", ""),
            })
    else:
        data = _http_json(f"https://api.pexels.com/v1/search?{q}", headers=hdr)
        for p in data.get("photos", [])[:count]:
            dl_url = (p.get("src") or {}).get("large2x") or (p.get("src") or {}).get("large")
            if not dl_url:
                continue
            dest = out_dir / f"pexels_{slug}_{len(saved) + 1}.jpg"
            _download_file(dl_url, dest)
            saved.append({
                "path": str(dest),
                "source": "Pexels Photo",
                "license": "Pexels Free License",
                "author": p.get("photographer", "Pexels Creator"),
                "url": p.get("url", ""),
            })
    return saved


def generate_procedural_broll(
    out_dir: Path,
    style_id: str = "saas-launch-cinema",
    label: str = "ambient_backdrop",
    duration: float = 3.0,
    width: int = 1280,
    height: int = 720,
    as_video: bool = True,
) -> dict:
    """Create a 100% offline, CC0 style-matched gradient/grid backdrop PNG and smooth drift MP4."""
    out_dir.mkdir(parents=True, exist_ok=True)
    style = load_style(style_id)
    pal = style.get("palette", {})
    c_bg = np.array(_hex_rgb(pal.get("background", "#0B0D12")), dtype=np.float32)
    c_sf = np.array(_hex_rgb(pal.get("surface", "#161B22")), dtype=np.float32)
    c_ac = np.array(_hex_rgb(pal.get("accent", "#FACC15")), dtype=np.float32)
    c_a2 = np.array(_hex_rgb(pal.get("accent_2", "#38BDF8")), dtype=np.float32)

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    xn = xx / max(1, width - 1)
    yn = yy / max(1, height - 1)

    glow1 = np.exp(-((xn - 0.24) ** 2 + (yn - 0.28) ** 2) / 0.14)[..., None]
    glow2 = np.exp(-((xn - 0.78) ** 2 + (yn - 0.72) ** 2) / 0.18)[..., None]
    base_grad = c_bg * (1.0 - 0.35 * yn[..., None]) + c_sf * (0.35 * yn[..., None])
    canvas = np.clip(base_grad + c_ac * glow1 * 0.28 + c_a2 * glow2 * 0.22, 0, 255).astype(np.uint8)

    img = Image.fromarray(canvas, mode="RGB").filter(ImageFilter.GaussianBlur(radius=1.2))
    draw = ImageDraw.Draw(img, "RGBA")
    ac_rgba = (int(c_ac[0]), int(c_ac[1]), int(c_ac[2]), 26)
    step = 64
    for gx in range(0, width, step):
        draw.line([(gx, 0), (gx, height)], fill=ac_rgba, width=1)
    for gy in range(0, height, step):
        draw.line([(0, gy), (width, gy)], fill=ac_rgba, width=1)

    slug = _safe_slug(label)
    png_path = out_dir / f"proc_{slug}.png"
    img.save(png_path)

    result = {
        "path": str(png_path),
        "source": f"EditBro Procedural Generator ({style_id})",
        "license": "CC0-1.0",
        "author": "EditBro Local Engine",
        "url": "",
    }

    if as_video:
        ffmpeg, _ = find_ffmpeg_pair()
        if ffmpeg:
            mp4_path = out_dir / f"proc_{slug}.mp4"
            v_enc, v_extra = find_hardware_h264_encoder(ffmpeg)
            fade_st = max(0.2, duration - 0.35)
            # Smooth slow crop drift from slightly oversized canvas (no jitter zoompan)
            vf = (
                f"scale={int(width * 1.12)}:{int(height * 1.12)},"
                f"crop={width}:{height}:'min(iw-ow,max(0,(iw-ow)*t/{duration:.3f}))':'(ih-oh)/2',"
                f"fade=t=in:d=0.25,fade=t=out:st={fade_st:.3f}:d=0.3,format=yuv420p"
            )
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error", "-loop", "1", "-t", f"{duration:.3f}",
                    "-i", str(png_path), "-r", "30", "-vf", vf,
                    "-c:v", v_enc, *v_extra, "-pix_fmt", "yuv420p", str(mp4_path),
                ],
                check=True,
            )
            result["video_path"] = str(mp4_path)
            result["path"] = str(mp4_path)
    return result


def acquire_broll(
    query: str,
    out_dir: Path,
    style_id: str = "saas-launch-cinema",
    count: int = 2,
    media_type: str = "photo",
    offline_only: bool = False,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []

    if not offline_only:
        try:
            items.extend(fetch_pexels(query, out_dir, count=count, media_type=media_type))
        except Exception:
            pass
        if len(items) < count:
            try:
                items.extend(fetch_wikimedia_commons(query, out_dir, count=count - len(items)))
            except Exception:
                pass

    if not items:
        items.append(generate_procedural_broll(out_dir, style_id=style_id, label=query, as_video=(media_type == "video")))

    credits_file = out_dir / "credits.json"
    existing: list[dict] = []
    if credits_file.exists():
        try:
            existing = json.loads(credits_file.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing_paths = {e.get("path") for e in existing}
    for it in items:
        if it.get("path") not in existing_paths:
            existing.append(it)
    credits_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return {"status": "ok", "query": query, "count": len(items), "items": items, "credits": str(credits_file)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Copyright-safe stock B-roll fetcher & offline procedural backdrop generator")
    parser.add_argument("--query", required=True, help="Search topic or backdrop label")
    parser.add_argument("--out-dir", required=True, help="Destination B-roll directory (e.g., <project>/assets/broll)")
    parser.add_argument("--style", default="saas-launch-cinema", help="Style ID used for procedural offline fallback")
    parser.add_argument("--count", type=int, default=2, help="Number of B-roll assets to fetch")
    parser.add_argument("--type", choices=["photo", "video"], default="photo", help="Preferred media type")
    parser.add_argument("--offline", action="store_true", help="Skip online search and generate CC0 style-matched backdrop offline")
    args = parser.parse_args()

    res = acquire_broll(
        args.query, Path(args.out_dir).resolve(), style_id=args.style,
        count=max(1, args.count), media_type=args.type, offline_only=args.offline,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
