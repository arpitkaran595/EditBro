"""Deterministic frame-accurate motion-graphics renderer (`window.seek(t)` via frame_render.mjs + audio_master.py fallback)."""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (
    REPO_ROOT,
    USER_FONTS_DIR,
    find_browser_executable,
    find_ffmpeg_pair,
    find_hardware_h264_encoder,
    find_playwright_node_pkg,
    load_style,
    measure_loudness,
    probe_media,
    render_html_screenshot,
)
from audio_master import mix_and_master


COMPONENT_TYPES = (
    "karaoke_captions",
    "liquid_glass_follow",
    "swiss_title_slam",
    "creator_card_3d",
    "stats_bento_dark",
    "glass_music_card",
    "before_after_slider",
    "comment_to_dm",
    "timeline_editor_ui",
    "glass_lower_third",
    "gradient_logo_draw",
    "terminal_build_ui",
)

COMPONENT_DEFAULT_ASPECT = {
    "karaoke_captions": "9:16",
    "liquid_glass_follow": "4:5",
    "swiss_title_slam": "4:5",
    "creator_card_3d": "4:5",
    "stats_bento_dark": "4:5",
    "glass_music_card": "4:5",
    "before_after_slider": "4:5",
    "comment_to_dm": "4:5",
    "timeline_editor_ui": "4:5",
    "glass_lower_third": "16:9",
    "gradient_logo_draw": "1:1",
    "terminal_build_ui": "4:5",
}


def _apply_params_to_storyboard(sb: dict, params: dict | None) -> dict:
    """Merge zero-credit tweak_params.json overrides cleanly into storyboard."""
    if not params:
        return sb
    out = json.loads(json.dumps(sb))
    if "style_id" in params:
        out["style_id"] = params["style_id"]
    if "fps" in params:
        out["fps"] = int(params["fps"])
    if "palette" in params and isinstance(params["palette"], dict):
        out["palette_override"] = params["palette"]
    if "scenes" in params and isinstance(params["scenes"], list):
        for i, p_sc in enumerate(params["scenes"]):
            if i < len(out.get("scenes", [])):
                for k in (
                    "type", "component", "props", "kicker", "headline", "highlight", "body", "duration", "opacity", "title_size_px",
                    "source", "quote", "highlight_text", "filename", "url", "formula", "curve", "shape",
                ):
                    if k in p_sc:
                        out["scenes"][i][k] = p_sc[k]
    return out


def _render_scene_archetype(idx: int, sc: dict, h_size: int, is_vertical: bool) -> tuple[str, dict, list[dict]]:
    """Build inner HTML, JS seek metadata, and NLE editable layer entries for any scene archetype."""
    stype = str(sc.get("type") or ("hero")).lower()
    if stype in COMPONENT_TYPES or stype == "component":
        comp_id = stype if stype in COMPONENT_TYPES else str(sc.get("component") or "swiss_title_slam").lower()
        props = dict(sc.get("props") or {})
        if sc.get("headline") and "words" not in props and comp_id == "swiss_title_slam":
            props["words"] = str(sc["headline"]).split()[:3]
        block = f'<div class="scene scene-full" id="sc-{idx}"><div class="comp-mount" id="cm-{idx}" style="position:absolute;inset:0;"></div></div>'
        meta = {"type": "component", "componentType": comp_id, "mountId": f"cm-{idx}", "props": props, "metricCount": 0}
        extra = [{"id": f"comp_{comp_id}_{idx}", "type": "shape", "name": f"Component: {comp_id}", "color": "#E5A93B", "x": 120, "y": 180, "width": 840, "height": 480}]
        return block, meta, extra
    kicker = html.escape(str(sc.get("kicker", f"BEAT {idx:02d}")))
    headline = html.escape(str(sc.get("headline", "Key Idea")))
    highlight = html.escape(str(sc.get("highlight", "")))
    body = html.escape(str(sc.get("body", "")))
    opacity = float(sc.get("opacity", 1.0))
    head_html = f'<div class="mask-line"><h1 id="sh-{idx}" style="font-size:{h_size}px">{headline}{f" <em id=\"se-{idx}\">{highlight}</em>" if highlight else ""}</h1></div>'
    extra_layers: list[dict] = []

    if stype == "chart":
        items = (sc.get("data") or sc.get("metrics") or [
            {"label": "Q1", "value": 34}, {"label": "Q2", "value": 58},
            {"label": "Q3", "value": 81}, {"label": "Q4", "value": 96},
        ])[:6]
        nums = []
        for it in items:
            raw_v = str(it.get("value", 50))
            digits = "".join(ch for ch in raw_v if ch.isdigit() or ch == ".")
            nums.append(float(digits) if digits else 50.0)
        max_v = max(1.0, max(nums))
        bars_html = []
        for bi, (it, nv) in enumerate(zip(items, nums)):
            pct = round((nv / max_v) * 100.0, 1)
            lbl = html.escape(str(it.get("label", f"D{bi+1}")))
            val_disp = html.escape(str(it.get("value", int(nv))))
            bars_html.append(
                f'<div class="ch-col">'
                f'<div class="ch-val" id="cv-{idx}-{bi}" data-target="{nv}" data-raw="{val_disp}">{val_disp}</div>'
                f'<div class="ch-track"><div class="ch-bar" id="cb-{idx}-{bi}" data-pct="{pct}"></div></div>'
                f'<div class="ch-lbl">{lbl}</div></div>'
            )
            extra_layers.append({
                "id": f"chart_bar_{idx}_{bi}", "type": "shape", "name": f"Scene {idx} Bar {lbl}",
                "color": "#FACC15", "x": 160 + bi * 150, "y": 720, "width": 84, "height": max(30, int(pct * 2.8)),
            })
        body_block = f'<div class="chart-card" id="cc-{idx}"><div class="chart-grid">{"".join(bars_html)}</div></div>'
        meta = {"type": "chart", "barCount": len(items), "metricCount": 0}
    elif stype == "quote_doc":
        source = html.escape(str(sc.get("source", "VERIFIED DOCUMENT · ARCHIVE REF")))
        quote = html.escape(str(sc.get("quote", sc.get("body", "Evidence speaks louder when highlighted in frame."))))
        hl_txt = html.escape(str(sc.get("highlight_text", sc.get("highlight", "highlighted in frame"))))
        if hl_txt and hl_txt in quote:
            quote_rendered = quote.replace(hl_txt, f'<span class="hl-wrap"><span class="hl-bg" id="hl-{idx}"></span><span class="hl-fg">{hl_txt}</span></span>', 1)
        else:
            quote_rendered = f'<span class="hl-wrap"><span class="hl-bg" id="hl-{idx}"></span><span class="hl-fg">{quote}</span></span>'
        body_block = (
            f'<div class="doc-card" id="dc-{idx}">'
            f'<div class="doc-src">{source}</div>'
            f'<blockquote class="doc-quote">“{quote_rendered}”</blockquote></div>'
        )
        extra_layers.append({
            "id": f"quote_hl_{idx}", "type": "shape", "name": f"Scene {idx} Marker Highlight",
            "color": "#FACC15", "x": 180, "y": 540, "width": 540, "height": 34,
        })
        meta = {"type": "quote_doc", "metricCount": 0}
    elif stype == "code":
        fname = html.escape(str(sc.get("filename", "editbro_pipeline.py")))
        lines = sc.get("code_lines") or [
            "python scripts/doctor.py --auto-install",
            "python scripts/transcribe.py raw.mp4 --hinglish",
            "python scripts/edit_pipeline.py --style vox-editorial-paper",
            "python scripts/export_project.py --timeline work/timeline.json",
        ]
        line_html = "".join(
            f'<div class="code-ln" id="cl-{idx}-{li}"><span class="ln-no">{li+1:02d}</span><span>{html.escape(str(ln))}</span></div>'
            for li, ln in enumerate(lines[:8])
        )
        body_block = (
            f'<div class="code-card" id="cd-{idx}">'
            f'<div class="code-top"><span class="dots"><i></i><i></i><i></i></span><span class="code-fn">{fname}</span></div>'
            f'<div class="code-body">{line_html}</div></div>'
        )
        meta = {"type": "code", "lineCount": min(8, len(lines)), "metricCount": 0}
    elif stype == "browser_ui":
        url_txt = html.escape(str(sc.get("url", "app.editbro.studio/render")))
        ui_title = html.escape(str(sc.get("ui_title", sc.get("body", "60 FPS Motion & Editable NLE Export"))))
        pills = sc.get("ui_pills") or ["60 FPS Chrome", "12 CC0 SFX", "AE .JSX Export"]
        pills_html = "".join(f'<span class="ui-pill">{html.escape(str(p))}</span>' for p in pills[:4])
        body_block = (
            f'<div class="ui-stage"><div class="browser-card" id="bu-{idx}">'
            f'<div class="br-bar"><span class="dots"><i></i><i></i><i></i></span><span class="br-url">{url_txt}</span></div>'
            f'<div class="br-body"><div class="br-title">{ui_title}</div><div class="br-pills">{pills_html}</div></div>'
            f'<div class="ui-cursor" id="cur-{idx}"></div></div></div>'
        )
        meta = {"type": "browser_ui", "metricCount": 0}
    elif stype == "math_plot":
        formula = html.escape(str(sc.get("formula", "f(x) = sin(2x) · e^(-0.15x)")))
        curve_kind = str(sc.get("curve", "sine")).lower()
        pts = []
        for s_i in range(61):
            x_n = s_i / 60.0
            sx = round(40 + x_n * 640, 1)
            if curve_kind == "parabola":
                y_n = 4 * ((x_n - 0.5) ** 2)
            elif curve_kind == "exp":
                import math
                y_n = (math.exp(2.2 * x_n) - 1.0) / (math.exp(2.2) - 1.0)
            elif curve_kind == "sigmoid":
                import math
                y_n = 1.0 / (1.0 + math.exp(-8.0 * (x_n - 0.5)))
            else:
                import math
                y_n = 0.5 - 0.42 * math.sin(x_n * math.pi * 2.8) * math.exp(-0.6 * x_n)
            sy = round(230 - y_n * 190, 1) if curve_kind != "sine" else round(30 + y_n * 210, 1)
            pts.append(f"{sx},{sy}")
        path_d = "M " + " L ".join(pts)
        body_block = (
            f'<div class="math-card" id="mp-{idx}">'
            f'<div class="math-badge">{formula}</div>'
            f'<svg viewBox="0 0 720 260" class="math-svg">'
            f'<line x1="40" y1="230" x2="680" y2="230" class="ax" />'
            f'<line x1="40" y1="20" x2="40" y2="230" class="ax" />'
            f'<path d="{path_d}" id="mpath-{idx}" class="mcurve" pathLength="100" /></svg></div>'
        )
        meta = {"type": "math_plot", "metricCount": 0}
    elif stype == "three_orbit":
        hud = html.escape(str(sc.get("body", "3D GEOMETRY TELEMETRY · 60 FPS ORBIT")))
        shape_name = html.escape(str(sc.get("shape", "icosahedron")))
        body_block = (
            f'<div class="three-card" id="tc-{idx}">'
            f'<canvas class="three-cv" id="tcv-{idx}" width="640" height="300" data-shape="{shape_name}"></canvas>'
            f'<div class="three-hud">{hud}</div></div>'
        )
        meta = {"type": "three_orbit", "canvasId": f"tcv-{idx}", "shape": shape_name, "metricCount": 0}
    else:
        metrics = sc.get("metrics", [])[:3]
        m_html = "".join(
            f'<div class="m-card" id="m-{idx}-{mi}">'
            f'<span class="m-v">{html.escape(str(m.get("value", "")))}</span>'
            f'<span class="m-k">{html.escape(str(m.get("label", "")))}</span>'
            f'<div class="m-bar"><div class="m-fill" id="mf-{idx}-{mi}"></div></div>'
            f"</div>"
            for mi, m in enumerate(metrics)
        )
        body_block = (
            f"{f'<p class=\"body\" id=\"sb-{idx}\">{body}</p>' if body else ''}"
            f"{f'<div class=\"metrics\" style=\"grid-template-columns:repeat({max(1, len(metrics))},1fr)\">{m_html}</div>' if metrics else ''}"
        )
        meta = {"type": "hero", "metricCount": len(metrics)}

    block = (
        f'<div class="scene" id="sc-{idx}" style="opacity:{opacity}">'
        f'<div class="kicker" id="sk-{idx}">{kicker}</div>'
        f"{head_html}"
        f'<div class="rule" id="sr-{idx}"></div>'
        f"{body_block}"
        f"</div>"
    )
    return block, meta, extra_layers


def build_animated_storyboard_html(
    sb: dict,
    style: dict,
    width: int,
    height: int,
    words_data: dict | None = None,
    vo_offset: float = 0.0,
) -> tuple[str, float, list[dict]]:
    """Build a self-contained deterministic window.seek(t) HTML showcase + timeline layers metadata."""
    pal = {**style.get("palette", {}), **sb.get("palette_override", {})}
    bg = pal.get("background", "#0B0D12")
    surface = pal.get("surface", "#161B22")
    text = pal.get("text", "#F8FAFC")
    accent = pal.get("accent", "#FACC15")
    accent2 = pal.get("accent_2", "#38BDF8")
    mood = sb.get("music_mood", "launch_synth")

    is_vertical = height > width
    scenes_in = sb.get("scenes", [])
    t_cursor = 0.0
    scenes_meta: list[dict] = []
    layers_for_nle: list[dict] = [
        {"id": "bg_solid", "type": "solid", "name": "Background Plate", "color": bg, "in_sec": 0.0, "out_sec": 0.0, "opacity": 100}
    ]

    scene_blocks: list[str] = []
    for idx, sc in enumerate(scenes_in, 1):
        dur = max(0.8, float(sc.get("duration", 2.5)))
        t0, t1 = round(t_cursor, 3), round(t_cursor + dur, 3)
        t_cursor = t1
        kicker = html.escape(str(sc.get("kicker", f"BEAT {idx:02d}")))
        headline = html.escape(str(sc.get("headline", "Key Idea")))
        highlight = html.escape(str(sc.get("highlight", "")))
        body = html.escape(str(sc.get("body", "")))
        opacity = float(sc.get("opacity", 1.0))
        h_size = int(sc.get("title_size_px", 60 if is_vertical else 72))
        block_html, sc_meta, extra_layers = _render_scene_archetype(idx, sc, h_size, is_vertical)
        sc_meta.update({"id": f"sc-{idx}", "t0": t0, "t1": t1, "dur": dur})
        scenes_meta.append(sc_meta)
        scene_blocks.append(block_html)

        # Record separately editable NLE layers matching every animated element
        cx, cy = width * 0.5, height * 0.42
        layers_for_nle.append({
            "id": f"shape_bar_{idx}",
            "type": "shape",
            "name": f"Scene {idx} Accent Rule",
            "color": accent,
            "x": round(width * 0.08),
            "y": round(cy + 40),
            "width": round(width * 0.36),
            "height": 4,
            "in_sec": t0,
            "out_sec": t1,
            "opacity": int(opacity * 100),
            "keyframes": {
                "opacity": [[t0, 0], [round(t0 + 0.25, 3), 100], [round(max(t0 + 0.3, t1 - 0.25), 3), 100], [t1, 0]],
                "scale": [[t0, 20, 100], [round(t0 + 0.45, 3), 100, 100]],
            },
        })
        layers_for_nle.append({
            "id": f"txt_kicker_{idx}",
            "type": "text",
            "name": f"Scene {idx} Kicker",
            "text": str(sc.get("kicker", f"BEAT {idx:02d}")),
            "font_size": 22,
            "color": accent,
            "x": round(width * 0.08),
            "y": round(height * (0.20 if is_vertical else 0.22)),
            "in_sec": t0,
            "out_sec": t1,
            "opacity": int(opacity * 100),
        })
        layers_for_nle.append({
            "id": f"txt_head_{idx}",
            "type": "text",
            "name": f"Scene {idx} Headline",
            "text": f"{sc.get('headline', 'Key Idea')} {sc.get('highlight', '')}".strip(),
            "font_size": h_size,
            "color": text,
            "x": round(width * 0.08),
            "y": round(height * (0.30 if is_vertical else 0.34)),
            "in_sec": t0,
            "out_sec": t1,
            "opacity": int(opacity * 100),
            "keyframes": {
                "position": [[t0, width * 0.08, height * 0.38], [round(t0 + 0.38, 3), width * 0.08, height * 0.34]],
                "opacity": [[t0, 0], [round(t0 + 0.28, 3), int(opacity * 100)], [round(max(t0 + 0.3, t1 - 0.2), 3), int(opacity * 100)], [t1, 0]],
            },
        })
        for el in extra_layers:
            el.setdefault("in_sec", t0)
            el.setdefault("out_sec", t1)
            el.setdefault("opacity", int(opacity * 100))
            layers_for_nle.append(el)

    total_dur = max(0.8, round(t_cursor, 3))
    layers_for_nle[0]["out_sec"] = total_dur

    pad = "160px 128px 260px 56px" if is_vertical else "72px 96px 140px"
    fonts_css = "@import url('/__editbro_fonts__/fonts.css');" if (USER_FONTS_DIR / "fonts.css").exists() else ""

    words_json_str = json.dumps((words_data or {}).get("words", []))
    scenes_meta_str = json.dumps(scenes_meta)

    doc = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
{fonts_css}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{width}px;height:{height}px;overflow:hidden;position:relative;background:{bg};color:{text};font-family:'Inter Tight','Segoe UI',system-ui,sans-serif;}}
.grid{{position:absolute;inset:0;opacity:0.24;background-image:linear-gradient({accent}22 1px,transparent 1px),linear-gradient(90deg,{accent}22 1px,transparent 1px);background-size:56px 56px;}}
.scene{{position:absolute;inset:0;padding:{pad};display:none;flex-direction:column;justify-content:center;gap:20px;}}
.scene-full{{padding:0!important;display:flex;}}
.kicker{{width:fit-content;padding:8px 16px;border-radius:8px;border:1px solid {accent}88;background:{accent}1F;color:{accent};font-family:'JetBrains Mono',Consolas,monospace;font-size:16px;font-weight:700;letter-spacing:0.12em;}}
.mask-line{{overflow:hidden;padding:4px 0;}}
h1{{font-weight:800;line-height:1.04;letter-spacing:-0.025em;}}
h1 em{{font-family:'Playfair Display',Georgia,serif;font-style:italic;color:{accent};font-weight:700;}}
.rule{{height:3px;background:linear-gradient(90deg,{accent},{accent2},transparent);width:0;}}
.body{{font-size:25px;line-height:1.42;opacity:0.86;max-width:860px;}}
.metrics{{display:grid;gap:16px;margin-top:8px;}}
.m-card{{background:{surface};border:1px solid {accent2}44;border-radius:14px;padding:20px;box-shadow:0 18px 42px rgba(0,0,0,0.22);}}
.m-v{{display:block;font-size:38px;font-weight:800;color:{accent};font-family:'JetBrains Mono',Consolas,monospace;margin-bottom:4px;}}
.m-k{{font-size:16px;opacity:0.82;display:block;margin-bottom:10px;}}
.m-bar{{height:6px;background:rgba(255,255,255,0.10);border-radius:99px;overflow:hidden;}}
.m-fill{{height:100%;background:linear-gradient(90deg,{accent},{accent2});width:0%;}}
.chart-card,.doc-card,.code-card,.browser-card,.math-card,.three-card{{background:{surface};border:1px solid {accent2}44;border-radius:16px;padding:28px;box-shadow:0 22px 48px rgba(0,0,0,0.24);max-width:1260px;width:100%;position:relative;}}
.chart-grid{{display:flex;align-items:flex-end;gap:18px;height:230px;padding-top:20px;}}
.ch-col{{flex:1;display:flex;flex-direction:column;align-items:center;gap:8px;height:100%;}}
.ch-val{{font-family:'JetBrains Mono',monospace;font-size:20px;font-weight:700;color:{accent};}}
.ch-track{{flex:1;width:100%;background:rgba(128,128,128,0.15);border-radius:10px;display:flex;align-items:flex-end;overflow:hidden;}}
.ch-bar{{width:100%;height:0%;background:linear-gradient(180deg,{accent},{accent2});border-radius:10px 10px 0 0;}}
.ch-lbl{{font-size:14px;font-weight:600;opacity:0.8;}}
.doc-src{{font-family:'JetBrains Mono',monospace;font-size:13px;letter-spacing:0.12em;color:{accent};margin-bottom:12px;}}
.doc-quote{{font-family:'Playfair Display',Georgia,serif;font-size:30px;line-height:1.38;}}
.hl-wrap{{position:relative;display:inline;padding:2px 6px;}}
.hl-bg{{position:absolute;left:0;top:2px;bottom:2px;width:0%;background:{accent};opacity:0.35;border-radius:4px;}}
.hl-fg{{position:relative;z-index:2;}}
.code-top,.br-bar{{display:flex;align-items:center;gap:12px;padding-bottom:12px;margin-bottom:14px;border-bottom:1px solid rgba(128,128,128,0.22);}}
.dots{{display:flex;gap:6px;}}
.dots i{{width:10px;height:10px;border-radius:99px;background:rgba(128,128,128,0.45);display:block;}}
.code-fn,.br-url{{font-family:'JetBrains Mono',monospace;font-size:14px;opacity:0.78;}}
.code-body{{font-family:'JetBrains Mono',Consolas,monospace;font-size:18px;line-height:1.7;}}
.code-ln{{display:flex;gap:14px;opacity:0;}}
.ln-no{{color:{accent};opacity:0.75;}}
.ui-stage{{perspective:1200px;width:100%;max-width:1260px;}}
.browser-card{{transform-origin:center center;}}
.br-title{{font-size:28px;font-weight:700;margin-bottom:16px;}}
.br-pills{{display:flex;gap:10px;flex-wrap:wrap;}}
.ui-pill{{padding:8px 16px;border-radius:999px;background:{accent}24;border:1px solid {accent}88;font-size:15px;font-weight:600;color:{accent};}}
.ui-cursor{{width:20px;height:20px;border-radius:99px;background:{accent};box-shadow:0 0 0 6px {accent}44;position:absolute;left:120px;top:120px;}}
.math-badge{{font-family:'JetBrains Mono',monospace;font-size:18px;color:{accent};margin-bottom:10px;}}
.math-svg{{width:100%;height:230px;display:block;}}
.ax{{stroke:rgba(148,163,184,0.45);stroke-width:2;}}
.mcurve{{fill:none;stroke:{accent};stroke-width:5;stroke-linecap:round;stroke-dasharray:100;stroke-dashoffset:100;}}
.three-cv{{width:100%;height:260px;display:block;border-radius:10px;background:rgba(0,0,0,0.22);}}
.three-hud{{margin-top:10px;font-family:'JetBrains Mono',monospace;font-size:14px;color:{accent};letter-spacing:0.08em;}}
#cap-wrap{{position:absolute;left:48px;right:48px;bottom:{160 if is_vertical else 42}px;display:none;justify-content:center;z-index:40;}}
#cap-pill{{padding:12px 24px;border-radius:12px;background:rgba(12,14,18,0.88);border:1px solid {accent}44;color:rgba(248,250,252,0.75);font-size:{30 if is_vertical else 24}px;font-weight:700;display:flex;gap:10px;flex-wrap:wrap;justify-content:center;}}
.cw.active{{color:{accent};}}
.cw.past{{color:#FFFFFF;}}
</style></head><body>
  <div class="grid" id="bg-grid"></div>
  {''.join(scene_blocks)}
  <div id="cap-wrap"><div id="cap-pill"></div></div>
  <script type="module">
    import {{ clamp, lerp, seg, easeOutExpo, spring, groupWords, syncCaptions, buildScore }} from '/__editbro_engines__/motion_core.js';
    import {{ mountMotionComponent, seekMotionComponent }} from '/__editbro_engines__/motion_components.js';
    let THREE = null;
    try {{ THREE = await import('/__editbro_runtime__/three/build/three.module.js'); }} catch (_) {{ THREE = null; }}
    const SCENES = {scenes_meta_str};
    const WORDS = {words_json_str};
    const GROUPS = groupWords(WORDS, {3 if is_vertical else 5});
    const VO_OFFSET = {vo_offset};
    const DUR = {total_dur};
    const ACCENT_HEX = {json.dumps(accent)};
    const threeScenes = {{}};

    SCENES.forEach((sc) => {{
      if (sc.type === 'component') {{
        const mountEl = document.getElementById(sc.mountId);
        if (mountEl) mountMotionComponent(sc.componentType, mountEl, sc.props || {{}});
      }}
    }});

    function drawFallbackWire(cv, lt) {{
      const ctx = cv.getContext('2d');
      if (!ctx) return;
      const w = cv.width, h = cv.height;
      ctx.clearRect(0, 0, w, h);
      const pts = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]];
      const edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
      const ay = lt * 0.9, ax = 0.45 + Math.sin(lt * 0.7) * 0.2;
      const cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax);
      const proj = pts.map(([x,y,z]) => {{
        const x1 = x * cy - z * sy, z1 = x * sy + z * cy;
        const y2 = y * cx - z1 * sx, z2 = y * sx + z1 * cx + 3.6;
        const s = 230 / z2;
        return [w / 2 + x1 * s, h / 2 + y2 * s];
      }});
      ctx.strokeStyle = ACCENT_HEX; ctx.lineWidth = 2.5; ctx.beginPath();
      edges.forEach(([a,b]) => {{ ctx.moveTo(proj[a][0], proj[a][1]); ctx.lineTo(proj[b][0], proj[b][1]); }});
      ctx.stroke();
    }}

    window.VIDEO = {{ w: {width}, h: {height}, duration: DUR }};

    window.seek = function(t) {{
      const g = document.getElementById('bg-grid');
      if (g) g.style.backgroundPosition = `${{-t * 18}}px ${{-t * 10}}px`;
      SCENES.forEach((sc, idx) => {{
        const i = idx + 1;
        const el = document.getElementById(sc.id);
        const visible = t >= sc.t0 - 0.15 && t <= sc.t1 + 0.15;
        el.style.display = visible ? 'flex' : 'none';
        if (!visible) return;
        const lt = Math.max(0, t - sc.t0);
        const enter = spring(lt, 14, 0.78);
        const exit = t > sc.t1 - 0.25 ? clamp(1 - seg(t, sc.t1 - 0.25, sc.t1)) : 1;
        el.style.opacity = clamp(seg(lt, 0, 0.2)) * exit;
        if (sc.type === 'component') {{
          const mountEl = document.getElementById(sc.mountId);
          if (mountEl) seekMotionComponent(sc.componentType, mountEl, lt, sc.dur, sc.props || {{}});
          return;
        }}
        const sh = document.getElementById(`sh-${{i}}`);
        if (sh) sh.style.transform = `translateY(${{lerp(56, 0, enter)}}px)`;
        const sr = document.getElementById(`sr-${{i}}`);
        if (sr) sr.style.width = `${{easeOutExpo(seg(lt, 0.15, Math.min(1.1, sc.dur * 0.6))) * 380}}px`;

        if (sc.type === 'chart') {{
          for (let bi = 0; bi < (sc.barCount || 0); bi++) {{
            const bar = document.getElementById(`cb-${{i}}-${{bi}}`);
            const valEl = document.getElementById(`cv-${{i}}-${{bi}}`);
            const prog = spring(lt - 0.12 - bi * 0.08, 12, 0.8);
            if (bar) bar.style.height = `${{parseFloat(bar.dataset.pct || '50') * prog}}%`;
            if (valEl && prog < 0.99) valEl.textContent = Math.round(parseFloat(valEl.dataset.target || '0') * prog);
            else if (valEl) valEl.textContent = valEl.dataset.raw;
          }}
        }} else if (sc.type === 'quote_doc') {{
          const hl = document.getElementById(`hl-${{i}}`);
          if (hl) hl.style.width = `${{easeOutExpo(seg(lt, 0.28, Math.min(1.4, sc.dur * 0.75))) * 100}}%`;
        }} else if (sc.type === 'code') {{
          for (let li = 0; li < (sc.lineCount || 0); li++) {{
            const ln = document.getElementById(`cl-${{i}}-${{li}}`);
            if (ln) ln.style.opacity = clamp(seg(lt, 0.14 + li * 0.18, 0.32 + li * 0.18));
          }}
        }} else if (sc.type === 'browser_ui') {{
          const bu = document.getElementById(`bu-${{i}}`);
          const cur = document.getElementById(`cur-${{i}}`);
          if (bu) bu.style.transform = `rotateY(${{lerp(-14, 4, enter)}}deg) rotateX(${{lerp(8, 2, enter)}}deg) scale(${{lerp(0.92, 1.0, enter)}})`;
          if (cur) {{
            const k = easeOutExpo(seg(lt, 0.3, Math.min(1.5, sc.dur * 0.7)));
            cur.style.left = `${{lerp(80, 420, k)}}px`;
            cur.style.top = `${{lerp(180, 108, k)}}px`;
          }}
        }} else if (sc.type === 'math_plot') {{
          const mp = document.getElementById(`mpath-${{i}}`);
          if (mp) mp.style.strokeDashoffset = `${{lerp(100, 0, easeOutExpo(seg(lt, 0.2, Math.min(1.8, sc.dur * 0.85))))}}`;
        }} else if (sc.type === 'three_orbit') {{
          const cv = document.getElementById(sc.canvasId);
          if (cv && THREE) {{
            if (!threeScenes[sc.canvasId]) {{
              try {{
                const renderer = new THREE.WebGLRenderer({{ canvas: cv, alpha: true, antialias: true }});
                renderer.setSize(cv.width, cv.height, false);
                const s3 = new THREE.Scene();
                const cam = new THREE.PerspectiveCamera(42, cv.width / cv.height, 0.1, 100);
                cam.position.set(0, 0.2, 4.2);
                const geo = sc.shape === 'torus' ? new THREE.TorusKnotGeometry(0.95, 0.28, 72, 16) : new THREE.IcosahedronGeometry(1.3, 1);
                const mat = new THREE.MeshBasicMaterial({{ color: ACCENT_HEX, wireframe: true }});
                const mesh = new THREE.Mesh(geo, mat);
                s3.add(mesh);
                threeScenes[sc.canvasId] = {{ renderer, s3, cam, mesh }};
              }} catch (_) {{ threeScenes[sc.canvasId] = 'fallback'; }}
            }}
            const st = threeScenes[sc.canvasId];
            if (st && st !== 'fallback') {{
              st.mesh.rotation.y = lt * 0.95;
              st.mesh.rotation.x = 0.35 + Math.sin(lt * 0.7) * 0.2;
              st.renderer.render(st.s3, st.cam);
            }} else {{
              drawFallbackWire(cv, lt);
            }}
          }} else if (cv) {{
            drawFallbackWire(cv, lt);
          }}
        }} else {{
          for (let m = 0; m < (sc.metricCount || 0); m++) {{
            const mc = document.getElementById(`m-${{i}}-${{m}}`);
            const mf = document.getElementById(`mf-${{i}}-${{m}}`);
            const mSp = spring(lt - 0.12 - m * 0.09, 13, 0.78);
            if (mc) mc.style.transform = `translateY(${{lerp(32, 0, mSp)}}px)`;
            if (mf) mf.style.width = `${{easeOutExpo(seg(lt, 0.25 + m * 0.1, Math.min(1.6, sc.dur * 0.8))) * 88}}%`;
          }}
        }}
      }});
      syncCaptions(t, VO_OFFSET, GROUPS, document.getElementById('cap-wrap'), document.getElementById('cap-pill'));
    }};

    window.buildAudio = async function(ctx) {{
      await buildScore(ctx, DUR, {json.dumps(mood)});
    }};

    window.seek(0);
  </script>
</body></html>"""
    return doc, total_dur, layers_for_nle


def _render_fallback_scenes(
    scenes: list[dict],
    style: dict,
    width: int,
    height: int,
    fps: int,
    tmp_dir: Path,
    ffmpeg: str,
) -> tuple[Path, list[float]]:
    """Headless Chrome static-per-scene + smooth FFmpeg fade fallback when Playwright isn't installed."""
    pal = style.get("palette", {})
    bg = pal.get("background", "#0B0D12")
    surface = pal.get("surface", "#161B22")
    text = pal.get("text", "#F8FAFC")
    accent = pal.get("accent", "#FACC15")
    accent2 = pal.get("accent_2", "#38BDF8")
    is_vertical = height > width
    pad = "200px 140px 240px 68px" if is_vertical else "88px 112px"
    h_size = "70px" if is_vertical else "78px"

    scene_clips: list[Path] = []
    cue_times: list[float] = []
    elapsed = 0.0
    v_enc, v_extra = find_hardware_h264_encoder(ffmpeg)

    for idx, sc in enumerate(scenes, 1):
        dur = float(sc.get("duration", 2.5))
        cue_times.append(elapsed)
        elapsed += dur
        kicker = html.escape(str(sc.get("kicker", f"SCENE {idx:02d}")))
        headline = html.escape(str(sc.get("headline", "Key Idea")))
        highlight = html.escape(str(sc.get("highlight", "")))
        body = html.escape(str(sc.get("body", "")))
        metrics = sc.get("metrics", [])[:3]
        metrics_html = "".join(
            f'<div class="m-card"><span class="m-v">{html.escape(str(m.get("value", "")))}</span>'
            f'<span class="m-k">{html.escape(str(m.get("label", "")))}</span></div>'
            for m in metrics
        )
        doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{width}px;height:{height}px;overflow:hidden;position:relative;background:radial-gradient(circle at 22% 18%, {accent}22 0%, {bg} 62%);color:{text};font-family:'Segoe UI',system-ui,sans-serif;padding:{pad};display:flex;flex-direction:column;justify-content:center;gap:24px;}}
.kicker{{width:fit-content;padding:9px 18px;border-radius:8px;border:1px solid {accent}88;background:{accent}1F;color:{accent};font-size:17px;font-weight:700;letter-spacing:0.12em;}}
h1{{font-size:{h_size};font-weight:800;line-height:1.04;}}
h1 em{{font-family:Georgia,serif;font-style:italic;color:{accent};}}
.body{{font-size:26px;line-height:1.45;opacity:0.86;max-width:880px;}}
.metrics{{display:grid;grid-template-columns:repeat({max(1,len(metrics))},1fr);gap:16px;}}
.m-card{{background:{surface};border:1px solid {accent2}44;border-radius:16px;padding:22px;}}
.m-v{{display:block;font-size:38px;font-weight:800;color:{accent};margin-bottom:4px;}}
.m-k{{font-size:17px;opacity:0.8;}}
</style></head><body>
<div class="kicker">{kicker}</div>
<h1>{headline}{f' <em>{highlight}</em>' if highlight else ''}</h1>
{f'<p class="body">{body}</p>' if body else ''}
{f'<div class="metrics">{metrics_html}</div>' if metrics else ''}
</body></html>"""

        s_html = tmp_dir / f"s_{idx:02d}.html"
        s_png = tmp_dir / f"s_{idx:02d}.png"
        s_mp4 = tmp_dir / f"s_{idx:02d}.mp4"
        s_html.write_text(doc, encoding="utf-8")
        if not render_html_screenshot(s_html, s_png, width, height):
            raise RuntimeError("Headless Chrome/Edge screenshot failed.")

        fade_out_st = max(0.1, dur - 0.18)
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-loop", "1", "-i", str(s_png), "-t", f"{dur:.3f}",
                "-vf", f"fps={fps},fade=t=in:st=0:d=0.18,fade=t=out:st={fade_out_st:.3f}:d=0.18,format=yuv420p",
                "-c:v", v_enc, *v_extra, "-pix_fmt", "yuv420p", str(s_mp4),
            ],
            check=True,
        )
        scene_clips.append(s_mp4)

    concat_txt = tmp_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in scene_clips), encoding="utf-8")
    silent_mp4 = tmp_dir / "silent_fb.mp4"
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(silent_mp4)],
        check=True,
    )
    return silent_mp4, cue_times


def render_storyboard(
    storyboard_path: Path,
    out_mp4: Path,
    audio_path: Path | None = None,
    sfx_dir: Path | None = None,
    params_path: Path | None = None,
    words_json: Path | None = None,
    stills_out: Path | None = None,
    timeline_out: Path | None = None,
    stems_dir: Path | None = None,
) -> dict:
    """Render storyboard.json (deterministic 30/60fps via Playwright when available, smooth fallback otherwise)."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    sb_raw = json.loads(storyboard_path.read_text(encoding="utf-8-sig"))
    params = json.loads(params_path.read_text(encoding="utf-8-sig")) if params_path and params_path.exists() else sb_raw.get("params")
    sb = _apply_params_to_storyboard(sb_raw, params)

    style_id = sb.get("style_id", "saas-launch-cinema")
    style = load_style(style_id)
    aspect = sb.get("aspect_ratio", "9:16")
    width, height = (
        (1080, 1920) if aspect == "9:16"
        else (1080, 1350) if aspect == "4:5"
        else (1920, 1080) if aspect == "16:9"
        else (1080, 1080)
    )
    fps = int(sb.get("fps", style.get("fps", 30)))
    scenes = sb.get("scenes", [])
    if not scenes:
        raise ValueError("Storyboard JSON must contain at least one scene in 'scenes'.")

    words_p = words_json or (Path(sb["words_json"]) if sb.get("words_json") else None)
    words_data = json.loads(words_p.read_text(encoding="utf-8-sig")) if words_p and words_p.exists() else None
    vo_offset = float(sb.get("vo_offset_sec", 0.0))

    doc_html, total_dur, layers = build_animated_storyboard_html(sb, style, width, height, words_data, vo_offset)

    pw_pkg = find_playwright_node_pkg()
    node_bin = shutil.which("node")
    browser_exe = find_browser_executable()
    use_pw = bool(pw_pkg and node_bin and browser_exe)

    with tempfile.TemporaryDirectory(prefix="editbro_motion_") as tmp:
        tmp_dir = Path(tmp)
        html_file = tmp_dir / "composition.html"
        html_file.write_text(doc_html, encoding="utf-8")

        if stills_out is not None and use_pw:
            times = [round(min(total_dur - 0.1, total_dur * r), 2) for r in (0.08, 0.25, 0.45, 0.65, 0.82, 0.94)]
            env = {**os.environ, "EDITBRO_PW_PATH": str(pw_pkg), "EDITBRO_CHROME": browser_exe, "EDITBRO_FFMPEG": ffmpeg}
            subprocess.run(
                [node_bin, str(REPO_ROOT / "scripts" / "frame_render.mjs"), str(html_file), str(stills_out), "--stills", ",".join(map(str, times))],
                env=env,
                check=True,
            )
            return {"status": "stills_rendered", "stills": str(stills_out), "duration": total_dur}

        score_wav: Path | None = None
        if use_pw:
            silent_mp4 = tmp_dir / "silent.mp4"
            env = {**os.environ, "EDITBRO_PW_PATH": str(pw_pkg), "EDITBRO_CHROME": browser_exe, "EDITBRO_FFMPEG": ffmpeg}
            subprocess.run(
                [node_bin, str(REPO_ROOT / "scripts" / "frame_render.mjs"), str(html_file), str(silent_mp4), str(fps), "1", "4"],
                env=env,
                check=True,
            )
            cand_score = tmp_dir / "silent_score.wav"
            if cand_score.exists():
                score_wav = cand_score
            cue_times = []
            acc = 0.0
            for sc in scenes:
                cue_times.append(acc)
                acc += float(sc.get("duration", 2.5))
        else:
            silent_mp4, cue_times = _render_fallback_scenes(scenes, style, width, height, fps, tmp_dir, ffmpeg)

        # Build timestamped SFX cues
        sfx_cues: list[dict] = []
        if sfx_dir and sfx_dir.exists():
            pool = [sfx_dir / n for n in ("sub_impact.wav", "whoosh_soft.wav", "ui_chime.wav") if (sfx_dir / n).exists()]
            for ci, ct in enumerate(cue_times):
                if pool:
                    sfx_cues.append({"time_sec": round(ct, 3), "path": str(pool[ci % len(pool)]), "gain": 0.28})

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        target_lufs = float(style.get("audio", {}).get("target_lufs", -14.5))
        tp = float(style.get("audio", {}).get("true_peak_dbtp", -1.5))

        if (audio_path and audio_path.exists()) or score_wav or sfx_cues:
            mix_and_master(
                silent_mp4,
                out_mp4,
                vo_wav=audio_path if audio_path and audio_path.exists() else None,
                vo_offset_sec=vo_offset,
                music_wav=score_wav,
                sfx_cues=sfx_cues,
                target_lufs=target_lufs,
                true_peak_dbtp=tp,
                music_volume=0.45,
                stems_dir=stems_dir,
            )
        else:
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(silent_mp4), "-c:v", "copy", "-movflags", "+faststart", str(out_mp4)], check=True)

        if timeline_out:
            timeline_out.parent.mkdir(parents=True, exist_ok=True)
            t_obj = {
                "project_name": out_mp4.stem,
                "style_id": style_id,
                "aspect_ratio": aspect,
                "resolution": {"width": width, "height": height},
                "fps": fps,
                "duration_sec": total_dur,
                "vo": {"path": str(audio_path) if audio_path else "", "offset_sec": vo_offset, "words_json": str(words_p) if words_p else ""},
                "params": sb,
                "tracks": {
                    "cuts": [{"name": out_mp4.stem, "path": str(out_mp4), "in_sec": 0.0, "out_sec": total_dur}],
                    "broll": [],
                    "layers": layers,
                    "captions": (words_data or {}).get("segments", []),
                    "sfx": sfx_cues,
                    "music": [{"path": str(score_wav) if score_wav else "", "volume": 0.45, "duck_db": -10.0}],
                },
                "deliverables": [str(out_mp4)],
            }
            timeline_out.write_text(json.dumps(t_obj, indent=2), encoding="utf-8")

    meta = probe_media(out_mp4)
    loud = measure_loudness(out_mp4) if meta.get("audio_codec") else {}
    return {
        "status": "rendered",
        "engine": "playwright_deterministic" if use_pw else "chrome_fallback",
        "output": str(out_mp4),
        "scenes": len(scenes),
        "media": meta,
        "loudness": loud,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render storyboard JSON or standalone parametric components cleanly via frame_render.mjs + audio_master")
    parser.add_argument("--storyboard", help="Path to storyboard.json")
    parser.add_argument("--component", choices=COMPONENT_TYPES, help="Render one of the 12 built-in parametric motion components directly")
    parser.add_argument("--props", help="JSON string of custom props for --component (e.g. '{\"handle\":\"@editbro\"}')")
    parser.add_argument("--aspect", choices=("9:16", "4:5", "16:9", "1:1"), help="Aspect ratio override for --component")
    parser.add_argument("--duration", type=float, default=4.0, help="Duration in seconds for --component")
    parser.add_argument("--style", default="saas-launch-cinema", help="Style pack id for --component")
    parser.add_argument("--list-components", action="store_true", help="List all 12 built-in parametric motion components and exit")
    parser.add_argument("--audio", help="Optional voiceover WAV/MP3 path")
    parser.add_argument("--words", help="Optional words.json word timing file")
    parser.add_argument("--sfx-dir", help="Optional CC0 SFX directory from sfx_forge.py")
    parser.add_argument("--params", help="Optional project_params.json overrides from tweak studio")
    parser.add_argument("--stills", help="Optional stills QA PNG output (skips full video encode)")
    parser.add_argument("--timeline-out", help="Optional timeline.json manifest output for /export-project")
    parser.add_argument("--stems-dir", help="Optional directory to write separated WAV audio stems")
    parser.add_argument("--out", help="Output MP4 path")
    args = parser.parse_args()

    if args.list_components:
        print(json.dumps({c: {"default_aspect": COMPONENT_DEFAULT_ASPECT[c]} for c in COMPONENT_TYPES}, indent=2))
        return 0

    if not args.out:
        parser.error("--out is required unless --list-components is passed.")

    if args.component:
        props_obj = json.loads(args.props) if args.props else {}
        aspect = args.aspect or COMPONENT_DEFAULT_ASPECT.get(args.component, "4:5")
        sb_payload = {
            "style_id": args.style,
            "aspect_ratio": aspect,
            "fps": 60,
            "scenes": [{"type": args.component, "duration": float(args.duration), "props": props_obj}],
        }
        with tempfile.TemporaryDirectory(prefix="eb_comp_sb_") as td:
            sb_tmp = Path(td) / "storyboard.json"
            sb_tmp.write_text(json.dumps(sb_payload, indent=2), encoding="utf-8")
            res = render_storyboard(
                sb_tmp,
                Path(args.out).resolve(),
                audio_path=Path(args.audio).resolve() if args.audio else None,
                sfx_dir=Path(args.sfx_dir).resolve() if args.sfx_dir else None,
                params_path=Path(args.params).resolve() if args.params else None,
                words_json=Path(args.words).resolve() if args.words else None,
                stills_out=Path(args.stills).resolve() if args.stills else None,
                timeline_out=Path(args.timeline_out).resolve() if args.timeline_out else None,
                stems_dir=Path(args.stems_dir).resolve() if args.stems_dir else None,
            )
    elif args.storyboard:
        res = render_storyboard(
            Path(args.storyboard).resolve(),
            Path(args.out).resolve(),
            audio_path=Path(args.audio).resolve() if args.audio else None,
            sfx_dir=Path(args.sfx_dir).resolve() if args.sfx_dir else None,
            params_path=Path(args.params).resolve() if args.params else None,
            words_json=Path(args.words).resolve() if args.words else None,
            stills_out=Path(args.stills).resolve() if args.stills else None,
            timeline_out=Path(args.timeline_out).resolve() if args.timeline_out else None,
            stems_dir=Path(args.stems_dir).resolve() if args.stems_dir else None,
        )
    else:
        parser.error("Pass either --storyboard <path> or --component <name>.")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
