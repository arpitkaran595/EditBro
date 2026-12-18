"""EditBro Pro Director Talking-Head Pipeline: Browser-rendered kinetic behind-subject depth, full-screen editorial polarity cutaways, spring insight cards, dynamic reframes, 688px/editorial captions, CC0 SFX & -14.5 LUFS mix."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (
    REPO_ROOT,
    USER_FONTS_DIR,
    USER_HOME,
    escape_ffmpeg_filter_path,
    find_ffmpeg_pair,
    find_hardware_h264_encoder,
    get_venv_python,
    load_style,
    measure_loudness,
    probe_media,
)
from audio_master import mix_and_master
from sfx_forge import forge_all
from stock_media import generate_procedural_broll
from storyboard_studio import build_interactive_studio_html
from subject_matte import ensure_selfie_model, generate_subject_mask_video, probe_talking_head_scene

LOOK_FILTERS = {
    "clean_natural": "eq=contrast=1.05:brightness=0.01:saturation=1.06",
    "warm_tungsten": "colorbalance=rs=0.04:gs=0.01:bs=-0.05:rm=0.03:bm=-0.04,eq=contrast=1.08:saturation=1.08",
    "teal_orange_cinema": "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rh=0.05:gh=0.01:bh=-0.05,eq=contrast=1.14:brightness=-0.02:saturation=0.92",
    "high_key_bright": "eq=contrast=1.04:brightness=0.04:saturation=1.10:gamma=1.05",
    "vox_archival": "colorbalance=rs=0.03:gs=0.02:bs=-0.04,eq=contrast=1.06:saturation=0.84",
    "noir_dramatic": "hue=s=0,eq=contrast=1.28:brightness=-0.03",
    "hormozi_punch": "eq=contrast=1.12:brightness=-0.01:saturation=1.10",
}

SUB_ANIMATIONS = (
    "strip_banner_90",
    "pill_capsule",
    "pop_bounce",
    "slide_up_fade",
    "karaoke_fill",
    "word_slam",
    "karaoke_box",
    "editorial_mixed",
)

STOPWORDS = {
    "THE", "AND", "FOR", "THAT", "THIS", "WITH", "FROM", "HAVE", "JUST", "WERE",
    "BEEN", "VERY", "INTO", "YOUR", "WHAT", "WHEN", "WHERE", "WHICH", "ABOUT",
    "THERE", "THEIR", "WOULD", "COULD", "SHOULD", "BECAUSE", "REALLY", "ACTUALLY",
    "GOING", "THINK", "THOUGHT", "THING", "THINGS", "LIKE", "SOME", "MORE", "ONLY",
    "ALSO", "EVEN", "THEN", "THAN", "THEM", "THEY", "WILL", "DONT", "DIDNT", "WASNT",
    "WERENT", "ISNT", "ARENT", "CANT", "WONT", "HERE", "OVER", "AFTER", "BEFORE",
}


def _resolve_fonts_dir() -> Path:
    """Return ~/.editbro/fonts if populated, else bundled repo assets/fonts for zero-setup offline rendering."""
    bundled = REPO_ROOT / "assets" / "fonts"
    if (USER_FONTS_DIR / "InterTight-Bold.ttf").exists():
        return USER_FONTS_DIR
    if (bundled / "InterTight-Bold.ttf").exists():
        return bundled
    return USER_FONTS_DIR


def ensure_studio_runtime() -> None:
    """Auto-bootstrap studio fonts, MediaPipe selfie model, and Playwright motion runtime on fresh machines."""
    ensure_selfie_model()
    pw_ok = (
        (USER_HOME / "motion-runtime" / "node_modules" / "playwright-core" / "index.mjs").exists()
        or (REPO_ROOT / "node_modules" / "playwright-core" / "index.mjs").exists()
    )
    fdir = _resolve_fonts_dir()
    fonts_ok = (fdir / "InterTight-Bold.ttf").exists() and (fdir / "PlayfairDisplay-BoldItalic.ttf").exists()
    if not pw_ok or not fonts_ok:
        py = str(get_venv_python() or sys.executable)
        doctor_script = Path(__file__).resolve().parent / "doctor.py"
        if doctor_script.exists():
            subprocess.run([py, str(doctor_script), "--auto-install"], capture_output=True, check=False)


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


def _load_ttf(size_px: int, font_name: str = "InterTight-Bold.ttf") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (USER_FONTS_DIR / font_name, USER_FONTS_DIR / "InterTight-Bold.ttf", USER_FONTS_DIR / "Poppins-Bold.ttf"):
        if cand.exists():
            try:
                return ImageFont.truetype(str(cand), size_px)
            except Exception:
                pass
    return ImageFont.load_default()


def compute_subtitle_geometry(width: int, height: int, style: dict, sub_anim: str | None = None) -> dict:
    """Compute exact aspect-aware subtitle defaults matching EditBro 9:16 (688px/77px Poppins) & editorial specs."""
    cap = style.get("captions", {})
    preset = cap.get("preset", "hormozi_pop")
    style_id = str(style.get("id", ""))
    aspect_ratio = width / max(1, height)

    if aspect_ratio < 0.72:
        scale_y = height / 1920.0
        bottom_px = int(round(688 * scale_y))
        strip_h = max(36, int(round(109 * scale_y)))
        default_font_px = max(24, int(round(77 * scale_y)))
        if sub_anim:
            default_anim = sub_anim
        elif cap.get("anim"):
            default_anim = cap.get("anim")
        elif style_id in ("moonshot-shortform-pro", "viral-talking-head-edits"):
            default_anim = "editorial_mixed"
        elif preset == "hormozi_pop":
            default_anim = "pop_bounce"
        elif preset in ("glass_capsule", "iman_minimal"):
            default_anim = "pill_capsule"
        else:
            default_anim = "strip_banner_90"
        aspect_label = "9:16"
    elif aspect_ratio <= 1.08:
        bottom_px = int(round(height * 0.148))
        strip_h = max(32, int(round(82 * (height / 1350.0))))
        default_font_px = max(22, int(round(48 * (height / 1350.0))))
        default_anim = sub_anim or cap.get("anim") or "pill_capsule"
        aspect_label = "1:1" if abs(width - height) <= 4 else "4:5"
    else:
        bottom_px = int(round(height * 0.085))
        strip_h = max(28, int(round(74 * (height / 1080.0))))
        default_font_px = max(20, int(round(46 * (height / 1080.0))))
        default_anim = sub_anim or cap.get("anim") or "slide_up_fade"
        aspect_label = "16:9"

    anim = default_anim if default_anim in SUB_ANIMATIONS else "strip_banner_90"
    if anim == "editorial_mixed" and aspect_label == "9:16":
        scale_y = height / 1920.0
        bottom_px = int(round(410 * scale_y))
        font_size = max(28, int(round(74 * scale_y)))
        font_name = "Inter Tight" if (_resolve_fonts_dir() / "InterTight-Bold.ttf").exists() else "Poppins"
    else:
        font_size = int(cap.get("font_size_px")) if (cap.get("font_size_px") and preset == "hormozi_pop" and aspect_label != "9:16") else default_font_px
        if aspect_label == "9:16" and anim == "strip_banner_90":
            font_size = max(24, int(round(77 * (height / 1920.0))))
        font_name = "Poppins" if anim in ("strip_banner_90", "pill_capsule") or (_resolve_fonts_dir() / "Poppins-Bold.ttf").exists() else style.get("typography", {}).get("title_font", "Arial").split()[0]

    strip_y = max(0, height - bottom_px - strip_h)
    margin_v = bottom_px + max(0, (strip_h - font_size) // 2) if anim == "strip_banner_90" else bottom_px
    return {
        "aspect": aspect_label,
        "anim": anim,
        "font_name": font_name,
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
    mute_windows: list[tuple[float, float]] | None = None,
) -> tuple[Path, dict, list[tuple[float, float]]]:
    """Generate animated ASS subtitles supporting all 8 animation modes + cutaway suppression windows."""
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
    max_words = 1 if anim == "word_slam" else (3 if anim == "editorial_mixed" else int(cap.get("max_words_per_line", 3 if height >= width else 7)))
    all_caps = bool(cap.get("all_caps_keywords", False)) and anim not in ("pill_capsule", "strip_banner_90", "editorial_mixed")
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
    elif anim == "editorial_mixed":
        primary = "&H00F4F6F8"
        accent = _hex_to_ass_bgr((custom_sub_style or {}).get("accent_color") or "#F2B544")
        outline = "&H000D0F14"
        back = "&H800A0C10"
        border_style = 1
        outline_px = 5
        shadow_px = 3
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

    serif_font = "Playfair Display" if (_resolve_fonts_dir() / "PlayfairDisplay-BoldItalic.ttf").exists() else font_name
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

    def _in_mute(t0: float, t1: float) -> bool:
        if not mute_windows:
            return False
        mid = 0.5 * (t0 + t1)
        return any(ms - 0.04 <= mid <= me + 0.04 for ms, me in mute_windows)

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
            if _in_mute(chunk_start, chunk_end):
                continue
            active_spans.append((chunk_start, chunk_end))

            if anim == "karaoke_fill":
                k_parts = []
                for w in chunk:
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
                if _in_mute(start, end):
                    continue

                parts = []
                for j, w in enumerate(chunk):
                    txt = str(w["word"]).replace("{", "").replace("}", "")
                    if all_caps and (len(txt) >= 4 or j == active_idx):
                        txt = txt.upper()
                    if j == active_idx:
                        if anim == "editorial_mixed":
                            clean_up = re.sub(r"[^A-Za-z]", "", txt).upper()
                            use_serif = len(clean_up) >= 5 and clean_up not in STOPWORDS
                            if use_serif:
                                parts.append(f"{{\\fn{serif_font}\\i1\\c{accent}\\fscx114\\fscy114\\t(0,95,\\fscx104\\fscy104)}}{txt}{{\\fn{font_name}\\i0\\c{primary}\\fscx100\\fscy100}}")
                            else:
                                parts.append(f"{{\\c&H00FFFFFF&\\fscx112\\fscy112\\t(0,90,\\fscx100\\fscy100)}}{txt}{{\\c{primary}\\fscx100\\fscy100}}")
                        elif anim == "word_slam":
                            parts.append(f"{{\\be1\\c{accent}\\fscx128\\fscy128\\t(0,95,\\fscx100\\fscy100)}}{txt}")
                        elif anim == "karaoke_box":
                            parts.append(f"{{\\1c&H000A0B0E&\\3c{accent}\\bord10\\fscx114\\fscy114}}{txt}{{\\1c{primary}\\3c{outline}\\bord{outline_px}\\fscx100\\fscy100}}")
                        elif anim == "pop_bounce":
                            parts.append(f"{{\\c{accent}\\fscx118\\fscy118\\t(0,85,\\fscx100\\fscy100)}}{txt}{{\\c{primary}\\fscx100\\fscy100}}")
                        else:
                            parts.append(f"{{\\c{accent}}}{txt}{{\\c{primary}}}")
                    else:
                        if anim == "editorial_mixed":
                            parts.append(f"{{\\c&H50E4E4E7&}}{txt}{{\\c{primary}}}")
                        else:
                            parts.append(txt)

                body_txt = " ".join(parts)
                if anim == "pill_capsule":
                    body_txt = f"  {body_txt}  "
                prefix = ""
                if anim in ("slide_up_fade", "editorial_mixed") and active_idx == 0:
                    prefix = f"{{\\fad(75,35)\\move({cx},{base_y + 14},{cx},{base_y},0,95)}}"
                events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{prefix}{body_txt}")
    else:
        for seg in words_data.get("segments", []):
            txt = str(seg.get("text", "")).strip()
            if txt:
                s_t, e_t = float(seg["start"]), float(seg["end"])
                if _in_mute(s_t, e_t):
                    continue
                active_spans.append((s_t, e_t))
                line = f"  {txt}  " if anim == "pill_capsule" else txt
                events.append(f"Dialogue: 0,{_ass_time(s_t)},{_ass_time(e_t)},Default,,0,0,0,,{line}")

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass, geom, active_spans


def _extract_hero_word(words: list[dict], t_start: float, t_end: float, used: set[str]) -> tuple[str, str]:
    """Select a high-salience non-stopword spoken inside [t_start, t_end] + a crisp 2-word setup kicker."""
    win = [w for w in words if float(w.get("start", 0)) >= t_start - 0.5 and float(w.get("start", 0)) <= t_end + 0.5]
    best_word = ""
    best_score = -1
    best_idx = 0
    for idx, w in enumerate(win):
        clean = re.sub(r"[^A-Za-z0-9]", "", str(w.get("word", ""))).upper()
        if len(clean) < 4 or clean in STOPWORDS or clean in used:
            continue
        score = min(11, len(clean)) * 2 + (3 if clean.isalpha() else 0)
        if score > best_score:
            best_score = score
            best_word = clean[:12]
            best_idx = idx
    if not best_word:
        for w in win:
            clean = re.sub(r"[^A-Za-z0-9]", "", str(w.get("word", ""))).upper()
            if len(clean) >= 4 and clean not in used:
                best_word = clean[:12]
                break
    if not best_word:
        best_word = "FOCUS"
    used.add(best_word)
    prev_words = [re.sub(r"[^A-Za-z0-9']", "", str(w.get("word", ""))) for w in win[max(0, best_idx - 2):best_idx]]
    kicker = " ".join([p for p in prev_words if p]).upper()[:22]
    return best_word, kicker


def _extract_phrase_window(words: list[dict], target_t: float, max_dur: float = 2.1) -> tuple[float, float, list[dict], str]:
    """Extract a natural 4-8 word spoken clause near target_t with exact Whisper word timestamps."""
    if not words:
        return target_t, target_t + 1.8, [{"text": "The", "start": target_t, "end": target_t + 0.4}, {"text": "Shift", "start": target_t + 0.4, "end": target_t + 1.1, "highlight": True}], "KEY MOMENT"

    start_i = 0
    best_dist = 1e9
    for idx, w in enumerate(words):
        d = abs(float(w.get("start", 0)) - target_t)
        if d < best_dist:
            best_dist = d
            start_i = idx

    # Snap backward slightly if previous word ended a sentence (., ?, !)
    for back in range(max(0, start_i - 2), min(len(words), start_i + 3)):
        if back > 0 and str(words[back - 1].get("word", "")).rstrip().endswith((".", "?", "!")):
            start_i = back
            break

    t0 = float(words[start_i].get("start", target_t))
    picked: list[dict] = []
    for j in range(start_i, min(len(words), start_i + 8)):
        wj = words[j]
        ws = float(wj.get("start", t0))
        we = float(wj.get("end", ws + 0.25))
        if picked and (we - t0 > max_dur) and len(picked) >= 4:
            break
        clean_txt = str(wj.get("word", "")).strip()
        if not clean_txt:
            continue
        alpha = re.sub(r"[^A-Za-z]", "", clean_txt).upper()
        picked.append({
            "text": clean_txt,
            "start": round(ws, 3),
            "end": round(we, 3),
            "highlight": False,
        })
        if clean_txt.endswith((".", "?", "!")) and len(picked) >= 4:
            break

    if not picked:
        return target_t, target_t + 1.8, [{"text": "Key", "start": target_t, "end": target_t + 0.5}, {"text": "Moment", "start": target_t + 0.5, "end": target_t + 1.2, "highlight": True}], "KEY MOMENT"

    # Mark 1-2 strongest words as italic serif accent highlights
    cand_indices = [k for k, tk in enumerate(picked) if re.sub(r"[^A-Za-z]", "", tk["text"]).upper() not in STOPWORDS and len(tk["text"]) >= 4]
    if cand_indices:
        best_k = max(cand_indices, key=lambda k: len(picked[k]["text"]))
        picked[best_k]["highlight"] = True
    else:
        picked[-1]["highlight"] = True

    t1 = max(t0 + 1.35, min(t0 + max_dur + 0.25, float(picked[-1]["end"]) + 0.16))
    headline = " ".join(tk["text"] for tk in picked)
    return round(t0, 2), round(t1, 2), picked, headline


def generate_director_plan(
    video_in: Path,
    wdata: dict,
    style: dict,
    aspect: str,
    broll_files: list[Path],
    style_id: str,
    sub_geom: dict,
    scene_probe: dict | None = None,
) -> dict:
    """Build a Moonshot / @creativeedits.mov Studio Director Plan with wall-aware contrast, rotoscoped behind-head type, spring cards, and full-screen editorial polarity cutaways."""
    meta = probe_media(video_in)
    dur = max(1.0, float(meta.get("duration") or 3.0))
    scene = scene_probe or probe_talking_head_scene(video_in)
    words = wdata.get("words") or []
    used_heroes: set[str] = set()

    auto_ink = scene.get("auto_ink", "#14161E")
    auto_accent = scene.get("auto_accent", "#D9381E")
    behind_y = float(scene.get("behind_y_ratio", 0.25))
    cutaway_theme = scene.get("cutaway_theme", "obsidian")
    is_bright_wall = bool(scene.get("is_bright_wall", True))

    beats: list[dict] = []
    # 1. 0.0s -> 1.9s: Immediate Hook Push-In Zoom
    beats.append({
        "id": "beat_hook",
        "kind": "zoom_punch",
        "in_sec": 0.0,
        "out_sec": round(min(dur, 1.9), 2),
        "scale": 1.13,
        "sfx": "whoosh_whip",
    })

    # 2. 1.95s -> 4.35s: Immediate Signature Rotoscoped Behind-Speaker Beat (Poster Background Swap!)
    if dur >= 2.4:
        t1 = 1.95
        t2 = round(min(dur, 4.35), 2)
        hero_w, kicker_w = _extract_hero_word(words, t1, t2, used_heroes)
        beats.append({
            "id": "beat_behind_1",
            "kind": "poster_bg_swap",
            "variant": "cobalt",
            "headline": hero_w,
            "kicker": kicker_w or "WATCH THIS",
            "in_sec": t1,
            "out_sec": t2,
            "color": auto_ink,
            "accent": auto_accent,
            "y_ratio": behind_y,
            "behind_subject": True,
            "sfx": "sub_impact",
        })

    # 3. Auto-trigger rich zero-box studio presets populated with user's exact Whisper speech (zero manual prompting needed!)
    behind_presets = (
        ("marquee_whip_behind", {"hollow": False, "accent": "#FACC15"}),
        ("poster_bg_swap", {"variant": "target"}),
        ("spotlight_sticker_polarity", {"variant": "cream_blob"}),
        ("poster_bg_swap", {"variant": "grid"}),
        ("behind_subject", {}),
    )
    cutaway_presets = (
        "fluted_orbit_arc",
        "slate_metallic_node",
        "velvet_glass_orb",
        "polarity_cutaway",
    )
    pattern_cycle = ("cutaway_auto", "behind_auto", "zoom_punch")
    cur = 5.0
    step_idx = 0
    cutaway_num = 1
    behind_num = 0
    while cur + 1.4 < dur:
        slot = pattern_cycle[step_idx % len(pattern_cycle)]
        if slot == "cutaway_auto" and words and (dur - cur) >= 2.1:
            p0, p1, p_words, p_head = _extract_phrase_window(words, cur + 0.20, max_dur=2.2)
            if p0 < cur - 0.35:
                p0 = round(cur, 2)
                p1 = round(min(dur - 0.3, p0 + 2.05), 2)
            ckind = cutaway_presets[(cutaway_num - 1) % len(cutaway_presets)]
            # Build 2 punchy spoken tags on clean word boundaries (never slice mid-word!)
            def _word_cap(txt: str, limit: int) -> str:
                out_w: list[str] = []
                for tok in txt.split():
                    cand = " ".join(out_w + [tok])
                    if len(cand) > limit and out_w:
                        break
                    out_w.append(tok)
                return " ".join(out_w)

            clean_ws = [re.sub(r"[^A-Za-z0-9' -]", "", w["text"]).strip() for w in p_words if w.get("text")]
            clean_ws = [w for w in clean_ws if w]
            mid_split = max(1, len(clean_ws) // 2)
            tag1 = _word_cap(" ".join(clean_ws[:mid_split]), 18) or "key shift"
            tag2 = _word_cap(" ".join(clean_ws[mid_split:]), 18) or _word_cap(p_head, 18)
            hero_c, kick_c = _extract_hero_word(words, p0, p1, used_heroes)
            beats.append({
                "id": f"beat_cutaway_{cutaway_num}",
                "kind": ckind,
                "headline": (hero_c if ckind in ("slate_metallic_node", "velvet_glass_orb") else _word_cap(p_head, 28)),
                "kicker": kick_c or f"0{cutaway_num} // KEY SHIFT",
                "tags": [tag1, tag2],
                "words": p_words,
                "theme": cutaway_theme if cutaway_num % 2 == 1 else ("paper" if cutaway_theme == "obsidian" else "obsidian"),
                "accent": auto_accent,
                "in_sec": p0,
                "out_sec": p1,
                "sfx": "paper_slide",
            })
            cutaway_num += 1
            cur = round(p1 + 0.65, 2)
        elif slot == "behind_auto":
            t1 = round(cur, 2)
            t2 = round(min(dur - 0.2, cur + 2.40), 2)
            hero_w, kicker_w = _extract_hero_word(words, t1, t2, used_heroes)
            bkind, b_extra = behind_presets[behind_num % len(behind_presets)]
            beat_obj = {
                "id": f"beat_behind_{behind_num + 2}",
                "kind": bkind,
                "headline": hero_w,
                "kicker": kicker_w,
                "in_sec": t1,
                "out_sec": t2,
                "color": auto_ink,
                "accent": auto_accent,
                "y_ratio": behind_y,
                "behind_subject": True,
                "sfx": "sub_impact",
            }
            beat_obj.update(b_extra)
            beats.append(beat_obj)
            behind_num += 1
            cur = round(t2 + 0.60, 2)
        else:
            t1 = round(cur, 2)
            t2 = round(min(dur, cur + 2.0), 2)
            beats.append({
                "id": f"beat_zoom_{step_idx + 1}",
                "kind": "zoom_punch",
                "in_sec": t1,
                "out_sec": t2,
                "scale": 1.13,
                "sfx": "ui_click",
            })
            cur = round(t2 + 0.45, 2)
        step_idx += 1

    return {
        "style_id": style_id,
        "aspect": aspect,
        "duration_sec": dur,
        "scene_probe": scene,
        "subtitle_config": sub_geom,
        "beats": beats,
    }


def _render_browser_motion_clips(
    beats: list[dict],
    width: int,
    height: int,
    fps: int,
    work_dir: Path,
    scene: dict,
) -> dict[str, Path]:
    """Batch-render animated behind_subject, polarity_cutaway, and kinetic_card clips via talking_head_compositor.mjs."""
    node_exe = shutil.which("node")
    comp_script = Path(__file__).resolve().parent / "talking_head_compositor.mjs"
    if not node_exe or not comp_script.exists():
        return {}

    clips_dir = work_dir / "motion_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    jobs: list[dict] = []
    out_map: dict[str, Path] = {}

    opaque_kinds = {
        "polarity_cutaway",
        "poster_bg_swap",
        "marquee_whip_behind",
        "spotlight_sticker_polarity",
        "fluted_orbit_arc",
        "slate_metallic_node",
        "velvet_glass_orb",
        "color_wall_marquee",
    }
    supported_kinds = opaque_kinds | {
        "behind_subject",
        "kinetic_card",
        "hollow_figure",
        "concentric_rings",
        "three_tier_caption",
    }
    for i, b in enumerate(beats):
        kind = b.get("kind")
        if kind not in supported_kinds:
            continue
        bid = str(b.get("id", f"m_{i}"))
        dur = max(0.5, round(float(b["out_sec"]) - float(b["in_sec"]), 3))
        ext = ".mp4" if kind in opaque_kinds else ".mov"
        out_p = clips_dir / f"{bid}{ext}"
        jobs.append({
            "id": bid,
            "kind": kind,
            "in_sec": float(b["in_sec"]),
            "duration": dur,
            "headline": b.get("headline", "FOCUS"),
            "kicker": b.get("kicker", ""),
            "variant": b.get("variant", "cobalt"),
            "hollow": bool(b.get("hollow", False)),
            "tags": b.get("tags", []),
            "tier1": b.get("tier1", ""),
            "tier2": b.get("tier2", ""),
            "tier3": b.get("tier3", ""),
            "ink": b.get("color") or scene.get("auto_ink", "#14161E"),
            "kicker_color": scene.get("auto_kicker", "#52525B"),
            "accent": b.get("accent") or scene.get("auto_accent", "#D9381E"),
            "y_ratio": float(b.get("y_ratio", scene.get("behind_y_ratio", 0.25) if kind in ("behind_subject", "poster_bg_swap", "marquee_whip_behind", "spotlight_sticker_polarity") else 0.08)),
            "theme": b.get("theme", scene.get("cutaway_theme", "obsidian")),
            "card_dark": b.get("card_dark", bool(scene.get("is_bright_wall", True))),
            "words": b.get("words", []),
            "out_path": str(out_p),
        })
        out_map[bid] = out_p

    if not jobs:
        return {}

    spec_file = clips_dir / "jobs.json"
    spec_file.write_text(json.dumps({"width": width, "height": height, "fps": fps, "jobs": jobs}, indent=2), encoding="utf-8")
    res = subprocess.run([node_exe, str(comp_script), str(spec_file)], capture_output=True, text=True)
    if res.returncode != 0:
        return {}
    return {k: p for k, p in out_map.items() if p.exists() and p.stat().st_size > 500}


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
    """Execute Pro Director multi-layer browser motion render + rotoscoped depth + polarity cutaways + LUFS mix."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    ensure_studio_runtime()

    style = load_style(style_id)
    meta = probe_media(video_in)
    width = meta["width"] or 1080
    height = meta["height"] or 1920
    fps = int(round(float(meta.get("fps") or style.get("fps", 30))))
    fps = max(24, min(60, fps))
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

    wdata: dict = {}
    if words_json and words_json.exists():
        wdata = json.loads(words_json.read_text(encoding="utf-8-sig"))

    custom_sub_style = None
    approved_plan: dict | None = None
    if plan_json and plan_json.exists():
        approved_plan = json.loads(plan_json.read_text(encoding="utf-8-sig"))
        custom_sub_style = approved_plan.get("subtitle_config")

    sub_geom = compute_subtitle_geometry(width, height, style, sub_anim=sub_anim or (custom_sub_style or {}).get("anim"))
    scene_probe = (approved_plan or {}).get("scene_probe") or (probe_talking_head_scene(video_in) if director_mode == "pro" else {})

    if approved_plan:
        director_plan = approved_plan
    elif director_mode == "pro":
        director_plan = generate_director_plan(video_in, wdata, style, aspect, discovered_broll, style_id, sub_geom, scene_probe=scene_probe)
    else:
        director_plan = {"style_id": style_id, "aspect": aspect, "duration_sec": dur, "scene_probe": scene_probe, "subtitle_config": sub_geom, "beats": []}

    plan_file = work_dir / "director_plan.json"
    plan_file.write_text(json.dumps(director_plan, indent=2), encoding="utf-8")

    beats_all = director_plan.get("beats", [])
    behind_beats = [
        b for b in beats_all
        if b.get("kind") in (
            "behind_subject",
            "color_wall_marquee",
            "concentric_rings",
            "poster_bg_swap",
            "marquee_whip_behind",
            "spotlight_sticker_polarity",
        ) or b.get("behind_subject")
    ]
    split_beats = [b for b in beats_all if b.get("kind") == "split_screen"]
    zoom_beats = [b for b in beats_all if b.get("kind") == "zoom_punch"]
    cutaway_beats = [
        b for b in beats_all
        if b.get("kind") in (
            "polarity_cutaway",
            "fluted_orbit_arc",
            "slate_metallic_node",
            "velvet_glass_orb",
        )
    ]
    card_beats = [b for b in beats_all if b.get("kind") in ("kinetic_card", "floating_card", "pip_card", "hollow_figure", "three_tier_caption") and not b.get("behind_subject")]

    # Suppress bottom ASS captions during full-screen editorial polarity cutaways so they never double-render
    cutaway_windows = [(float(b["in_sec"]), float(b["out_sec"])) for b in cutaway_beats]

    ass_path: Path | None = None
    active_spans: list[tuple[float, float]] = []
    if wdata:
        ass_path, sub_geom, active_spans = build_ass_subtitles(
            wdata, style, width, height, work_dir / "captions.ass",
            sub_anim=sub_anim or (custom_sub_style or {}).get("anim"),
            custom_sub_style=custom_sub_style,
            mute_windows=cutaway_windows,
        )

    layers_for_nle: list[dict] = [
        {"id": "grade_look", "type": "solid", "name": f"Style Grade ({style.get('color_grade', {}).get('look_id', 'clean_natural')})", "color": style.get("palette", {}).get("background", "#0B0D12"), "in_sec": 0.0, "out_sec": dur, "opacity": 0}
    ]
    sfx_cues: list[dict] = []
    broll_entries_tl: list[dict] = []

    for bi_idx, b in enumerate(beats_all, 1):
        t0, t1 = float(b.get("in_sec", 0)), float(b.get("out_sec", dur))
        if b.get("sfx") and b["sfx"] in sfx_map:
            sfx_cues.append({"time_sec": max(0.0, t0), "path": sfx_map[b["sfx"]], "gain": 0.36})
        if b.get("headline"):
            layers_for_nle.append({
                "id": b.get("id", f"layer_{bi_idx}"),
                "type": "text",
                "name": f"{b.get('kind', 'graphic').upper()}: {b['headline']}",
                "text": b["headline"],
                "font_size": int(round(width * 0.16)) if b.get("behind_subject") else 52,
                "color": b.get("color", scene_probe.get("auto_ink", "#14161E")),
                "x": int(b.get("x", round(width * 0.10))),
                "y": int(b.get("y", round(height * float(b.get("y_ratio", 0.24 if b.get("behind_subject") else 0.10))))),
                "in_sec": t0,
                "out_sec": t1,
                "behind_subject": bool(b.get("behind_subject")),
                "opacity": int(b.get("opacity", 100)),
            })

    if broll_cues:
        broll_entries_tl.extend(broll_cues)
    for sb in split_beats:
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
            "music": [{"path": str(music_in), "volume": 0.32, "duck_db": -14.0}] if music_in else [],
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
            "scene_probe": scene_probe,
            "beats_count": len(beats_all),
        }

    # --- VIRTUAL MULTI-CAM & OPTICAL MOTION-BLUR CHOREOGRAPHY (Pre-Matte so rotoscope stays 100% pixel-locked) ---
    choreo_script = Path(__file__).resolve().parent / "camera_choreographer.py"
    effective_video_in = video_in
    if choreo_script.exists() and director_mode == "pro" and not preview:
        choreo_out = work_dir / "choreographed_base.mp4"
        choreo_cmd = [
            sys.executable, str(choreo_script),
            "--input", str(video_in),
            "--out", str(choreo_out),
            "--width", str(width),
            "--height", str(height),
            "--grain", "2.6",
        ]
        try:
            subprocess.run(choreo_cmd, check=True, capture_output=True)
            if choreo_out.exists() and choreo_out.stat().st_size > 10000:
                effective_video_in = choreo_out
        except Exception:
            effective_video_in = video_in

    # --- RENDER BROWSER MOTION CLIPS (Behind-Subject Type + Editorial Polarity Cutaways + Spring Cards) ---
    motion_clip_map = _render_browser_motion_clips(beats_all, width, height, fps, work_dir, scene_probe)

    look_id = style.get("color_grade", {}).get("look_id", "clean_natural")
    pal = style.get("palette", {})
    accent_hex = scene_probe.get("auto_accent") or pal.get("accent", "#D9381E")

    inputs = ["-i", str(effective_video_in)]
    in_idx = 1
    filter_blocks: list[str] = []

    # If camera_choreographer already ran, avoid double-cropping; otherwise keep lightweight fallback scale
    if effective_video_in != video_in:
        base_scale = f"scale={width}:{height}:flags=lanczos"
    elif zoom_beats:
        cond = "+".join(f"between(t,{float(zb['in_sec']):.2f},{float(zb['out_sec']):.2f})" for zb in zoom_beats)
        base_scale = (
            f"scale={width}:{height}:flags=lanczos,"
            f"crop=w='if({cond},trunc(iw/1.13/2)*2,iw)':h='if({cond},trunc(ih/1.13/2)*2,ih)':"
            f"x='(iw-ow)/2':y='(ih-oh)*0.36',"
            f"scale={width}:{height}:flags=lanczos"
        )
    elif jump_punch:
        base_scale = (
            f"scale={width}:{height}:flags=lanczos,"
            f"crop=w='if(lt(mod(t,6),3.0),iw,trunc(iw/1.10/2)*2)':h='if(lt(mod(t,6),3.0),ih,trunc(ih/1.10/2)*2)':"
            f"x='(iw-ow)/2':y='(ih-oh)*0.36',"
            f"scale={width}:{height}:flags=lanczos"
        )
    else:
        base_scale = f"scale={width}:{height}:flags=lanczos"

    base_chain = f"[0:v]{base_scale},fps={fps},{LOOK_FILTERS.get(look_id, LOOK_FILTERS['clean_natural'])}[base0]"
    filter_blocks.append(base_chain)
    cur_lbl = "[base0]"

    # 1. Character-Behind Rotoscope Depth Layering (Animated Browser Clips Between BG & MediaPipe Person Matte!)
    active_behind = [bb for bb in behind_beats if str(bb.get("id")) in motion_clip_map]
    if active_behind:
        matte_mp4 = work_dir / "subject_matte.mp4"
        generate_subject_mask_video(effective_video_in, matte_mp4, width=width, height=height, max_duration_sec=dur)
        filter_blocks.append(f"{cur_lbl}split=2[bg_src][fg_rgb]")
        bg_lbl = "[bg_src]"
        enable_all = "+".join(f"between(t,{float(b['in_sec']):.2f},{float(b['out_sec']):.2f})" for b in active_behind)

        for bi, bb in enumerate(active_behind):
            clip_p = motion_clip_map[str(bb["id"])]
            t0, t1 = float(bb["in_sec"]), float(bb["out_sec"])
            inputs.extend(["-i", str(clip_p)])
            g_idx = in_idx
            in_idx += 1
            nxt_bg = f"[bg_g{bi}]"
            filter_blocks.append(f"[{g_idx}:v]setpts=PTS-STARTPTS+{t0:.3f}/TB[bh_v{bi}]")
            filter_blocks.append(f"{bg_lbl}[bh_v{bi}]overlay=0:0:eof_action=pass:enable='between(t,{t0:.2f},{t1:.2f})'{nxt_bg}")
            bg_lbl = nxt_bg

        inputs.extend(["-i", str(matte_mp4)])
        m_idx = in_idx
        in_idx += 1
        filter_blocks.append(f"[{m_idx}:v]format=gray[fg_alpha]")
        filter_blocks.append("[fg_rgb]format=rgba[fg_rgba]")
        filter_blocks.append("[fg_rgba][fg_alpha]alphamerge[fg_keyed]")
        filter_blocks.append(f"{bg_lbl}[fg_keyed]overlay=0:0:enable='{enable_all}'[after_depth]")
        cur_lbl = "[after_depth]"

    # 2. Split Screen 50/50 Compositing (when explicit split_beats or B-roll exist)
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

    # 3. Animated Spring Editorial Cards + Full-Screen Polarity Cutaways + User B-Roll Overlays
    overlay_list = list(broll_cues or [])
    for cb in card_beats + cutaway_beats:
        bid = str(cb.get("id", ""))
        if bid in motion_clip_map:
            overlay_list.append({
                "path": str(motion_clip_map[bid]),
                "in_sec": cb["in_sec"],
                "out_sec": cb["out_sec"],
                "width": width,
                "x": 0,
                "y": 0,
                "is_video": True,
            })

    for oi, ov in enumerate(overlay_list):
        op = Path(ov.get("path", ""))
        if not op.exists():
            continue
        t0 = float(ov.get("in_sec", 0.0))
        t1 = float(ov.get("out_sec", min(dur, t0 + 2.4)))
        ow = int(ov.get("width", width))
        ox = int(ov.get("x", 0))
        oy = int(ov.get("y", 0))
        inputs.extend(["-i", str(op)])
        o_idx = in_idx
        in_idx += 1
        pts_shift = f"setpts=PTS-STARTPTS+{t0:.3f}/TB," if ov.get("is_video") or op.suffix.lower() in (".mp4", ".mov", ".webm") else ""
        scale_part = f"scale={ow}:-1" if ow != width else f"scale={width}:{height}"
        filter_blocks.append(f"[{o_idx}:v]{pts_shift}{scale_part}[ovsc{oi}]")
        filter_blocks.append(f"{cur_lbl}[ovsc{oi}]overlay=x={ox}:y={oy}:eof_action=pass:enable='between(t,{t0:.2f},{t1:.2f})'[after_ov{oi}]")
        cur_lbl = f"[after_ov{oi}]"

    # 4. Subtitle Strip + ASS Captions (automatically suppressed during full-screen polarity cutaways)
    if sub_geom["anim"] == "strip_banner_90" and active_spans:
        en_expr = "+".join(f"between(t,{max(0.0, s):.2f},{e:.2f})" for s, e in active_spans[:40])
        sy = sub_geom["strip_y_px"]
        sh = sub_geom["strip_height_px"]
        filter_blocks.append(f"{cur_lbl}drawbox=x=0:y={sy}:w={width}:h={sh}:color=white@0.90:t=fill:enable='{en_expr}'[with_strip]")
        cur_lbl = "[with_strip]"

    if ass_path:
        fdir = _resolve_fonts_dir()
        fonts_arg = f":fontsdir='{escape_ffmpeg_filter_path(fdir)}'" if fdir.exists() else ""
        filter_blocks.append(f"{cur_lbl}ass='{escape_ffmpeg_filter_path(ass_path)}'{fonts_arg},setsar=1[vout]")
    else:
        filter_blocks.append(f"{cur_lbl}setsar=1[vout]")

    if preview:
        v_enc, v_extra = "libx264", ["-preset", "veryfast", "-crf", "22"]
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
                music_volume=0.32,
                stems_dir=work_dir / "stems",
            )
        else:
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(visual_tmp), "-c", "copy", str(out_mp4)], check=True)
        if visual_tmp.exists():
            visual_tmp.unlink()

    qa_sheet = project_dir / "renders" / "qa_sheet.jpg"
    qa_sheet.parent.mkdir(parents=True, exist_ok=True)
    out_meta = probe_media(out_mp4)
    interval = max(0.4, out_meta["duration"] / 12.0) if out_meta["duration"] > 0 else 1.5
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(out_mp4), "-vf", f"fps=1/{interval:.3f},scale=320:-1,tile=4x3", "-frames:v", "1", "-update", "1", str(qa_sheet)],
        check=False,
    )
    loud = measure_loudness(out_mp4) if out_meta.get("audio_codec") else {}
    return {
        "status": "rendered",
        "preview": preview,
        "director_mode": director_mode,
        "motion_clips_rendered": len(motion_clip_map),
        "scene_probe": scene_probe,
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
    parser = argparse.ArgumentParser(description="EditBro Pro Director video, browser motion, polarity cutaway & behind-subject render pipeline")
    parser.add_argument("--input", required=True, help="Source video path")
    parser.add_argument("--words", help="Optional words.json path from transcribe.py or tts_free.py")
    parser.add_argument("--style", default="viral-talking-head-edits", help="Style ID or path")
    parser.add_argument("--project", required=True, help="EditBro project directory")
    parser.add_argument("--music", help="Optional background music track (auto-ducked)")
    parser.add_argument("--broll", help="Optional JSON array of B-roll/card overlay cues")
    parser.add_argument("--director", choices=["pro", "basic"], default="pro", help="Pro browser motion/cutaway/behind-subject vs minimal cut")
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
