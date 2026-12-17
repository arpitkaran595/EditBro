"""sam-villaz-animations · validate a plan.json before rendering.

Checks structure, registry parameters, limits, timing (inside the video, no overlaps), template files, and —
when the transcript is given — that every number, tool, list item and comment text shown on screen was
actually spoken (anti-hallucination). Exit code 0 = OK, 1 = errors.

  python validate_plan.py work/plan.json --palabras work/palabras.json --video raw/clip.mp4
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sv_semantic as sem  # noqa: E402

ANIM_DIR = sem.SKILL_ROOT / "assets" / "animations"


def _registry_and_map():
    reg = sem.get_registry()
    by_tpl = {}
    for k, v in reg.items():
        if isinstance(v, dict) and "template" in v:
            by_tpl[v["template"]] = k
            by_tpl[Path(v["template"]).name] = k
    return reg, by_tpl


def probe_duration(video: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:
        return None


def resolve_template(archivo: str, plan_dir: Path) -> Path | None:
    rel = re.sub(r"^animaciones[\\/]", "", archivo, flags=re.I)
    name = Path(archivo).name
    for c in (plan_dir / archivo, Path.cwd() / archivo, ANIM_DIR / rel, ANIM_DIR / name,
              ANIM_DIR / "motion-graphics" / name, ANIM_DIR / "talking-head" / name):
        if c.exists():
            return c
    return None


def spoken_norm(words) -> str:
    return " " + " ".join(sem.norm_token(w.w) for w in words) + " "


def validate(plan: dict, plan_dir: Path, words=None, video_dur: float | None = None) -> tuple[list[str], list[str]]:
    REG, BY_TEMPLATE = _registry_and_map()
    errors, warns = [], []
    if not isinstance(plan, dict) or not isinstance(plan.get("animaciones", []), list):
        return ["plan must be an object with an 'animaciones' list"], warns
    spans = []
    for k, a in enumerate(plan.get("animaciones", [])):
        tag = f"animaciones[{k}]"
        archivo = a.get("archivo", "")
        name = BY_TEMPLATE.get(Path(archivo).name)
        if not name:
            errors.append(f"{tag}: unknown template '{archivo}'")
            continue
        if name == "subtitulos":
            warns.append(f"{tag}: subtitles belong in 'subtitulos': true, not as an animation layer")
        spec = REG[name]
        if not resolve_template(archivo, plan_dir):
            errors.append(f"{tag}: template file not found ({archivo})")
        try:
            ini = float(a.get("inicio", 0))
        except (TypeError, ValueError):
            errors.append(f"{tag}: inicio is not a number")
            continue
        if ini < 0:
            errors.append(f"{tag}: inicio {ini} is negative")
        params = dict(parse_qsl(a.get("params", ""), keep_blank_values=True))
        allowed = set(spec["parameters"]) | set(spec.get("adapted_parameters", [])) | {"paleta"}
        for p in params:
            if p not in allowed:
                warns.append(f"{tag} ({name}): unknown parameter '{p}' (ignored by the template)")
        for p in spec.get("required", []):
            if not params.get(p, "").strip():
                errors.append(f"{tag} ({name}): required parameter '{p}' is missing/empty (template would show its Spanish default)")
        for p in spec["parameters"]:
            if p in params and params[p] == "" and p not in ("archivo_fuente", "foto", "fuente"):
                errors.append(f"{tag} ({name}): '{p}' is an empty string -> template falls back to its default text; use ' ' for an intentionally blank line")
        lim = spec.get("limits", {})
        if name == "numero" and params.get("numero"):
            if sem.numero_width(params["numero"]) > lim["numero_glyph_width_max"]:
                errors.append(f"{tag}: numero '{params['numero']}' is too wide for the 1080 px canvas")
        if name == "perfil" and params.get("seguidores"):
            s = params["seguidores"]
            if not s.isdigit() or not (lim["seguidores_min_k"] <= int(s) <= lim["seguidores_max_k"]):
                errors.append(f"{tag}: seguidores must be an integer number of thousands 1..999 (got '{s}')")
        if name in ("orbita", "ranking"):
            key = "frases" if name == "orbita" else "logos"
            items = [x for x in params.get(key, "").split("|") if x.strip()]
            if len(items) > spec["max_items"]:
                errors.append(f"{tag}: {len(items)} {key} > max {spec['max_items']}")
            if len(items) < spec.get("min_items", 1):
                errors.append(f"{tag}: needs at least {spec.get('min_items')} {key}")
            if name == "ranking":
                bad = [x for x in items if x not in spec["supported_logos"]]
                if bad:
                    errors.append(f"{tag}: unsupported logos {bad} (supported: {spec['supported_logos']})")
            if name == "orbita":
                long_ = [x for x in items if len(x) > lim["item_chars"]]
                if long_:
                    warns.append(f"{tag}: long orbit items may overflow: {long_}")
        for field, maxc in (("linea1", lim.get("linea1_chars")), ("linea2", lim.get("linea2_chars")), ("texto", lim.get("texto_chars", 0) + 2 if name == "comentario" else None),
                            ("titulo", lim.get("titulo_chars")), ("subtitulo", lim.get("subtitulo_chars"))):
            if maxc and len(params.get(field, "")) > maxc:
                warns.append(f"{tag} ({name}): '{field}' has {len(params[field])} chars (> {maxc}); may clip")
        dur = float(spec["duration"])
        if video_dur:
            if ini >= video_dur:
                errors.append(f"{tag}: starts at {ini:.2f}s after the video ends ({video_dur:.2f}s)")
            elif ini + dur > video_dur + 0.05:
                errors.append(f"{tag}: needs {dur}s but only {video_dur - ini:.2f}s remain (would be cut; templates are never sped up)")
        spans.append((ini, ini + dur, tag, name, params))
        # ---- fact check against transcript
        if words:
            spoken = spoken_norm(words)
            near = [w for w in words if ini - 4 <= w.s <= ini + dur + 1]
            near_txt = spoken_norm(near)
            if name == "numero":
                digits = re.sub(r"[^\d.]", "", params.get("numero", ""))
                if digits and not re.search(rf"(?<![\d.]){re.escape(digits)}(?![\d])", near_txt.replace(",", "")):
                    errors.append(f"{tag}: number '{params.get('numero')}' was not spoken near {ini:.2f}s (never invent numbers)")
            if name == "perfil":
                s = params.get("seguidores", "")
                found = False
                for sn in sem.segment_sentences(near):
                    for n in sem.find_numbers(sn):
                        if n["value"] * n["scale"] == int(s or 0) * 1000:
                            found = True
                if not found:
                    errors.append(f"{tag}: '{s}k followers' does not match a spoken follower count near {ini:.2f}s")
            if name == "ranking":
                for logo in [x for x in params.get("logos", "").split("|") if x]:
                    if not any(f" {al} " in spoken for al in sem.AI_TOOLS.get(logo, [logo])):
                        errors.append(f"{tag}: logo '{logo}' is never mentioned in the narration")
            if name == "orbita":
                for it in [x for x in params.get("frases", "").split("|") if x]:
                    toks = [sem.norm_token(t) for t in it.split()]
                    if not all(f" {t} " in near_txt for t in toks if t):
                        errors.append(f"{tag}: orbit item '{it}' was not spoken near {ini:.2f}s")
            if name == "comentario":
                toks = [sem.norm_token(t) for t in params.get("texto", "").split()]
                toks = [t for t in toks if t and t not in {"your", "you", "?"}]
                miss = [t for t in toks if f" {t} " not in near_txt]
                if toks and len(miss) > max(1, len(toks) // 3):
                    warns.append(f"{tag}: comment text words not spoken nearby: {miss}")
    spans.sort()
    for (a0, a1, ta, na, _), (b0, b1, tb, nb, _) in zip(spans, spans[1:]):
        if b0 < a1 - 1e-6:
            errors.append(f"{tb} ({nb} @ {b0:.2f}s) overlaps {ta} ({na} until {a1:.2f}s)")
    if plan.get("subtitulos"):
        ref = plan.get("palabras") or "palabras.js"
        cands = [Path(ref), plan_dir / ref, plan_dir / Path(ref).name]
        if not any(c.exists() for c in cands):
            errors.append(f"subtitulos=true but word timings '{ref}' not found (run transcribir.py)")
    return errors, warns


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate a Banco Sam Villaz plan.json")
    ap.add_argument("plan")
    ap.add_argument("--palabras", help="palabras.json for the fact check")
    ap.add_argument("--video", help="source video (duration check)")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    p = Path(args.plan)
    if not p.exists():
        print(f"Error: plan not found: {p}", file=sys.stderr)
        return 1
    try:
        plan = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"Error: plan.json is not valid JSON: {e}", file=sys.stderr)
        return 1
    words = sem.words_from_json(json.loads(Path(args.palabras).read_text(encoding="utf-8"))) if args.palabras else None
    vdur = args.duration or (probe_duration(Path(args.video)) if args.video else None)
    errors, warns = validate(plan, p.resolve().parent, words, vdur)
    res = {"status": "ok" if not errors else "error", "errors": errors, "warnings": warns, "animations": len(plan.get("animaciones", []))}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(("PLAN OK" if not errors else "PLAN INVALID") + f" · {res['animations']} animation(s)")
        for e in errors:
            print("  ERROR:", e)
        for w in warns:
            print("  warn :", w)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
