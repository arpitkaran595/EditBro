"""EditBro Pro Director FFmpeg pipeline: behind-subject cutouts, split screens, 688px Poppins & capsule captions, B-roll, SFX & LUFS mix."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (
    USER_FONTS_DIR,
    escape_ffmpeg_filter_path,
    find_ffmpeg_pair,
    find_hardware_h264_encoder,
    load_style,
    measure_loudness,
    probe_media,
)
from audio_master import mix_and_master
from sfx_forge import forge_all
from stock_media import generate_procedural_broll
from storyboard_studio import build_interactive_studio_html
from subject_matte import generate_subject_mask_video

LOOK_FILTERS = {
    "clean_natural": "eq=contrast=1.05:brightness=0.01:saturation=1.06",
    "warm_tungsten": "colorbalance=rs=0.04:gs=0.01:bs=-0.05:rm=0.03:bm=-0.04,eq=contrast=1.08:saturation=1.08",
    "teal_orange_cinema": "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rh=0.05:gh=0.01:bh=-0.05,eq=contrast=1.14:brightness=-0.02:saturation=0.92",
    "high_key_bright": "eq=contrast=1.04:brightness=0.04:saturation=1.10:gamma=1.05",
    "vox_archival": "colorbalance=rs=0.03:gs=0.02:bs=-0.04,eq=contrast=1.06:saturation=0.84",
    "noir_dramatic": "hue=s=0,eq=contrast=1.28:brightness=-0.03",
    "hormozi_punch": "eq=contrast=1.16:brightness=-0.02:saturation=1.14",
}

SUB_ANIMATIONS = (
    "strip_banner_90",
    "pill_capsule",
    "pop_bounce",
    "slide_up_fade",
    "karaoke_fill",
    "word_slam",
    "karaoke_box",
)


def _hex_to_ass_bgr(hex_color: str, alpha: str = "00") -> str:
    h = (hex_color or "#FFFFFF").lstrip("#")
    if len(h) != 6:
        return f"&H{alpha}FFFFFF"
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha}{b.upper()}{g.upper()}{r.upper()}"


def _ass_time(seconds: float) -> str:
    cs = max(0, int(round(seconds * 100)))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs_rem = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs_rem:02d}"


def _load_ttf(size_px: int, font_name: str = "Poppins-Bold.ttf") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (USER_FONTS_DIR / font_name, USER_FONTS_DIR / "Poppins-Bold.ttf", USER_FONTS_DIR / "InterTight-Bold.ttf"):
        if cand.exists():
            try:
                return ImageFont.truetype(str(cand), size_px)
            except Exception:
                pass
    return ImageFont.load_default()


def compute_subtitle_geometry(width: int, height: int, style: dict, sub_anim: str | None = None) -> dict:
    """Compute exact aspect-aware subtitle defaults matching EditBro 9:16 (688px/77px Poppins) & 4:5/1:1 guide specs."""
    cap = style.get("captions", {})
    preset = cap.get("preset", "hormozi_pop")
    aspect_ratio = width / max(1, height)

    if aspect_ratio < 0.72:
        # 9:16 vertical: bottom=688px, strip_h=109px, Poppins Bold 77px @ 1920h
        scale_y = height / 1920.0
        bottom_px = int(round(688 * scale_y))
        strip_h = max(36, int(round(109 * scale_y)))
        default_font_px = max(24, int(round(77 * scale_y)))
        default_anim = sub_anim or cap.get("anim") or (
            "pop_bounce" if preset == "hormozi_pop" else
            "pill_capsule" if preset in ("glass_capsule", "iman_minimal") else
            "strip_banner_90"
        )
        aspect_label = "9:16"
    elif aspect_ratio <= 1.08:
        # 4:5 or 1:1: dark capsule pill cleanly inside lower inner action-safe margin (~14.8% bottom)
        bottom_px = int(round(height * 0.148))
        strip_h = max(32, int(round(82 * (height / 1350.0))))
        default_font_px = max(22, int(round(48 * (height / 1350.0))))
        default_anim = sub_anim or cap.get("anim") or "pill_capsule"
        aspect_label = "1:1" if abs(width - height) <= 4 else "4:5"
    else:
        # 16:9 widescreen lower-third
        bottom_px = int(round(height * 0.085))
        strip_h = max(28, int(round(74 * (height / 1080.0))))
        default_font_px = max(20, int(round(46 * (height / 1080.0))))
        default_anim = sub_anim or cap.get("anim") or "slide_up_fade"
        aspect_label = "16:9"

    anim = default_anim if default_anim in SUB_ANIMATIONS else "strip_banner_90"
    font_size = int(cap.get("font_size_px")) if (cap.get("font_size_px") and preset == "hormozi_pop" and aspect_label != "9:16") else default_font_px
    # Keep 9:16 strip_banner_90 exact 77px spec at 1080x1920
    if aspect_label == "9:16" and anim == "strip_banner_90":
        font_size = max(24, int(round(77 * (height / 1920.0))))

    strip_y = max(0, height - bottom_px - strip_h)
    margin_v = bottom_px + max(0, (strip_h - font_size) // 2) if anim == "strip_banner_90" else bottom_px
    return {
        "aspect": aspect_label,
        "anim": anim,
        "font_name": "Poppins" if anim in ("strip_banner_90", "pill_capsule") or (USER_FONTS_DIR / "Poppins-Bold.ttf").exists() else style.get("typography", {}).get("title_font", "Arial").split()[0],
        "font_size_px": font_size,
        "bottom_px": bottom_px,
        "strip_height_px": strip_h,
        "strip_y_px": strip_y,
        "strip_opacity": 0.90,
        "margin_v": margin_v,
    }


def build_ass_subtitles(
    words_data: dict,
    style: dict,
    width: int,
    height: int,
    out_ass: Path,
    sub_anim: str | None = None,
    custom_sub_style: dict | None = None,
) -> tuple[Path, dict, list[tuple[float, float]]]:
    """Generate animated ASS subtitles supporting all 6 animation modes + exact 688px/4:5 positioning."""
    cap = style.get("captions", {})
    pal = style.get("palette", {})
    geom = compute_subtitle_geometry(width, height, style, sub_anim=sub_anim)
    if custom_sub_style:
        for k in ("margin_v", "font_size_px", "font_name", "anim", "strip_y_px", "strip_height_px"):
            if k in custom_sub_style and custom_sub_style[k] is not None:
                geom[k] = custom_sub_style[k]

    anim = geom["anim"]
    font_name = geom["font_name"]
    font_size = int(geom["font_size_px"])
    margin_v = int(geom["margin_v"])
    max_words = 1 if anim == "word_slam" else int(cap.get("max_words_per_line", 3 if height >= width else 7))
    all_caps = bool(cap.get("all_caps_keywords", False)) and anim not in ("pill_capsule", "strip_banner_90")
    if anim == "karaoke_box":
        all_caps = True

    if anim == "strip_banner_90":
        primary = _hex_to_ass_bgr((custom_sub_style or {}).get("text_color") or "#111111")
        accent = _hex_to_ass_bgr((custom_sub_style or {}).get("accent_color") or "#D97706")
        outline = "&H00FFFFFF"
        back = "&H00FFFFFF"
        border_style = 1
        outline_px = 0
        shadow_px = 0
    elif anim == "karaoke_box":
        primary = "&H00FFFFFF"
        accent = _hex_to_ass_bgr((custom_sub_style or {}).get("accent_color") or "#FACC15")
        outline = "&H000A0B0E"
        back = "&H900A0B0E"
        border_style = 1
        outline_px = 6
        shadow_px = 3
    else:
        raw_text = ((custom_sub_style or {}).get("text_color") or pal.get("text") or "#FFFFFF").lstrip("#")
        lum = 255.0
        if len(raw_text) == 6:
            lum = 0.2126 * int(raw_text[0:2], 16) + 0.7152 * int(raw_text[2:4], 16) + 0.0722 * int(raw_text[4:6], 16)
        prim_hex = "#FFFFFF" if (anim == "pill_capsule" or lum < 120.0) else f"#{raw_text}"
        primary = _hex_to_ass_bgr(prim_hex)
        accent = _hex_to_ass_bgr((custom_sub_style or {}).get("accent_color") or ("#FACC15" if anim == "pill_capsule" else pal.get("accent", "#FACC15")))
        outline = "&H00121214" if anim == "pill_capsule" else "&H00000000"
        back = "&H24161618" if anim == "pill_capsule" else ("&H90111111" if lum < 120.0 else "&H66000000")
        border_style = 3 if anim == "pill_capsule" else 1
        outline_px = 6 if anim == "pill_capsule" else (4 if anim in ("pop_bounce", "word_slam") else 2)
        shadow_px = 0 if anim == "pill_capsule" else 2

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary},{accent},{outline},{back},1,0,0,0,100,100,0,0,{border_style},{outline_px},{shadow_px},2,64,64,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    words = words_data.get("words", [])
    events: list[str] = []
    active_spans: list[tuple[float, float]] = []
    cx = width // 2
    base_y = max(40, height - margin_v)

    if words:
        for i in range(0, len(words), max_words):
            chunk = words[i : i + max_words]
            if not chunk:
                continue
            chunk_start = float(chunk[0]["start"])
            chunk_end = max(chunk_start + 0.15, float(chunk[-1]["end"]))
            active_spans.append((chunk_start, chunk_end))

            if anim == "karaoke_fill":
                k_parts = []
                for j, w in enumerate(chunk):
                    txt = str(w["word"]).replace("{", "").replace("}", "")
                    wd_cs = max(8, int(round((float(w["end"]) - float(w["start"])) * 100)))
                    k_parts.append(f"{{\\kf{wd_cs}}}{txt}")
                line_txt = "{\\fad(60,40)}" + " ".join(k_parts)
                events.append(f"Dialogue: 0,{_ass_time(chunk_start)},{_ass_time(chunk_end)},Default,,0,0,0,,{line_txt}")
                continue

            for active_idx, active_w in enumerate(chunk):
                start = float(active_w["start"])
                end = float(active_w["end"])
                if active_idx + 1 < len(chunk):
                    end = max(end, float(chunk[active_idx + 1]["start"]))
                end = max(end, start + 0.08)

                parts = []
                for j, w in enumerate(chunk):
                    txt = str(w["word"]).replace("{", "").replace("}", "")
                    if all_caps and (len(txt) >= 4 or j == active_idx):
                        txt = txt.upper()
                    if j == active_idx:
                        if anim == "word_slam":
                            parts.append(f"{{\\be1\\c{accent}\\fscx128\\fscy128\\t(0,95,\\fscx100\\fscy100)}}{txt}")
                        elif anim == "karaoke_box":
                            parts.append(f"{{\\1c&H000A0B0E&\\3c{accent}\\bord10\\fscx114\\fscy114}}{txt}{{\\1c{primary}\\3c{outline}\\bord{outline_px}\\fscx100\\fscy100}}")
                        elif anim == "pop_bounce":
                            parts.append(f"{{\\c{accent}\\fscx118\\fscy118\\t(0,85,\\fscx100\\fscy100)}}{txt}{{\\c{primary}\\fscx100\\fscy100}}")
                        else:
                            parts.append(f"{{\\c{accent}}}{txt}{{\\c{primary}}}")
                    else:
                        parts.append(txt)

                body_txt = " ".join(parts)
                if anim == "pill_capsule":
                    # Padding inside BorderStyle=3 produces clean capsule pill margins matching Image 1
                    body_txt = f"  {body_txt}  "
                prefix = ""
                if anim == "slide_up_fade" and active_idx == 0:
                    prefix = f"{{\\fad(90,40)\\move({cx},{base_y + 18},{cx},{base_y},0,110)}}"
                events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{prefix}{body_txt}")
    else:
        for seg in words_data.get("segments", []):
            txt = str(seg.get("text", "")).strip()
            if txt:
                s_t, e_t = float(seg["start"]), float(seg["end"])
                active_spans.append((s_t, e_t))
                line = f"  {txt}  " if anim == "pill_capsule" else txt
                events.append(f"Dialogue: 0,{_ass_time(s_t)},{_ass_time(e_t)},Default,,0,0,0,,{line}")

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass, geom, active_spans


def _render_graphic_overlay_png(
    headline: str,
    kicker: str,
    width: int,
    height: int,
    accent_hex: str,
    text_hex: str,
    out_png: Path,
    mode: str = "behind_subject",
) -> Path:
    """Create crisp transparent RGBA overlay graphic PNG (massive behind-subject headline or floating HUD card)."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    ac = tuple(int(accent_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)) if len(accent_hex.lstrip("#")) == 6 else (250, 204, 21)
    tx = tuple(int(text_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)) if len(text_hex.lstrip("#")) == 6 else (248, 250, 252)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    if mode == "behind_subject":
        f_size = max(48, int(round(width * 0.145)))
        font = _load_ttf(f_size, "Poppins-Bold.ttf")
        sub_font = _load_ttf(max(20, int(round(width * 0.036))), "Poppins-SemiBold.ttf")
        txt = headline.upper()[:18]
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw = bbox[2] - bbox[0]
        tx_x = max(24, (width - tw) // 2)
        ty = int(round(height * 0.21))
        # Subtle glow backdrop bar behind letters
        draw.rounded_rectangle([max(16, tx_x - 36), ty - 14, min(width - 16, tx_x + tw + 36), ty + (bbox[3] - bbox[1]) + 28], radius=24, fill=(ac[0], ac[1], ac[2], 38))
        draw.text((tx_x + 4, ty + 6), txt, font=font, fill=(0, 0, 0, 140))
        draw.text((tx_x, ty), txt, font=font, fill=(ac[0], ac[1], ac[2], 235))
        if kicker:
            kb = draw.textbbox((0, 0), kicker.upper(), font=sub_font)
            kx = max(24, (width - (kb[2] - kb[0])) // 2)
            draw.text((kx, max(20, ty - 46)), kicker.upper(), font=sub_font, fill=(tx[0], tx[1], tx[2], 210))
    else:
        # Floating upper badge / glass card
        cw, ch = int(width * 0.78), int(height * 0.11)
        cx0, cy0 = (width - cw) // 2, int(height * 0.08)
        draw.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=18, fill=(14, 16, 22, 215), outline=(ac[0], ac[1], ac[2], 190), width=3)
        font = _load_ttf(max(22, int(ch * 0.34)), "Poppins-Bold.ttf")
        draw.text((cx0 + 28, cy0 + int(ch * 0.28)), headline[:32], font=font, fill=(255, 255, 255, 245))

    img.save(out_png)
    return out_png


def generate_director_plan(
    video_in: Path,
    wdata: dict,
    style: dict,
    aspect: str,
    broll_files: list[Path],
    style_id: str,
    sub_geom: dict,
) -> dict:
    """Build a Pro Editor Director Plan: behind-subject depth graphics, 50/50 split screens, zoom punches & SFX cues."""
    meta = probe_media(video_in)
    dur = max(1.0, float(meta.get("duration") or 3.0))
    pal = style.get("palette", {})
    accent = pal.get("accent", "#FACC15")

    words = wdata.get("words") or []
    # Extract punchy 1-2 word keywords cleanly for behind-subject giant headlines
    def _phrase_at(t: float) -> str:
        near = [w["word"] for w in words if abs(float(w["start"]) - t) < 1.2]
        if near:
            best = max(near, key=lambda s: len(s))
            return best.strip(",.?!").upper()
        return "PRO EDIT"

    beats: list[dict] = []
    # 0.0 -> 2.4s: Energetic Hook Push-in Zoom
    beats.append({"id": "beat_hook", "kind": "zoom_punch", "in_sec": 0.0, "out_sec": round(min(dur, 2.2), 2), "scale": 1.14, "sfx": "whoosh_whip"})

    # 2.2s -> 4.8s: Character-Behind Huge Typography Depth Cutout!
    if dur >= 2.3:
        t1 = 2.2
        t2 = round(min(dur, 4.6), 2)
        beats.append({
            "id": "beat_behind",
            "kind": "behind_subject",
            "headline": _phrase_at(t1) or "FOCUS",
            "kicker": "DEEP DEPTH",
            "in_sec": t1,
            "out_sec": t2,
            "color": accent,
            "behind_subject": True,
            "sfx": "sub_impact",
        })

    # 4.6s -> 7.6s: 50/50 Split Screen with B-roll or procedural plate
    if dur >= 4.8:
        t1 = 4.6
        t2 = round(min(dur, 7.6), 2)
        b_asset = str(broll_files[0]) if broll_files else ""
        beats.append({
            "id": "beat_split",
            "kind": "split_screen",
            "layout": "top_bottom" if aspect in ("9:16", "4:5") else "left_right",
            "headline": _phrase_at(t1) or "BREAKDOWN",
            "broll_path": b_asset,
            "in_sec": t1,
            "out_sec": t2,
            "color": accent,
            "sfx": "whoosh_soft",
        })

    # Subsequent pattern interrupts every 2.4s rotating rich parametric motion components + zoom punches
    comp_rotation = (
        "swiss_title_slam",
        "stats_bento_dark",
        "before_after_slider",
        "liquid_glass_follow",
        "glass_lower_third",
        "creator_card_3d",
        "terminal_build_ui",
        "comment_to_dm",
    )
    cur = 7.6
    bi = 1
    while cur + 1.0 < dur:
        nxt = round(min(dur, cur + 2.4), 2)
        kind = "zoom_punch" if bi % 2 == 1 else "floating_card"
        comp_id = comp_rotation[(bi // 2) % len(comp_rotation)]
        b_asset = str(broll_files[bi % len(broll_files)]) if broll_files else ""
        beats.append({
            "id": f"beat_extra_{bi}",
            "kind": kind,
            "component": comp_id if kind == "floating_card" else None,
            "headline": _phrase_at(cur) or "KEY INSIGHT",
            "broll_path": b_asset,
            "scale": 1.16 if kind == "zoom_punch" else 1.0,
            "in_sec": round(cur, 2),
            "out_sec": nxt,
            "color": accent,
            "sfx": "pop_bubble" if kind == "floating_card" else "ui_chime",
        })
        cur = nxt
        bi += 1

    return {
        "style_id": style_id,
        "aspect": aspect,
        "duration_sec": dur,
        "subtitle_config": sub_geom,
        "beats": beats,
    }


def render_edit(
    video_in: Path,
    words_json: Path | None,
    style_id: str,
    project_dir: Path,
    music_in: Path | None,
    preview: bool,
    out_mp4: Path,
    broll_cues: list[dict] | None = None,
    jump_punch: bool = True,
    director_mode: str = "pro",
    sub_anim: str | None = None,
    plan_json: Path | None = None,
    plan_only: bool = False,
) -> dict:
    """Execute Pro Director (or moodboard-approved) multi-layer render + subtitle burn + sidechain SFX mix."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    style = load_style(style_id)
    meta = probe_media(video_in)
    width = meta["width"] or 1080
    height = meta["height"] or 1920
    fps = int(style.get("fps", 30))
    dur = float(meta["duration"] or 1.0)

    if preview:
        scale_w = 720 if height > width else (720 if width == height else 1280)
        scale_h = int(round(scale_w * height / max(width, 1)))
        scale_h += scale_h % 2
        width, height = scale_w, scale_h

    aspect = "9:16" if height / max(1, width) > 1.35 else ("16:9" if width / max(1, height) > 1.08 else ("1:1" if abs(width - height) <= 4 else "4:5"))

    work_dir = project_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    sfx_dir = project_dir / "assets" / "sfx"
    sfx_map = forge_all(sfx_dir)

    broll_dir = project_dir / "assets" / "broll"
    broll_dir.mkdir(parents=True, exist_ok=True)
    discovered_broll = sorted(
        [p for p in broll_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".mp4", ".mov")]
    )
    if director_mode == "pro" and not discovered_broll:
        gen_b = generate_procedural_broll(broll_dir, style_id=style_id, label="director_split_card", width=max(640, width), height=max(360, height // 2), as_video=False)
        discovered_broll = [Path(gen_b["path"])]

    wdata: dict = {}
    if words_json and words_json.exists():
        wdata = json.loads(words_json.read_text(encoding="utf-8-sig"))

    custom_sub_style = None
    approved_plan: dict | None = None
    if plan_json and plan_json.exists():
        approved_plan = json.loads(plan_json.read_text(encoding="utf-8-sig"))
        custom_sub_style = approved_plan.get("subtitle_config")

    sub_geom = compute_subtitle_geometry(width, height, style, sub_anim=sub_anim or (custom_sub_style or {}).get("anim"))

    if approved_plan:
        director_plan = approved_plan
    elif director_mode == "pro":
        director_plan = generate_director_plan(video_in, wdata, style, aspect, discovered_broll, style_id, sub_geom)
    else:
        director_plan = {"style_id": style_id, "aspect": aspect, "duration_sec": dur, "subtitle_config": sub_geom, "beats": []}

    plan_file = work_dir / "director_plan.json"
    plan_file.write_text(json.dumps(director_plan, indent=2), encoding="utf-8")

    # Build ASS captions FIRST so even --plan-only has real subtitle layers ready
    ass_path: Path | None = None
    active_spans: list[tuple[float, float]] = []
    if wdata:
        ass_path, sub_geom, active_spans = build_ass_subtitles(
            wdata, style, width, height, work_dir / "captions.ass",
            sub_anim=sub_anim or (custom_sub_style or {}).get("anim"),
            custom_sub_style=custom_sub_style,
        )

    # Assemble editable timeline.json layers cleanly for storyboard_studio & /export-project
    layers_for_nle: list[dict] = [
        {"id": "grade_look", "type": "solid", "name": f"Style Grade ({style.get('color_grade', {}).get('look_id', 'clean_natural')})", "color": style.get("palette", {}).get("background", "#0B0D12"), "in_sec": 0.0, "out_sec": dur, "opacity": 0}
    ]
    sfx_cues: list[dict] = []
    broll_entries_tl: list[dict] = []

    behind_beats = [b for b in director_plan.get("beats", []) if b.get("kind") == "behind_subject" or b.get("behind_subject")]
    split_beats = [b for b in director_plan.get("beats", []) if b.get("kind") == "split_screen"]
    zoom_beats = [b for b in director_plan.get("beats", []) if b.get("kind") == "zoom_punch"]
    card_beats = [b for b in director_plan.get("beats", []) if b.get("kind") in ("floating_card", "pip_card")]

    for bi_idx, b in enumerate(director_plan.get("beats", []), 1):
        t0, t1 = float(b.get("in_sec", 0)), float(b.get("out_sec", dur))
        if b.get("sfx") and b["sfx"] in sfx_map:
            sfx_cues.append({"time_sec": max(0.0, t0), "path": sfx_map[b["sfx"]], "gain": 0.42})
        if b.get("headline"):
            layers_for_nle.append({
                "id": b.get("id", f"layer_{bi_idx}"),
                "type": "text",
                "name": f"{b.get('kind', 'graphic').upper()}: {b['headline']}",
                "text": b["headline"],
                "font_size": int(round(width * 0.145)) if b.get("behind_subject") else 48,
                "color": b.get("color", style.get("palette", {}).get("accent", "#FACC15")),
                "x": int(b.get("x", round(width * 0.14))),
                "y": int(b.get("y", round(height * (0.21 if b.get("behind_subject") else 0.12)))),
                "in_sec": t0,
                "out_sec": t1,
                "behind_subject": bool(b.get("behind_subject")),
                "opacity": int(b.get("opacity", 100)),
            })

    if broll_cues:
        for b in broll_cues:
            broll_entries_tl.append(b)
    for sb in split_beats + card_beats:
        if sb.get("broll_path"):
            broll_entries_tl.append({"path": sb["broll_path"], "in_sec": sb["in_sec"], "out_sec": sb["out_sec"]})

    tl_file = work_dir / "timeline.json"
    tl_obj = {
        "project_name": project_dir.name,
        "style_id": style_id,
        "aspect_ratio": aspect,
        "resolution": {"width": width, "height": height},
        "fps": fps,
        "duration_sec": dur,
        "subtitle_config": sub_geom,
        "director_plan": str(plan_file),
        "vo": {"path": str(video_in), "offset_sec": 0.0, "words_json": str(words_json) if words_json else ""},
        "tracks": {
            "cuts": [{"name": video_in.stem, "path": str(video_in), "in_sec": 0.0, "out_sec": dur}],
            "broll": broll_entries_tl,
            "layers": layers_for_nle,
            "captions": wdata.get("segments") or [{"start": float(w["start"]), "end": float(w["end"]), "text": w["word"]} for w in wdata.get("words", [])],
            "sfx": sfx_cues,
            "music": [{"path": str(music_in), "volume": 0.36, "duck_db": -10.0}] if music_in else [],
        },
        "deliverables": [] if plan_only else [str(out_mp4)],
    }
    tl_file.write_text(json.dumps(tl_obj, indent=2), encoding="utf-8")
    studio_html = project_dir / "renders" / "storyboard_studio.html"
    build_interactive_studio_html(tl_obj, studio_html, embed_keyframes=True)

    if plan_only:
        return {
            "status": "planned",
            "director_mode": director_mode,
            "director_plan": str(plan_file),
            "timeline_json": str(tl_file),
            "storyboard_studio": str(studio_html),
            "subtitle_config": sub_geom,
            "beats_count": len(director_plan.get("beats", [])),
        }

    # --- BUILD COMPLEX VIDEO GRAPH (Grades + Zooms + Behind-Subject Depth + Split Screen + B-Roll + 90% Strip + ASS) ---
    look_id = style.get("color_grade", {}).get("look_id", "clean_natural")
    pal = style.get("palette", {})
    accent_hex = pal.get("accent", "#FACC15")
    text_hex = pal.get("text", "#F8FAFC")

    inputs = ["-i", str(video_in)]
    in_idx = 1
    filter_blocks: list[str] = []

    # Base scale + zoom punches (dynamic zoom without zoompan wobble)
    pw = int(width * 1.18) + (int(width * 1.18) % 2)
    ph = int(height * 1.18) + (int(height * 1.18) % 2)
    zoom_conds = []
    for zb in zoom_beats:
        zoom_conds.append(f"between(t,{float(zb['in_sec']):.2f},{float(zb['out_sec']):.2f})")
    if zoom_conds:
        cond = "+".join(zoom_conds)
        zoom_vf = (
            f"scale={pw}:{ph}:flags=lanczos,"
            f"crop=w='if({cond},{width},{width})':h='if({cond},{height},{height})':"
            f"x='if({cond},(iw-{width})/2,(iw-{width})/2)':y='if({cond},(ih-{height})/2,(ih-{height})/2)'"
        )
        # Apply actual zoom ratio for zoom beats by cropping tighter then scaling back
        scale_expr = f"if({cond},1.14,1.0)"
        zoom_vf = (
            f"scale=w='trunc(iw*{scale_expr}/2)*2':h='trunc(ih*{scale_expr}/2)*2':eval=frame:flags=lanczos,"
            f"crop={width}:{height}:(iw-{width})/2:(ih-{height})/2"
        )
        base_scale = f"scale={width}:{height}:flags=lanczos,{zoom_vf}"
    elif jump_punch:
        base_scale = (
            f"scale={pw}:{ph}:flags=lanczos,"
            f"crop=w={width}:h={height}:x='if(lt(mod(t,5),2.5),(iw-{width})/2,(iw-{width})*0.42)':y='(ih-{height})/2'"
        )
    else:
        base_scale = f"scale={width}:{height}:flags=lanczos"

    base_chain = f"[0:v]{base_scale},fps={fps},{LOOK_FILTERS.get(look_id, LOOK_FILTERS['clean_natural'])}[base0]"
    filter_blocks.append(base_chain)
    cur_lbl = "[base0]"

    # 1. Character-Behind Depth Layering (`character ke piche`)
    if behind_beats:
        matte_mp4 = work_dir / "subject_matte.mp4"
        generate_subject_mask_video(video_in, matte_mp4, width=width, height=height, max_duration_sec=dur)
        # Split cur_lbl so foreground speaker copy stays clean while graphic goes between!
        filter_blocks.append(f"{cur_lbl}split=2[bg_src][fg_rgb]")
        bg_lbl = "[bg_src]"
        enable_all = "+".join(f"between(t,{float(b['in_sec']):.2f},{float(b['out_sec']):.2f})" for b in behind_beats)

        for bi, bb in enumerate(behind_beats):
            g_png = work_dir / f"behind_{bi}.png"
            _render_graphic_overlay_png(
                str(bb.get("headline", "FOCUS")), str(bb.get("kicker", "")),
                width, height, str(bb.get("color", accent_hex)), text_hex, g_png, mode="behind_subject"
            )
            inputs.extend(["-i", str(g_png)])
            g_idx = in_idx
            in_idx += 1
            nxt_bg = f"[bg_g{bi}]"
            filter_blocks.append(f"{bg_lbl}[{g_idx}:v]overlay=0:0:enable='between(t,{float(bb['in_sec']):.2f},{float(bb['out_sec']):.2f})'{nxt_bg}")
            bg_lbl = nxt_bg

        inputs.extend(["-i", str(matte_mp4)])
        m_idx = in_idx
        in_idx += 1
        filter_blocks.append(f"[{m_idx}:v]format=gray[fg_alpha]")
        filter_blocks.append("[fg_rgb]format=rgba[fg_rgba]")
        filter_blocks.append("[fg_rgba][fg_alpha]alphamerge[fg_keyed]")
        filter_blocks.append(f"{bg_lbl}[fg_keyed]overlay=0:0:enable='{enable_all}'[after_depth]")
        cur_lbl = "[after_depth]"

    # 2. Split Screen 50/50 Compositing
    for si, sb in enumerate(split_beats):
        bpath = Path(sb["broll_path"]) if sb.get("broll_path") and Path(sb["broll_path"]).exists() else None
        if not bpath:
            bpath = Path(generate_procedural_broll(broll_dir, style_id=style_id, label=f"split_{si}", width=width, height=max(2, height // 2), as_video=False)["path"])
        t0, t1 = float(sb["in_sec"]), float(sb["out_sec"])
        inputs.extend(["-i", str(bpath)])
        b_idx = in_idx
        in_idx += 1
        is_tb = sb.get("layout", "top_bottom") == "top_bottom"
        if is_tb:
            half_h = (height // 2) - ((height // 2) % 2)
            filter_blocks.append(f"{cur_lbl}split=2[sp_pass{si}][sp_cam{si}]")
            filter_blocks.append(f"[sp_cam{si}]crop={width}:{half_h}:0:(ih-{half_h})/2[cam_top{si}]")
            filter_blocks.append(f"[{b_idx}:v]scale={width}:{half_h}:force_original_aspect_ratio=increase,crop={width}:{half_h}[broll_bot{si}]")
            filter_blocks.append(f"[cam_top{si}][broll_bot{si}]vstack=inputs=2,drawbox=x=0:y={half_h - 2}:w={width}:h=4:color={accent_hex}:t=fill[split_full{si}]")
            filter_blocks.append(f"[sp_pass{si}][split_full{si}]overlay=0:0:enable='between(t,{t0:.2f},{t1:.2f})'[after_sp{si}]")
        else:
            half_w = (width // 2) - ((width // 2) % 2)
            filter_blocks.append(f"{cur_lbl}split=2[sp_pass{si}][sp_cam{si}]")
            filter_blocks.append(f"[sp_cam{si}]crop={half_w}:{height}:(iw-{half_w})/2:0[cam_l{si}]")
            filter_blocks.append(f"[{b_idx}:v]scale={half_w}:{height}:force_original_aspect_ratio=increase,crop={half_w}:{height}[broll_r{si}]")
            filter_blocks.append(f"[cam_l{si}][broll_r{si}]hstack=inputs=2,drawbox=x={half_w - 2}:y=0:w=4:h={height}:color={accent_hex}:t=fill[split_full{si}]")
            filter_blocks.append(f"[sp_pass{si}][split_full{si}]overlay=0:0:enable='between(t,{t0:.2f},{t1:.2f})'[after_sp{si}]")
        cur_lbl = f"[after_sp{si}]"

    # 3. Floating Parametric Component Cutaways (`motion_components.js`) & `--broll` Overlays
    overlay_list = list(broll_cues or [])
    for ci, cb in enumerate(card_beats):
        comp_id = cb.get("component")
        comp_vid = work_dir / f"comp_{ci}.mp4"
        rendered_comp = False
        if comp_id and not preview:
            try:
                from motion_render import render_storyboard as _render_comp_sb
                cw = width if width % 2 == 0 else width - 1
                ch = max(360, int(round(height * 0.42)))
                ch -= ch % 2
                sb_tmp_p = work_dir / f"_comp_sb_{ci}.json"
                sb_tmp_p.write_text(json.dumps({
                    "style_id": style_id,
                    "aspect_ratio": aspect,
                    "fps": fps,
                    "scenes": [{
                        "type": comp_id,
                        "headline": str(cb.get("headline", "KEY INSIGHT")),
                        "duration": max(1.2, float(cb["out_sec"]) - float(cb["in_sec"])),
                        "props": cb.get("props") or ({"text": str(cb.get("headline", "KEY INSIGHT"))} if comp_id == "karaoke_captions" else {}),
                    }],
                }), encoding="utf-8")
                _render_comp_sb(sb_tmp_p, comp_vid)
                if comp_vid.exists():
                    overlay_list.append({
                        "path": str(comp_vid), "in_sec": cb["in_sec"], "out_sec": cb["out_sec"],
                        "width": int(round(width * 0.88)), "x": int(round(width * 0.06)),
                        "y": int(round(height * 0.08)), "is_video": True,
                    })
                    rendered_comp = True
            except Exception:
                rendered_comp = False
        if not rendered_comp:
            c_png = work_dir / f"card_{ci}.png"
            _render_graphic_overlay_png(str(cb.get("headline", "KEY POINT")), "", width, height, accent_hex, text_hex, c_png, mode="card")
            overlay_list.append({"path": str(c_png), "in_sec": cb["in_sec"], "out_sec": cb["out_sec"], "width": width, "x": 0, "y": 0})

    for oi, ov in enumerate(overlay_list):
        op = Path(ov.get("path", ""))
        if not op.exists():
            continue
        t0 = float(ov.get("in_sec", 0.0))
        t1 = float(ov.get("out_sec", min(dur, t0 + 2.4)))
        ow = int(ov.get("width", round(width * 0.84)))
        ox = int(ov.get("x", round((width - ow) / 2)))
        oy = int(ov.get("y", round(height * 0.14)))
        inputs.extend(["-i", str(op)])
        o_idx = in_idx
        in_idx += 1
        pts_shift = f"setpts=PTS-STARTPTS+{t0:.3f}/TB," if ov.get("is_video") or op.suffix.lower() in (".mp4", ".mov", ".webm") else ""
        filter_blocks.append(f"[{o_idx}:v]{pts_shift}scale={ow}:-1[ovsc{oi}]")
        filter_blocks.append(f"{cur_lbl}[ovsc{oi}]overlay=x={ox}:y={oy}:eof_action=pass:enable='between(t,{t0:.2f},{t1:.2f})'[after_ov{oi}]")
        cur_lbl = f"[after_ov{oi}]"

    # 4. Exact 9:16 109px 90%-opacity strip behind Poppins Bold 77px ASS captions + fontsdir
    if sub_geom["anim"] == "strip_banner_90" and active_spans:
        en_expr = "+".join(f"between(t,{max(0.0, s):.2f},{e:.2f})" for s, e in active_spans[:40])
        sy = sub_geom["strip_y_px"]
        sh = sub_geom["strip_height_px"]
        filter_blocks.append(f"{cur_lbl}drawbox=x=0:y={sy}:w={width}:h={sh}:color=white@0.90:t=fill:enable='{en_expr}'[with_strip]")
        cur_lbl = "[with_strip]"

    if ass_path:
        fonts_arg = f":fontsdir='{escape_ffmpeg_filter_path(USER_FONTS_DIR)}'" if USER_FONTS_DIR.exists() else ""
        filter_blocks.append(f"{cur_lbl}ass='{escape_ffmpeg_filter_path(ass_path)}'{fonts_arg},setsar=1[vout]")
    else:
        filter_blocks.append(f"{cur_lbl}setsar=1[vout]")

    # Render video stream (silent visual pass first, then cleanly mastered via 3-track audio_master if SFX/music/VO active)
    if preview:
        v_enc, v_extra = "libx264", ["-preset", "veryfast", "-crf", "23"]
    else:
        hw_enc, hw_extra = find_hardware_h264_encoder(ffmpeg)
        v_enc, v_extra = (hw_enc, hw_extra) if hw_enc != "libx264" else ("libx264", ["-preset", "medium", "-crf", "18"])

    has_audio = bool(meta.get("audio_codec"))
    visual_tmp = work_dir / "_visual_pass.mp4" if (sfx_cues or (music_in and music_in.exists())) else out_mp4

    cmd = [
        ffmpeg, "-y", "-v", "error", *inputs,
        "-filter_complex", ";".join(filter_blocks),
        "-map", "[vout]",
    ]
    if has_audio and visual_tmp == out_mp4:
        cmd.extend(["-map", "0:a", "-c:a", "aac", "-b:a", "192k"])
    elif has_audio:
        cmd.extend(["-map", "0:a", "-c:a", "copy"])

    cmd.extend([
        "-c:v", v_enc, *v_extra, "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", "-t", f"{dur:.3f}", str(visual_tmp),
    ])
    subprocess.run(cmd, check=True)

    target_lufs = float(style.get("audio", {}).get("target_lufs", -14.5))
    true_peak = float(style.get("audio", {}).get("true_peak_dbtp", -1.5))

    if visual_tmp != out_mp4:
        if has_audio or sfx_cues or (music_in and music_in.exists()):
            mix_and_master(
                visual_tmp, out_mp4,
                music_wav=music_in if music_in and music_in.exists() else None,
                sfx_cues=sfx_cues,
                target_lufs=target_lufs,
                true_peak_dbtp=true_peak,
                music_volume=0.36,
                stems_dir=work_dir / "stems",
            )
        else:
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(visual_tmp), "-c", "copy", str(out_mp4)], check=True)
        if visual_tmp.exists():
            visual_tmp.unlink()

    qa_sheet = project_dir / "renders" / "qa_sheet.jpg"
    qa_sheet.parent.mkdir(parents=True, exist_ok=True)
    out_meta = probe_media(out_mp4)
    interval = max(0.4, out_meta["duration"] / 8.0) if out_meta["duration"] > 0 else 1.5
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(out_mp4), "-vf", f"fps=1/{interval:.3f},scale=320:-1,tile=4x2", "-frames:v", "1", "-update", "1", str(qa_sheet)],
        check=False,
    )
    loud = measure_loudness(out_mp4) if out_meta.get("audio_codec") else {}
    return {
        "status": "rendered",
        "preview": preview,
        "director_mode": director_mode,
        "encoder": v_enc,
        "style": style_id,
        "look": look_id,
        "subtitle_config": sub_geom,
        "output": str(out_mp4),
        "director_plan": str(plan_file),
        "timeline_json": str(tl_file),
        "storyboard_studio": str(studio_html),
        "qa_sheet": str(qa_sheet) if qa_sheet.exists() else None,
        "media": out_meta,
        "loudness": loud,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro Pro Director video, caption, split-screen & behind-subject render pipeline")
    parser.add_argument("--input", required=True, help="Source video path")
    parser.add_argument("--words", help="Optional words.json path from transcribe.py or tts_free.py")
    parser.add_argument("--style", default="hormozi-kinetic-pop", help="Style ID or path")
    parser.add_argument("--project", required=True, help="EditBro project directory")
    parser.add_argument("--music", help="Optional background music track (auto-ducked)")
    parser.add_argument("--broll", help="Optional JSON array of B-roll/card overlay cues")
    parser.add_argument("--director", choices=["pro", "basic"], default="pro", help="Pro auto split/zoom/behind-subject vs minimal cut")
    parser.add_argument("--sub-anim", choices=list(SUB_ANIMATIONS), help="Override subtitle animation preset")
    parser.add_argument("--plan", help="Optional user-approved moodboard JSON from storyboard_studio.html")
    parser.add_argument("--plan-only", action="store_true", help="Only generate director_plan.json + timeline.json without encoding")
    parser.add_argument("--jump-punch", action="store_true", help="Enable periodic retention crop punch")
    parser.add_argument("--no-jump-punch", action="store_true", help="Disable periodic crop punch")
    parser.add_argument("--preview", action="store_true", help="Fast 720p preview encode")
    parser.add_argument("--out", help="Explicit output MP4 path")
    args = parser.parse_args()

    proj = Path(args.project).resolve()
    out_mp4 = Path(args.out).resolve() if args.out else (proj / ("renders/preview.mp4" if args.preview else "deliverables/final.mp4"))
    broll_list = json.loads(Path(args.broll).read_text(encoding="utf-8-sig")) if args.broll else None
    res = render_edit(
        Path(args.input).resolve(),
        Path(args.words).resolve() if args.words else None,
        args.style,
        proj,
        Path(args.music).resolve() if args.music else None,
        args.preview,
        out_mp4,
        broll_cues=broll_list,
        jump_punch=(not args.no_jump_punch),
        director_mode=args.director,
        sub_anim=args.sub_anim,
        plan_json=Path(args.plan).resolve() if args.plan else None,
        plan_only=args.plan_only,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
