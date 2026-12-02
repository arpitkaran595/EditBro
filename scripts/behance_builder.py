"""Build a Behance 1400px Long-Scroll Case Study PNG, HTML, and 1080x1350 Carousel Slides."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CREDITS, load_style, render_html_screenshot


def _img_uri(path_str: str | None) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if p.exists():
        return p.resolve().as_uri()
    return ""


def build_behance_html(spec: dict, style: dict) -> tuple[str, int]:
    pal = style.get("palette", {})
    bg = spec.get("background", pal.get("background", "#FAF3E8"))
    surface = spec.get("surface", pal.get("surface", "#FFFFFF"))
    text = spec.get("text", pal.get("text", "#1A1A1A"))
    accent = spec.get("accent", pal.get("accent", "#C4943A"))
    muted = spec.get("muted", "#57534E")

    title = html.escape(spec.get("title", "Project Launch Showcase"))
    tagline = html.escape(spec.get("tagline", "Crafted end-to-end with EditBro"))
    subtitle = html.escape(spec.get("subtitle", "Interactive motion graphics, sound design, and editorial packaging."))
    meta_items = spec.get("meta", [
        ("STYLE", style.get("name", "Editorial")),
        ("FORMAT", "16:9 + 9:16"),
        ("AUDIO", "-14.5 LUFS"),
        ("ENGINE", "EditBro Studio"),
    ])
    slides = spec.get("slides", [])
    author = html.escape(spec.get("author", CREDITS["creator"]["name"]))
    co_author = html.escape(spec.get("co_author", CREDITS["co_creator"]["name"]))

    meta_html = "".join(
        f'<div class="meta-cell"><span class="meta-k">{html.escape(str(k))}</span><span class="meta-v">{html.escape(str(v))}</span></div>'
        for k, v in meta_items[:4]
    )

    slides_html = []
    for idx, sl in enumerate(slides, 1):
        tag = html.escape(sl.get("tag", f"SLIDE {idx:02d}"))
        stitle = html.escape(sl.get("title", f"Beat {idx}"))
        desc = html.escape(sl.get("description", ""))
        pills = "".join(f'<span class="pill">{html.escape(str(p))}</span>' for p in sl.get("tags", [])[:4])
        img_src = _img_uri(sl.get("image"))
        media_block = (
            f'<div class="slide-frame"><img src="{img_src}" alt="{stitle}" /></div>'
            if img_src
            else f'<div class="slide-frame placeholder"><span>{stitle}</span></div>'
        )
        slides_html.append(f"""
        <section class="slide-card">
          <div class="slide-head">
            <div>
              <div class="slide-tag">{tag}</div>
              <h2>{stitle}</h2>
            </div>
            <div class="slide-copy">
              <p>{desc}</p>
              <div class="pills">{pills}</div>
            </div>
          </div>
          {media_block}
        </section>""")

    total_height = 680 + max(1, len(slides)) * 860
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{title} — Behance Case Study</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1400px;
    background: {bg};
    color: {text};
    font-family: 'Segoe UI', Inter, system-ui, -apple-system, sans-serif;
    padding: 72px 84px 80px;
  }}
  .topbar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 34px; }}
  .brand-badge {{ font-weight: 800; font-size: 16px; letter-spacing: 0.08em; text-transform: uppercase; }}
  .pill-top {{
    font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase;
    padding: 8px 14px; border-radius: 999px;
    border: 1px solid {accent}55; background: {accent}18; color: {text}; font-weight: 700;
  }}
  .hero-quote {{
    font-family: Georgia, 'Playfair Display', serif; font-style: italic;
    font-size: 56px; line-height: 1.08; margin-bottom: 18px; letter-spacing: -0.02em;
  }}
  .hero-sub {{ font-size: 19px; line-height: 1.5; color: {muted}; max-width: 920px; margin-bottom: 32px; }}
  .meta-bar {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px;
    background: {surface}; border: 1px solid rgba(128,128,128,0.18);
    border-radius: 16px; padding: 20px 26px; margin-bottom: 56px;
    box-shadow: 0 12px 30px rgba(0,0,0,0.05);
  }}
  .meta-k {{ display: block; font-size: 11px; font-weight: 700; letter-spacing: 0.12em; color: {accent}; margin-bottom: 4px; }}
  .meta-v {{ font-size: 15px; font-weight: 700; }}
  .slide-card {{ margin-bottom: 64px; height: 796px; display: flex; flex-direction: column; justify-content: space-between; }}
  .slide-head {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 36px; align-items: end; margin-bottom: 24px; }}
  .slide-tag {{ font-size: 12px; font-weight: 800; letter-spacing: 0.14em; text-transform: uppercase; color: {accent}; margin-bottom: 8px; }}
  .slide-head h2 {{ font-size: 32px; font-weight: 800; line-height: 1.12; text-transform: uppercase; letter-spacing: -0.01em; }}
  .slide-copy p {{ font-size: 15px; line-height: 1.55; color: {muted}; margin-bottom: 12px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .pill {{
    font-size: 12px; font-weight: 600; padding: 5px 12px; border-radius: 999px;
    background: {surface}; border: 1px solid rgba(128,128,128,0.22);
  }}
  .slide-frame {{
    height: 640px; width: 100%; border-radius: 22px; overflow: hidden;
    background: #0B0D12; border: 1px solid rgba(128,128,128,0.2);
    box-shadow: 0 24px 60px rgba(0,0,0,0.10);
    display: flex; align-items: center; justify-content: center;
  }}
  .slide-frame img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
  .slide-frame.placeholder span {{ font-size: 28px; font-weight: 800; opacity: 0.65; }}
  footer {{
    border-top: 1px solid rgba(128,128,128,0.25); padding-top: 28px;
    display: flex; justify-content: space-between; align-items: center; font-size: 14px; color: {muted};
  }}
  footer strong {{ color: {text}; font-size: 17px; display: block; margin-bottom: 4px; }}
</style>
</head>
<body>
  <header>
    <div class="topbar">
      <div class="brand-badge">{title}</div>
      <div class="pill-top">Case Study · Behance 1400px Ready</div>
    </div>
    <h1 class="hero-quote">{tagline}</h1>
    <p class="hero-sub">{subtitle}</p>
    <div class="meta-bar">{meta_html}</div>
  </header>
  <main>{"".join(slides_html)}</main>
  <footer>
    <div><strong>{title}</strong>{tagline}</div>
    <div style="text-align:right"><strong>Built with EditBro · {author} &amp; {co_author}</strong>1400px Behance Long-Scroll Export</div>
  </footer>
</body>
</html>"""
    return doc, total_height


def build_carousel_slide_html(
    bg: str, surface: str, text: str, accent: str, muted: str,
    kicker: str, headline: str, body: str, img_src: str, slide_num: int, total_slides: int, brand_label: str,
) -> str:
    media_block = (
        f'<div class="frame"><img src="{img_src}" alt="{html.escape(headline)}" /></div>'
        if img_src
        else ""
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1080px;height:1350px;background:{bg};color:{text};
     font-family:'Segoe UI',Inter,system-ui,sans-serif;padding:72px;display:flex;
     flex-direction:column;justify-content:space-between;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;font-size:15px;font-weight:800;
      letter-spacing:0.12em;text-transform:uppercase;color:{accent}}}
h1{{font-size:56px;font-weight:900;line-height:1.06;letter-spacing:-0.02em;margin:18px 0 16px}}
p{{font-size:24px;line-height:1.45;color:{muted};max-width:880px}}
.frame{{height:620px;width:100%;border-radius:22px;overflow:hidden;background:#0B0D12;
        border:1px solid rgba(128,128,128,0.22);box-shadow:0 22px 54px rgba(0,0,0,0.12);
        display:flex;align-items:center;justify-content:center;margin-top:26px}}
.frame img{{width:100%;height:100%;object-fit:contain;display:block}}
.foot{{border-top:1px solid rgba(128,128,128,0.25);padding-top:20px;display:flex;
       justify-content:space-between;font-size:16px;font-weight:700;color:{muted}}}
</style></head><body>
  <div>
    <div class="top"><span>{html.escape(kicker)}</span><span>{slide_num:02d} / {total_slides:02d}</span></div>
    <h1>{html.escape(headline)}</h1>
    <p>{html.escape(body)}</p>
    {media_block}
  </div>
  <div class="foot"><span>{html.escape(brand_label)}</span><span>Swipe &rarr;</span></div>
</body></html>"""


def build_behance_bundle(manifest_path: Path, out_dir: Path, build_carousel: bool = True) -> dict:
    spec = json.loads(manifest_path.read_text(encoding="utf-8"))
    style = load_style(spec.get("style_id", "warm-paper-monograph"))
    out_dir.mkdir(parents=True, exist_ok=True)

    html_content, total_h = build_behance_html(spec, style)
    html_file = out_dir / "behance-case-study.html"
    png_file = out_dir / "behance-case-study.png"
    html_file.write_text(html_content, encoding="utf-8")

    ok = render_html_screenshot(html_file, png_file, 1400, total_h)

    carousel_files: list[str] = []
    if build_carousel:
        pal = style.get("palette", {})
        bg = spec.get("background", pal.get("background", "#FAF3E8"))
        surface = spec.get("surface", pal.get("surface", "#FFFFFF"))
        text = spec.get("text", pal.get("text", "#1A1A1A"))
        accent = spec.get("accent", pal.get("accent", "#C4943A"))
        muted = spec.get("muted", "#57534E")
        slides = spec.get("slides", [])
        total_slides = 1 + len(slides)
        cdir = out_dir / "carousel_slides"
        cdir.mkdir(parents=True, exist_ok=True)

        # Slide 01: Cover slide
        cover_html = build_carousel_slide_html(
            bg, surface, text, accent, muted,
            "CASE STUDY · 4:5 CAROUSEL",
            spec.get("title", "Project Launch Showcase"),
            spec.get("tagline", "") + " " + spec.get("subtitle", ""),
            _img_uri(slides[0].get("image")) if slides else "",
            1, total_slides, spec.get("title", "EditBro"),
        )
        cover_h_file = cdir / "_tmp_01.html"
        cover_png = cdir / "slide_01.png"
        cover_h_file.write_text(cover_html, encoding="utf-8")
        if render_html_screenshot(cover_h_file, cover_png, 1080, 1350):
            carousel_files.append(str(cover_png))
        cover_h_file.unlink(missing_ok=True)

        for idx, sl in enumerate(slides, 2):
            s_html = build_carousel_slide_html(
                bg, surface, text, accent, muted,
                sl.get("tag", f"SLIDE {idx:02d}"),
                sl.get("title", f"Beat {idx}"),
                sl.get("description", ""),
                _img_uri(sl.get("image")),
                idx, total_slides, spec.get("title", "EditBro"),
            )
            tmp_h = cdir / f"_tmp_{idx:02d}.html"
            out_p = cdir / f"slide_{idx:02d}.png"
            tmp_h.write_text(s_html, encoding="utf-8")
            if render_html_screenshot(tmp_h, out_p, 1080, 1350):
                carousel_files.append(str(out_p))
            tmp_h.unlink(missing_ok=True)

    # Also emit share-copy.txt
    title = spec.get("title", "Project Launch")
    tagline = spec.get("tagline", "")
    share_txt = (
        f"TITLE: {title} — {tagline}\n\n"
        f"LINKEDIN / X POST:\nJust shipped {title}! {tagline}\n"
        f"Edited & packaged end-to-end (motion graphics, sound pass, and Behance case study) with EditBro.\n\n"
        f"BEHANCE TAGS: Motion Design, Video Editing, Case Study, Creative Direction, UI Animation\n"
    )
    share_file = out_dir / "share-copy.txt"
    share_file.write_text(share_txt, encoding="utf-8")

    return {
        "status": "ok" if ok else "html_only",
        "html": str(html_file),
        "png": str(png_file) if ok else None,
        "carousel_slides": carousel_files,
        "share_copy": str(share_file),
        "dimensions": f"1400x{total_h}",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Behance Long-Scroll PNG case study from manifest JSON")
    parser.add_argument("--manifest", required=True, help="Path to behance_spec.json")
    parser.add_argument("--out-dir", required=True, help="Deliverables output directory")
    args = parser.parse_args()

    res = build_behance_bundle(Path(args.manifest).resolve(), Path(args.out_dir).resolve())
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
