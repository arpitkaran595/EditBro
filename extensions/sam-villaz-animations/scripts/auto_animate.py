"""sam-villaz-animations · one-shot automatic pipeline (what EditBro calls internally).

  python auto_animate.py <video> [--project DIR] [--subtitles on|off] [--hinglish] [--plan-only]

INPUT VIDEO -> transcription (faster-whisper, reuses EditBro venv / existing transcript) -> script analysis ->
animation selection -> parameter generation -> timeline planning -> validation (facts + timing) ->
HTML animation rendering (Puppeteer or EditBro's playwright-core) -> composition (FFmpeg) -> subtitles ->
final H.264 MP4 with the original audio -> QA (duration, audio, resolution, contact sheet).

Folders (EditBro project standard; created if missing):
  <project>/work/sam_villaz/     palabras.json/js, transcripcion.*, plan.json, selection_report.md, marca.json
  <project>/renders/sam_villaz/  temp layers, contact sheet, ultimo.json
  <project>/deliverables/        <video>_animated.mp4
<project> = --project, else the parent of a raw/ folder containing the video, else the current directory.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))


def log(msg: str, quiet: bool = False) -> None:
    if not quiet:
        print(msg, flush=True)


def venv_python() -> str:
    home = Path.home() / ".editbro" / "venv"
    for c in (home / "Scripts" / "python.exe", home / "bin" / "python"):
        if c.exists():
            return str(c)
    return sys.executable


def find_project(video: Path, explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    for parent in video.resolve().parents:
        if parent.name.lower() == "raw":
            return parent.parent
    return Path.cwd().resolve()


WEIGHT_WORDS = r"\b(thin|hairline|extralight|extra light|ultralight|light|regular|book|medium|semibold|semi bold|demibold|bold|extrabold|extra bold|black|heavy|italic)\b"


def extract_video_accent(video: Path, vdur: float) -> str | None:
    """Sample 3 frames from the user's video and pick a readable, vibrant accent colour (avoids generic red copy-paste)."""
    import colorsys

    ts = [max(0.2, vdur * f) for f in (0.15, 0.5, 0.8)] if vdur > 1 else [0.1]
    best_hex, best_score = None, 0.0
    for t in ts:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                            "-vf", "scale=32:56,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
        buf = r.stdout
        if len(buf) < 32 * 56 * 3:
            continue
        buckets: dict[int, list[tuple[int, int, int, float]]] = {}
        for i in range(0, len(buf), 3):
            R, G, B = buf[i], buf[i + 1], buf[i + 2]
            h, s, v = colorsys.rgb_to_hsv(R / 255.0, G / 255.0, B / 255.0)
            if s < 0.28 or v < 0.22 or v > 0.94:
                continue
            b = int(h * 18) % 18
            buckets.setdefault(b, []).append((R, G, B, s * v))
        for items in buckets.values():
            score = len(items) * (sum(x[3] for x in items) / len(items))
            if score > best_score:
                best_score = score
                # darken slightly if too light so it stays crisp on white cards
                R = int(sum(x[0] for x in items) / len(items))
                G = int(sum(x[1] for x in items) / len(items))
                B = int(sum(x[2] for x in items) / len(items))
                h, s, v = colorsys.rgb_to_hsv(R / 255.0, G / 255.0, B / 255.0)
                R, G, B = [int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, max(s, 0.65), min(max(v, 0.42), 0.72))]
                best_hex = f"#{R:02X}{G:02X}{B:02X}"
    return best_hex


def resolve_marca(project: Path, explicit: str | None, video: Path | None = None, vdur: float = 0.0, keep_original: bool = False) -> tuple[dict, str]:
    keys = ("color", "fuente", "archivo_fuente", "nombre", "foto")
    for c in [Path(explicit) if explicit else None, project / "marca.json", project / "brand" / "marca.json"]:
        if c and c.exists():
            data = json.loads(c.read_text(encoding="utf-8-sig"))
            base = c.resolve().parent
            for k in ("archivo_fuente", "foto"):  # make relative files absolute so they work from work/
                v = data.get(k)
                if v and not re.match(r"^[a-z]+:", v) and not Path(v).is_absolute():
                    for cand in (base / "animaciones" / v, base / v):
                        if cand.exists():
                            data[k] = str(cand.resolve())
                            break
            return {k: data[k] for k in keys if data.get(k)}, str(c)
    design = project / "brand" / "design.json"
    if design.exists():
        d = json.loads(design.read_text(encoding="utf-8-sig"))
        font = re.sub(WEIGHT_WORDS, "", (d.get("typography", {}) or {}).get("body_font", ""), flags=re.I).strip()
        m = {"color": (d.get("colors", {}) or {}).get("accent", ""), "fuente": font, "nombre": d.get("brand_name", "")}
        return {k: v for k, v in m.items() if v}, str(design)
    style = project / "work" / "style.json"
    if style.exists():
        s = json.loads(style.read_text(encoding="utf-8-sig"))
        cols = s.get("colors") or s.get("palette") or {}
        typ = s.get("typography") or s.get("fonts") or {}
        font = re.sub(WEIGHT_WORDS, "", str(typ.get("body_font") or typ.get("body") or typ.get("title_font") or ""), flags=re.I).strip()
        m = {"color": cols.get("accent") or cols.get("primary") or "", "fuente": font}
        m = {k: v for k, v in m.items() if v}
        if m:
            return m, str(style)
    data = json.loads((SKILL_ROOT / "config" / "marca.json").read_text(encoding="utf-8"))
    cfg = {k: data[k] for k in keys if data.get(k)}
    if cfg:
        return cfg, "skill config/marca.json"
    if not keep_original and video and video.exists():
        accent = extract_video_accent(video, vdur)
        if accent:
            return {"color": accent}, f"auto-matched from {video.name} palette"
    return {}, "original Banco Sam Villaz styling"


def run(cmd: list[str], quiet: bool) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", capture_output=quiet)


def ffprobe_json(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", str(path)], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {}


def contact_sheet(video: Path, times: list[float], out: Path) -> bool:
    if not times:
        return False
    sel = "+".join(f"between(t,{t:.3f},{t + 0.03:.3f})" for t in times)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf",
                        f"select='{sel}',scale=270:480,tile={min(len(times), 6)}x{(len(times) + 5) // 6}", "-frames:v", "1", "-fps_mode", "vfr", str(out)],
                       capture_output=True, text=True)
    return r.returncode == 0 and out.exists()


def main() -> int:
    ap = argparse.ArgumentParser(description="EditBro × Banco Sam Villaz automatic animation pipeline")
    ap.add_argument("video")
    ap.add_argument("--project")
    ap.add_argument("--subtitles", choices=["on", "off"], default="on")
    ap.add_argument("--hinglish", action="store_true", help="Roman-script Hinglish subtitles")
    ap.add_argument("--lang", default="auto")
    ap.add_argument("--model", default="small")
    ap.add_argument("--transcript", help="existing palabras.json or EditBro words.json (skips ASR)")
    ap.add_argument("--plan", help="use this (agent-edited) plan.json instead of auto selection")
    ap.add_argument("--plan-only", action="store_true", help="stop after plan + report (preview/approval gate)")
    ap.add_argument("--marca")
    ap.add_argument("--keep-original-style", action="store_true", help="keep default #FD0000 instead of auto-matching video palette")
    ap.add_argument("--max", type=int)
    ap.add_argument("--fit", choices=["crop", "pad"], default="crop")
    ap.add_argument("--out")
    ap.add_argument("--force-transcribe", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    q = args.json

    video = Path(args.video).resolve()
    if not video.exists():
        print(json.dumps({"status": "error", "error": f"video not found: {video}"}) if q else f"Error: video not found: {video}", file=sys.stderr if not q else sys.stdout)
        return 2
    for tool in ("ffmpeg", "ffprobe", "node"):
        if not shutil.which(tool):
            print(f"Error: '{tool}' not found on PATH. Run: python {SCRIPTS / 'setup.py'}", file=sys.stderr)
            return 3
    info = ffprobe_json(video)
    streams = info.get("streams", [])
    if not any(s.get("codec_type") == "video" for s in streams):
        print(f"Error: {video.name} has no readable video stream.", file=sys.stderr)
        return 2
    vdur = float(info.get("format", {}).get("duration", 0) or 0)
    src_audio = any(s.get("codec_type") == "audio" for s in streams)

    project = find_project(video, args.project)
    work = project / "work" / "sam_villaz"
    renders = project / "renders" / "sam_villaz"
    deliver = project / "deliverables"
    for d in (work, renders, deliver):
        d.mkdir(parents=True, exist_ok=True)

    # ---- brand (adapts to project brand / EditBro style.json / source video palette)
    marca, marca_src = resolve_marca(project, args.marca, video=video, vdur=vdur, keep_original=args.keep_original_style)
    marca_file = work / "marca.json"
    marca_file.write_text(json.dumps(marca, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"[1/6] Brand: {marca_src} -> {marca or 'original styling'}", q)

    # ---- transcription
    palabras = work / "palabras.json"
    py = venv_python()
    if args.transcript:
        src = Path(args.transcript)
        data = json.loads(src.read_text(encoding="utf-8"))
        if isinstance(data, list):
            shutil.copyfile(src, palabras)
            (work / "palabras.js").write_text("window.PALABRAS = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
        else:
            r = run([py, str(SCRIPTS / "transcribir.py"), "--from-editbro", str(src), "--out-dir", str(work)] + (["--hinglish"] if args.hinglish else []), q)
            if r.returncode != 0:
                print(f"Error converting transcript: {(r.stderr or '')[-400:]}", file=sys.stderr)
                return 4
        log(f"[2/6] Transcript: reused {src}", q)
    elif palabras.exists() and not args.force_transcribe and palabras.stat().st_mtime >= video.stat().st_mtime and (work / "transcripcion.json").exists() \
            and json.loads((work / "transcripcion.json").read_text(encoding="utf-8")).get("source") == str(video):
        log("[2/6] Transcript: cached (same video)", q)
    else:
        log(f"[2/6] Transcribing locally with faster-whisper ({args.model}, {args.lang}) …", q)
        cmd = [py, str(SCRIPTS / "transcribir.py"), str(video), "--out-dir", str(work), "--model", args.model, "--lang", args.lang]
        if args.hinglish:
            cmd.append("--hinglish")
        r = run(cmd, True)
        if r.returncode == 4:
            log("      No speech detected — nothing to animate or subtitle.", q)
            print(json.dumps({"status": "no_speech", "output": None}) if q else "No speech found; keeping the original video.")
            return 0
        if r.returncode != 0:
            print(f"Error: transcription failed: {(r.stderr or r.stdout)[-600:]}", file=sys.stderr)
            return 4
        meta = json.loads((work / "transcripcion.json").read_text(encoding="utf-8"))
        meta["source"] = str(video)
        (work / "transcripcion.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"      {meta.get('words')} words · language {meta.get('language')}", q)

    # ---- selection (or agent-provided plan)
    plan_path = work / "plan.json"
    if args.plan:
        shutil.copyfile(args.plan, plan_path)
        log(f"[3/6] Plan: using provided {args.plan}", q)
    else:
        cmd = [py, str(SCRIPTS / "select_animations.py"), "--palabras", str(palabras), "--video", str(video), "--out", str(plan_path),
               "--subtitles", args.subtitles, "--marca", str(marca_file), "--json"]
        if args.max is not None:
            cmd += ["--max", str(args.max)]
        if args.lang not in ("auto", "hinglish"):
            cmd += ["--lang", args.lang]
        r = run(cmd, True)
        if r.returncode != 0:
            print(f"Error: selection failed: {(r.stderr or r.stdout)[-600:]}", file=sys.stderr)
            return 5
        log(f"[3/6] Selection: {json.loads(r.stdout.strip().splitlines()[-1])['selected']}  (report: {work / 'selection_report.md'})", q)

    # ---- validation
    import sv_semantic as sem
    from validate_plan import validate
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("subtitulos") and not plan.get("palabras"):
        plan["palabras"] = str(work / "palabras.js")
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    words = sem.words_from_json(json.loads(palabras.read_text(encoding="utf-8")))
    errors, warns = validate(plan, plan_path.parent, words, vdur)
    log(f"[4/6] Validation: {'OK' if not errors else 'FAILED'}" + (f" ({len(warns)} warning(s))" if warns else ""), q)
    if errors:
        for e in errors:
            print("  ERROR:", e, file=sys.stderr)
        return 6
    n_anim = len(plan.get("animaciones", []))
    if args.plan_only:
        res = {"status": "plan_only", "plan": str(plan_path), "report": str(work / "selection_report.md"), "animations": n_anim, "warnings": warns}
        print(json.dumps(res, ensure_ascii=False) if q else f"Plan ready (not rendered): {plan_path}")
        return 0
    if n_anim == 0 and not plan.get("subtitulos"):
        res = {"status": "no_animation_needed", "output": None, "report": str(work / "selection_report.md")}
        print(json.dumps(res) if q else "No animation needed — original edit kept clean (see selection_report.md).")
        return 0

    # ---- render + compose
    out = Path(args.out).resolve() if args.out else deliver / f"{video.stem}_animated.mp4"
    if out.exists() and not args.out:
        v = 2
        while (deliver / f"{video.stem}_animated_v{v}.mp4").exists():
            v += 1
        out = deliver / f"{video.stem}_animated_v{v}.mp4"
    log(f"[5/6] Rendering {n_anim} animation(s){' + subtitles' if plan.get('subtitulos') else ''} and composing …", q)
    cmd = ["node", str(SCRIPTS / "componer.mjs"), str(video), str(plan_path), "--out", str(out), "--out-dir", str(renders),
           "--marca", str(marca_file), "--fit", args.fit, "--json"]
    r = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", capture_output=True)
    last = (r.stdout or "").strip().splitlines()[-1:] or ["{}"]
    try:
        comp = json.loads(last[0])
    except json.JSONDecodeError:
        comp = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
    if r.returncode != 0 or comp.get("status") != "ok":
        print(f"Error: composition failed: {comp.get('error') or (r.stderr or '')[-600:]}", file=sys.stderr)
        return 7

    # ---- Self-QA (duration, audio loudness, timing sync, visual presence, contact sheet)
    oinfo = ffprobe_json(out)
    ostreams = oinfo.get("streams", [])
    vstream = next((s for s in ostreams if s.get("codec_type") == "video"), {})
    odur = float(oinfo.get("format", {}).get("duration", 0) or 0)
    qa = {"duration_source": round(vdur, 3), "duration_output": round(odur, 3), "duration_ok": abs(odur - vdur) < 0.15,
          "audio_source": src_audio, "audio_output": any(s.get("codec_type") == "audio" for s in ostreams),
          "resolution": f"{vstream.get('width')}x{vstream.get('height')}", "fps": vstream.get("r_frame_rate")}
    qa["audio_ok"] = qa["audio_output"] == src_audio
    issues: list[str] = []
    if not qa["duration_ok"]:
        issues.append(f"duration mismatch: output {odur:.2f}s vs source {vdur:.2f}s")
    if not qa["audio_ok"]:
        issues.append("audio stream mismatch between source and output")
    if qa["resolution"] != "1080x1920":
        issues.append(f"unexpected resolution {qa['resolution']} (expected 1080x1920)")
    # timing sync self-check against spoken anchors
    timing_checks = []
    for a in plan.get("animaciones", []):
        meta = a.get("_meta") or {}
        name = meta.get("animation") or Path(a["archivo"]).stem
        spoken = meta.get("spoken_at")
        drift = round(abs(float(a["inicio"]) - float(spoken)), 3) if spoken is not None else None
        timing_checks.append({"animation": name, "inicio": a["inicio"], "spoken_at": spoken, "drift_s": drift})
        if drift is not None and drift > 1.25:
            issues.append(f"{name} @ {a['inicio']:.2f}s drifted {drift:.2f}s from spoken anchor ({spoken:.2f}s)")
    qa["timing_checks"] = timing_checks
    # audio loudness drift self-check (when source has audio)
    if src_audio and qa["audio_output"]:
        def _mean_vol(p: Path) -> float | None:
            vr = subprocess.run(["ffmpeg", "-v", "info", "-t", str(min(15.0, vdur or 15.0)), "-i", str(p),
                                 "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
            m = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", vr.stderr)
            return float(m.group(1)) if m else None
        v_src, v_out = _mean_vol(video), _mean_vol(out)
        if v_src is not None and v_out is not None and abs(v_src - v_out) > 2.5:
            issues.append(f"audio level drifted {v_src:.1f} dB -> {v_out:.1f} dB")
    qa["issues"] = issues
    qa["passed"] = len(issues) == 0
    peak = {"numero": 2.0, "perfil": 2.4, "orbita": 5.9, "ranking": 1.5, "comentario": 2.8}
    mids = []
    for a in plan.get("animaciones", []):
        name = a.get("_meta", {}).get("animation") or Path(a["archivo"]).stem
        mids.append(a["inicio"] + peak.get(name, 1.5))
    reg = sem.get_registry()
    if plan.get("subtitulos"):  # also sample subtitle-only moments between animations
        busy = [(a["inicio"], a["inicio"] + float(reg.get(a.get("_meta", {}).get("animation") or Path(a["archivo"]).stem, {}).get("duration", 3.0))) for a in plan.get("animaciones", [])]
        for w in words[::max(1, len(words) // 6)]:
            if not any(s - 0.3 <= w.s + 0.4 <= e + 0.3 for s, e in busy) and len(mids) < 12:
                mids.append(w.s + 0.4)
    mids = sorted(mids)
    sheet = renders / f"{out.stem}_contact_sheet.jpg"
    qa["contact_sheet"] = str(sheet) if contact_sheet(out, mids, sheet) else None
    (work / "qa.json").write_text(json.dumps(qa, indent=1), encoding="utf-8")
    log(f"[6/6] QA: {'PASSED' if qa['passed'] else str(len(issues)) + ' ISSUE(S)'} · duration {qa['duration_output']}s · audio {'kept' if qa['audio_ok'] else 'MISMATCH'} · {qa['resolution']}", q)
    for iss in issues:
        log(f"      QA issue: {iss}", q)
    res = {"status": "ok" if qa["passed"] else "qa_warning", "output": str(out), "plan": str(plan_path),
           "report": str(work / "selection_report.md"), "animations": [(a.get("_meta", {}).get("animation"), a["inicio"]) for a in plan.get("animaciones", [])],
           "subtitles": bool(plan.get("subtitulos")), "qa": qa, "render_seconds": comp.get("seconds")}
    print(json.dumps(res, ensure_ascii=False) if q else f"\nDONE -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
