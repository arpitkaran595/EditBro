"""sam-villaz-animations · automatic animation selection + timeline planning.

Reads palabras.json (word timestamps from transcribir.py), analyses the narration (sv_semantic.py) and writes a
plan.json that is 100% compatible with the original componer.mjs interface, plus selection_report.md/json that
explains every accepted AND rejected opportunity.

  python select_animations.py --palabras work/palabras.json --out work/plan.json [--video raw/clip.mp4]
  python select_animations.py --text "Our sales grew by 45%."          # dry run (synthetic timings)

Timing rules: every start time comes from real word timestamps; templates are never sped up; an animation that
does not fit (overlap, video end) is moved inside a small window around the spoken moment or skipped.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sv_semantic as sem  # noqa: E402

SKILL_ROOT = sem.SKILL_ROOT
PER_TYPE_MAX = {"numero": 3, "perfil": 1, "orbita": 2, "ranking": 2, "comentario": 1}
DEFAULT_CUSTOM_MAX = 2
THRESHOLD = 0.6
SUB_Y_DURING_RANKING = 1500
SUB_Y_DURING_COMENTARIO = 1180


def probe_duration(video: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:
        return None


def scene_cuts(video: Path, thresh: float = 0.35) -> list[float]:
    """Existing visual complexity: timestamps of hard cuts in the source (FFmpeg scene score)."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "info", "-i", str(video), "-vf",
                            f"scale=160:-2,select='gt(scene,{thresh})',showinfo", "-an", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=600)
        return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    except Exception:
        return []


def schedule(cands: list[sem.Candidate], video_dur: float, cuts: list[float], max_anims: int, min_gap: float,
             max_screen_ratio: float) -> tuple[list[dict], list[dict]]:
    reg = sem.get_registry()
    accepted: list[dict] = []
    rejected: list[dict] = []
    used_sentences: set[int] = set()
    counts: dict[str, int] = {}
    card_time = 0.0

    def rej(c: sem.Candidate, why: str):
        rejected.append({"animation": c.animation, "at": round(c.anchor, 2), "sentence": c.sentence.text,
                         "params": c.params, "score": c.score, "why": why})

    for c in sorted(cands, key=lambda x: (-x.score, x.anchor)):
        if c.rejected:
            rej(c, c.rejected)
            continue
        if c.score < THRESHOLD:
            rej(c, f"confidence {c.score} below {THRESHOLD}")
            continue
        if c.sentence.idx in used_sentences:
            rej(c, "sentence already has an animation")
            continue
        type_cap = PER_TYPE_MAX.get(c.animation, int(reg.get(c.animation, {}).get("max_per_video", DEFAULT_CUSTOM_MAX)))
        if counts.get(c.animation, 0) >= type_cap:
            rej(c, f"max {type_cap} x {c.animation} per video (keep it clean)")
            continue
        if len(accepted) >= max_anims:
            rej(c, f"animation budget reached ({max_anims} for {video_dur:.0f}s)")
            continue
        D = c.duration
        layer = reg.get(c.animation, {}).get("layer", "overlay_center")
        if layer == "fullscreen_card" and video_dur and card_time > 0 and (card_time + D) / video_dur > max_screen_ratio:
            rej(c, "too much full-screen card time; keep the speaker visible")
            continue
        # overlay templates over very busy footage (many hard cuts) are hard to read
        if layer.startswith("overlay") and cuts:
            n = sum(1 for t in cuts if c.preferred_start <= t <= c.preferred_start + D)
            if n / D > 0.8:
                c.score = round(c.score - 0.2, 3)
                c.reasons.append(f"busy footage ({n} cuts in {D}s) -> lower score")
                if c.score < THRESHOLD:
                    rej(c, "source footage too busy for a readable overlay")
                    continue
        # find a start inside [preferred - lead_max, preferred + lag_max] that fits
        best = None
        steps = [round(x * 0.05, 2) for x in range(0, int(max(c.lead_max, c.lag_max) / 0.05) + 1)]
        for d in steps:
            for start in (c.preferred_start + d, c.preferred_start - d):
                if start < 0 or start < c.preferred_start - c.lead_max or start > c.preferred_start + c.lag_max:
                    continue
                end = start + D
                if video_dur and end > video_dur + 1e-6:
                    continue
                if any(not (end + min_gap <= a["inicio"] or start >= a["fin"] + min_gap) for a in accepted):
                    continue
                best = start
                break
            if best is not None:
                break
        if best is None:
            why = "does not fit before the video ends" if video_dur and c.preferred_start + D > video_dur else "would overlap another animation"
            rej(c, why + f" (needs {D}s, never sped up)")
            continue
        accepted.append({"animation": c.animation, "inicio": round(best, 3), "fin": round(best + D, 3), "params": c.params,
                         "score": c.score, "reasons": c.reasons, "anchor": round(c.anchor, 3), "sentence": c.sentence.text})
        used_sentences.add(c.sentence.idx)
        counts[c.animation] = counts.get(c.animation, 0) + 1
        if layer == "fullscreen_card":
            card_time += D
    accepted.sort(key=lambda a: a["inicio"])
    return accepted, rejected


def apply_brand_params(acc: list[dict], marca: dict) -> None:
    for a in acc:
        if a["animation"] == "perfil":
            a["params"]["nombre"] = (marca.get("nombre") or "").strip()[:16] or ("Your Profile" if a["params"].get("idioma") == "en" else "Tu negocio")
        if a["animation"] == "comentario":
            if marca.get("nombre"):
                a["params"]["nombre"] = marca["nombre"]


def to_plan(acc: list[dict], subtitles: bool, palabras_js: str | None, fps: int) -> dict:
    reg = sem.get_registry()
    anims = []
    for a in acc:
        params = urlencode(a["params"], quote_via=quote, safe="")
        anims.append({"archivo": f"animaciones/{reg[a['animation']]['template']}", "params": params, "inicio": a["inicio"],
                      "_meta": {"animation": a["animation"], "end": a["fin"], "score": a["score"], "spoken_at": a["anchor"],
                                "sentence": a["sentence"], "reasons": a["reasons"], "params": a["params"]}})
    plan = {"animaciones": anims, "subtitulos": bool(subtitles)}
    if subtitles:
        # Avoid subtitle collisions with overlays:
        # - ranking draws title/subtitle at y≈1190-1300 -> move subtitles lower (y=1500)
        # - comentario sits at y≈1330-1530 -> move subtitles slightly higher (y=1180)
        mover = []
        for a in acc:
            if a["animation"] == "ranking":
                mover.append({"desde": round(max(0.0, a["inicio"] - 0.3), 3), "hasta": a["fin"], "y": SUB_Y_DURING_RANKING})
            elif a["animation"] == "comentario":
                mover.append({"desde": round(max(0.0, a["inicio"] - 0.3), 3), "hasta": a["fin"], "y": SUB_Y_DURING_COMENTARIO})
        if mover:
            plan["subtitulos"] = {"mover": mover}
    if subtitles and palabras_js:
        plan["palabras"] = palabras_js
    plan["fps"] = fps
    plan["_generated_by"] = "sam-villaz-animations/select_animations.py"
    return plan


def write_report(path: Path, acc: list[dict], rej: list[dict], meta: dict) -> None:
    lines = ["# Animation selection report", "",
             f"- Video duration: {meta.get('video_duration') or 'unknown'} s · sentences analysed: {meta['sentences']} · language: {meta['language']}",
             f"- Subtitles: {'on' if meta['subtitles'] else 'off'} · budget: {meta['max_animations']} animations", ""]
    if acc:
        lines += ["## Selected", "", "| Start | End | Animation | On screen | Spoken | Why |", "|---|---|---|---|---|---|"]
        for a in acc:
            shown = "; ".join(f"{k}={v}" for k, v in a["params"].items() if k not in ("idioma", "exacto") and str(v).strip())
            lines.append(f"| {a['inicio']:.2f} | {a['fin']:.2f} | {a['animation']} | {shown} | \"{a['sentence']}\" | {', '.join(a['reasons'])} |")
    else:
        lines += ["## Selected", "", "No animation is needed: the narration has no strong numeric, list, tool, audience or call-to-action moment. The original edit is kept clean."]
    if rej:
        lines += ["", "## Considered but skipped", "", "| At | Animation | Spoken | Reason |", "|---|---|---|---|"]
        for r in sorted(rej, key=lambda x: x["at"]):
            lines.append(f"| {r['at']:.2f} | {r['animation']} | \"{r['sentence']}\" | {r['why']} |")
    lines += ["", "> Agent review: you may rephrase on-screen text for clarity, but never change numbers, tools, list items or meaning; then run validate_plan.py."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Select Banco Sam Villaz animations from a word-timed transcript")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--palabras", help="palabras.json from transcribir.py (or EditBro words.json)")
    src.add_argument("--text", help="dry-run text with synthetic timings (tests only)")
    ap.add_argument("--out", default="plan.json")
    ap.add_argument("--report", help="selection_report.md path (default next to --out)")
    ap.add_argument("--video", help="source video (duration + scene-cut complexity)")
    ap.add_argument("--duration", type=float, help="video duration if no --video")
    ap.add_argument("--subtitles", choices=["on", "off"], default="on")
    ap.add_argument("--palabras-js", help="path written into plan for subtitles (default: palabras.js next to palabras.json)")
    ap.add_argument("--max", type=int, help="max animations (default ~1 per 7 s)")
    ap.add_argument("--min-gap", type=float, default=1.0)
    ap.add_argument("--max-card-ratio", type=float, default=0.45)
    ap.add_argument("--lang", help="force language (en|hi|hinglish|es)")
    ap.add_argument("--marca", help="marca.json (nombre for perfil/comentario)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--json", action="store_true", help="print machine-readable summary")
    args = ap.parse_args()

    if args.text:
        words = sem.words_from_text(args.text)
    else:
        p = Path(args.palabras)
        if not p.exists():
            print(f"Error: transcript not found: {p} (run transcribir.py first)", file=sys.stderr)
            return 2
        words = sem.words_from_json(json.loads(p.read_text(encoding="utf-8")))
    if not words:
        print("Error: transcript has no words — nothing to analyse.", file=sys.stderr)
        return 3
    bad = [w for w in words if w.e < w.s or w.s < 0]
    non_mono = sum(1 for a, b in zip(words, words[1:]) if b.s + 0.05 < a.s)
    if bad or non_mono > max(2, len(words) // 50):
        print(f"Error: invalid word timestamps ({len(bad)} negative/inverted, {non_mono} out of order). Re-run transcribir.py.", file=sys.stderr)
        return 4

    video = Path(args.video) if args.video else None
    if video and not video.exists():
        print(f"Error: video not found: {video}", file=sys.stderr)
        return 2
    vdur = args.duration or (probe_duration(video) if video else None) or (words[-1].e + 0.5)
    if words[-1].s > vdur + 0.5:
        print(f"Error: transcript ({words[-1].e:.1f}s) is longer than the video ({vdur:.1f}s) — wrong transcript for this video?", file=sys.stderr)
        return 4
    cuts = scene_cuts(video) if video else []
    sentences = sem.segment_sentences(words)
    lang = args.lang or sem.detect_language(" ".join(w.w for w in words))
    cands = sem.analyze(sentences, args.lang)
    max_anims = args.max if args.max is not None else max(1, round(vdur / 7.0))
    acc, rej = schedule(cands, vdur, cuts, max_anims, args.min_gap, args.max_card_ratio)

    marca = {}
    if args.marca and Path(args.marca).exists():
        marca = json.loads(Path(args.marca).read_text(encoding="utf-8"))
    apply_brand_params(acc, marca)

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    pjs = args.palabras_js
    if args.subtitles == "on" and not pjs and args.palabras:
        cand = Path(args.palabras).resolve().with_name("palabras.js")
        pjs = str(cand) if cand.exists() else None
    plan = to_plan(acc, args.subtitles == "on" and bool(pjs or args.text), pjs, args.fps)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    report = Path(args.report) if args.report else out.with_name("selection_report.md")
    meta = {"video_duration": round(vdur, 2), "sentences": len(sentences), "language": lang, "subtitles": plan["subtitulos"],
            "max_animations": max_anims, "scene_cuts": len(cuts)}
    write_report(report, acc, rej, meta)
    report.with_suffix(".json").write_text(json.dumps({"meta": meta, "selected": acc, "skipped": rej}, ensure_ascii=False, indent=1), encoding="utf-8")
    summary = {"status": "ok", "plan": str(out), "report": str(report), "selected": [(a["animation"], a["inicio"]) for a in acc],
               "skipped": len(rej), "language": lang}
    print(json.dumps(summary, ensure_ascii=False) if args.json else
          f"{len(acc)} animation(s) selected -> {out}\n" + "\n".join(f"  {a['inicio']:6.2f}s  {a['animation']:<10} {a['params']}" for a in acc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
