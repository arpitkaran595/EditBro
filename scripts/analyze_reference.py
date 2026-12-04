"""Deep local video analyzer: extracts scene cadence variance, luma/saturation color look, palette & contact sheet."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (
    USER_STYLES_DIR,
    find_ffmpeg_pair,
    get_venv_python,
    measure_loudness,
    probe_media,
)


def find_rea_video_cli() -> str | None:
    """Locate installed rea-video CLI from PATH or isolated EditBro rea-video venv."""
    on_path = shutil.which("rea-video") or shutil.which("rea-video.cmd")
    if on_path:
        return on_path
    for cand in (
        Path.home() / ".editbro" / "rea-video-venv" / "Scripts" / "rea-video.exe",
        Path.home() / ".editbro" / "rea-video-venv" / "bin" / "rea-video",
        Path.home() / ".editbro" / "bin" / "rea-video.cmd",
    ):
        if cand.exists():
            return str(cand)
    return None


def detect_scene_cuts(video: Path, threshold: float = 0.30) -> list[float]:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return []
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
        text=True,
        capture_output=True,
    )
    return [round(float(m), 3) for m in re.findall(r"pts_time:(\d+(?:\.\d+)?)", proc.stderr or "")]


def measure_visual_stats(video: Path) -> dict:
    """Measure average luminance, saturation, and infer the closest built-in EditBro color look."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return {"avg_luma": None, "avg_saturation": None, "inferred_look_id": "clean_natural"}
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video), "-vf", "fps=1,signalstats,metadata=mode=print:file=-", "-f", "null", "-"],
        text=True,
        capture_output=True,
    )
    txt = proc.stdout + "\n" + (proc.stderr or "")
    yavgs = [float(m) for m in re.findall(r"lavfi\.signalstats\.YAVG=(\d+(?:\.\d+)?)", txt)]
    satavgs = [float(m) for m in re.findall(r"lavfi\.signalstats\.SATAVG=(\d+(?:\.\d+)?)", txt)]

    avg_y = round(statistics.mean(yavgs), 1) if yavgs else 120.0
    avg_s = round(statistics.mean(satavgs), 1) if satavgs else 40.0

    if avg_s < 12.0:
        look = "noir_dramatic"
    elif avg_y > 175.0:
        look = "high_key_bright"
    elif avg_s < 28.0 and avg_y > 110.0:
        look = "vox_archival"
    elif avg_s > 68.0:
        look = "hormozi_punch"
    elif avg_y < 85.0:
        look = "teal_orange_cinema"
    else:
        look = "warm_tungsten" if avg_y > 125.0 else "clean_natural"

    return {"avg_luma": avg_y, "avg_saturation": avg_s, "inferred_look_id": look}


def build_contact_sheet(video: Path, out_jpg: Path, duration: float) -> Path | None:
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return None
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    interval = max(0.5, duration / 8.0) if duration > 0 else 2.0
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error", "-i", str(video),
            "-vf", f"fps=1/{interval:.3f},scale=360:-1,tile=4x2",
            "-frames:v", "1", "-update", "1", str(out_jpg),
        ],
        check=False,
    )
    return out_jpg if out_jpg.exists() else None


def extract_palette_hexes(contact_sheet: Path | None) -> list[str]:
    if not contact_sheet or not contact_sheet.exists():
        return ["#121214", "#1E293B", "#FACC15"]
    py = get_venv_python() or sys.executable
    code = (
        "from PIL import Image; import json; "
        f"im = Image.open(r'{contact_sheet}').convert('RGB').resize((96, 96)).quantize(colors=6).convert('RGB'); "
        "cols = sorted(im.getcolors(10000), reverse=True); "
        "print(json.dumps(['#%02X%02X%02X' % c[1] for c in cols[:5]]))"
    )
    try:
        out = subprocess.check_output([str(py), "-c", code], text=True, stderr=subprocess.DEVNULL).strip()
        return json.loads(out)
    except Exception:
        return ["#121214", "#1E293B", "#FACC15"]


def _write_video_md(report: dict, out_md: Path) -> Path:
    """Write 7-layer video recipe (VIDEO.md) separating cloneable structure/pacing from raw pixels."""
    cad = report.get("cut_cadence", {})
    vis = report.get("visual_metrics", {})
    loud = report.get("loudness", {})
    med = report.get("media", {})
    pal = ", ".join(report.get("sampled_palette_hexes", []))
    lines = [
        f"# VIDEO.md — 7-Layer Breakdown (`{report.get('source_filename')}`)",
        "",
        "> Ethical Recipe Rule: Reuse story structure, cut timing, color tokens & audio dynamics — swap topic, footage & art style.",
        "",
        "| Layer | Extracted Telemetry & Recipe Note |",
        "| :--- | :--- |",
        f"| **1. Audio** | `{loud.get('integrated_lufs') or 'n/a'} LUFS` · Peak `{loud.get('true_peak_dbtp') or 'n/a'} dBTP` |",
        f"| **2. Cuts** | `{report.get('scene_cuts_count')}` cuts (`{cad.get('cuts_per_minute')} cuts/min`, median `{cad.get('median_cut_sec')}s`) |",
        f"| **3. Footage** | `{med.get('width')}x{med.get('height')}` @ `{med.get('fps')} fps` · Duration `{med.get('duration')}s` |",
        f"| **4. Color** | Look `{vis.get('inferred_look_id')}` (Luma `{vis.get('avg_luma')}`, Sat `{vis.get('avg_saturation')}`) · Palette: `{pal}` |",
        "| **5. Text** | Aspect-matched typography + contrast pill/banner captions |",
        f"| **6. Motion** | Pacing profile `{cad.get('pacing_profile')}` · First-10s hook cuts `{cad.get('cuts_first_10s')}` |",
        "| **7. Story (Hidden Layer)** | Map 0-10s hook -> tension -> mechanism/evidence -> resolution & CTA cleanly in storyboard |",
    ]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_md


def analyze(
    video: Path,
    out_dir: Path,
    save_style: str | None = None,
    summary_only: bool = False,
    use_rea_video: bool = False,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = probe_media(video)
    loud = measure_loudness(video)
    cuts = detect_scene_cuts(video)
    vis = measure_visual_stats(video)
    sheet = build_contact_sheet(video, out_dir / "contact_sheet.jpg", meta["duration"])
    palette = extract_palette_hexes(sheet)

    dur = max(meta["duration"], 0.1)
    boundaries = [0.0] + [c for c in cuts if 0.05 < c < dur - 0.05] + [dur]
    shot_lengths = [round(boundaries[i + 1] - boundaries[i], 2) for i in range(len(boundaries) - 1)]
    avg_cut = round(statistics.mean(shot_lengths), 2) if shot_lengths else round(dur, 2)
    med_cut = round(statistics.median(shot_lengths), 2) if shot_lengths else avg_cut
    min_cut = round(min(shot_lengths), 2) if shot_lengths else avg_cut
    max_cut = round(max(shot_lengths), 2) if shot_lengths else avg_cut
    hook_cuts = len([c for c in cuts if c <= 3.0])
    hook_cuts_10s = len([c for c in cuts if c <= 10.0])
    cuts_per_min = round((len(cuts) / dur) * 60.0, 2)
    pacing_profile = (
        "Hyper-Fast Short-Form" if med_cut < 1.8 else
        "Tight Creator Pacing" if med_cut < 3.2 else
        "Documentary / Explainer" if med_cut < 6.0 else
        "Slow / Talking-Head Hold"
    )

    aspect = "9:16" if meta["height"] > meta["width"] else ("1:1" if meta["width"] == meta["height"] else "16:9")

    report = {
        "source_filename": video.name,
        "media": meta,
        "aspect_ratio": aspect,
        "loudness": loud,
        "scene_cuts_count": len(cuts),
        "scene_cut_timestamps": cuts[:40],
        "avg_cut_interval_sec": avg_cut,
        "cut_cadence": {
            "min_cut_sec": min_cut,
            "median_cut_sec": med_cut,
            "max_cut_sec": max_cut,
            "cuts_first_3s": hook_cuts,
            "cuts_first_10s": hook_cuts_10s,
            "cuts_per_minute": cuts_per_min,
            "pacing_profile": pacing_profile,
        },
        "visual_metrics": vis,
        "sampled_palette_hexes": palette,
        "contact_sheet": str(sheet) if sheet else None,
    }
    (out_dir / "analysis.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    video_md = _write_video_md(report, out_dir / "VIDEO.md")
    report["video_md"] = str(video_md)

    rea_cli = find_rea_video_cli()
    report["rea_video_cli"] = rea_cli
    if use_rea_video and rea_cli:
        rea_out = out_dir / "rea_video_full"
        proc = subprocess.run([rea_cli, "decompose", str(video), "-o", str(rea_out), "--no-asr"], capture_output=True, text=True, check=False)
        report["rea_video_decompose_rc"] = proc.returncode
        if (rea_out / "VIDEO.md").exists():
            report["rea_video_md"] = str(rea_out / "VIDEO.md")

    if save_style and not summary_only:
        slug = re.sub(r"[^a-z0-9\-]+", "-", save_style.lower()).strip("-") or "custom-style"
        dest = USER_STYLES_DIR / slug
        dest.mkdir(parents=True, exist_ok=True)
        inferred_look = vis.get("inferred_look_id", "clean_natural")
        bg_hex = palette[0] if len(palette) > 0 else "#0B0D12"
        # Derive contrast text ink from extracted background luminance
        bh = bg_hex.lstrip("#")
        bg_lum = (0.2126 * int(bh[0:2], 16) + 0.7152 * int(bh[2:4], 16) + 0.0722 * int(bh[4:6], 16)) if len(bh) == 6 else 20.0
        txt_hex = "#1F1B16" if bg_lum > 145.0 else "#F8FAFC"

        style_obj = {
            "id": slug,
            "name": f"Cloned Style — {slug}",
            "category": "cloned_reference",
            "aspect_ratios": [aspect],
            "fps": round(meta["fps"]) or 30,
            "engine_preference": ["ffmpeg", "html_playwright", "remotion"],
            "pacing": {
                "hook_window_sec": 3.0,
                "hook_cuts": hook_cuts,
                "avg_cut_interval_sec": avg_cut,
                "median_cut_interval_sec": med_cut,
                "max_hold_sec": min(4.5, max(1.4, max_cut)),
                "pattern_interrupt_every_sec": max(1.2, med_cut),
            },
            "palette": {
                "background": bg_hex,
                "surface": palette[1] if len(palette) > 1 else "#1E293B",
                "text": txt_hex,
                "accent": palette[2] if len(palette) > 2 else "#FACC15",
                "accent_2": palette[3] if len(palette) > 3 else "#38BDF8",
            },
            "typography": {
                "title_font": "Playfair Display" if inferred_look in ("vox_archival", "warm_tungsten") else "Montserrat Black",
                "body_font": "Inter SemiBold",
                "accent_serif": "Playfair Display Italic",
                "mono_font": "JetBrains Mono",
            },
            "captions": {
                "preset": "editorial_serif" if inferred_look == "vox_archival" else ("hormozi_pop" if aspect == "9:16" else "cinema_sub"),
                "font_size_px": 58 if aspect == "9:16" else 42,
                "position": "bottom_safe",
                "max_words_per_line": 3 if aspect == "9:16" else 7,
                "all_caps_keywords": aspect == "9:16",
            },
            "color_grade": {"look_id": inferred_look, "film_grain_pct": 0.0},
            "motion": {"curve": "cubic-bezier(0.22, 1, 0.36, 1)", "zoom_punch": 1.10 if med_cut < 3.0 else 1.04},
            "audio": {
                "target_lufs": loud["integrated_lufs"] or (-14.5 if aspect == "9:16" else -16.0),
                "true_peak_dbtp": -1.5,
                "music_duck_db": -18.0,
            },
        }
        (dest / "style.json").write_text(json.dumps(style_obj, indent=2), encoding="utf-8")
        (dest / "STYLE.md").write_text(
            f"# {style_obj['name']}\n\n"
            f"- Extracted locally from `{video.name}` (metadata & visual grammar only; zero source media stored).\n"
            f"- Aspect: `{aspect}` @ `{style_obj['fps']} fps` | Cut cadence: median `{med_cut}s` (min `{min_cut}s`, max `{max_cut}s`, `{hook_cuts}` hook cuts in first 3s).\n"
            f"- Inferred color look: `{inferred_look}` (avg luma `{vis['avg_luma']}`, avg sat `{vis['avg_saturation']}`).\n"
            f"- Target loudness: `{style_obj['audio']['target_lufs']} LUFS`.\n",
            encoding="utf-8",
        )
        report["saved_style_dir"] = str(dest)

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze a local video clip and extract cadence, color look & style DNA")
    parser.add_argument("video", help="Path to local video file")
    parser.add_argument("--out-dir", required=True, help="Output folder for contact sheet and analysis.json")
    parser.add_argument("--save-style", help="Optional slug to save extracted style.json into ~/.editbro/styles/")
    parser.add_argument("--summary-only", action="store_true", help="Only inspect media and build contact sheet")
    parser.add_argument("--use-rea-video", action="store_true", help="Invoke installed rea-video CLI for deep 7-layer shot decomposition")
    args = parser.parse_args()

    res = analyze(Path(args.video).resolve(), Path(args.out_dir).resolve(), args.save_style, args.summary_only, args.use_rea_video)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
