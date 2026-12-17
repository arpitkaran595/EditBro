"""sam-villaz-animations · Permanent Animation Library Manager.

Manages both the 6 built-in Banco Sam Villaz animations and any newly learned animations in one unified
registry (config/animations.json). Never creates a disconnected second library.

Commands:
  python library_manager.py list [--json]
  python library_manager.py validate <template.html> [--test-params "..."] [--expect-alpha] [--render-check]
  python library_manager.py register --id <id> --html <file.html> --name <name> --category <cat>
                            --duration <sec> --layer <layer> --params p1,p2 [--required p1]
                            [--keywords k1,k2] [--triggers t1,t2] [--contexts c1,c2]
                            [--defaults '{"texto":"..."}'] [--test-params "..."] [--render-check]
  python library_manager.py enable <id>
  python library_manager.py disable <id>
  python library_manager.py set-priority <id> <float>
  python library_manager.py update <id> --html <new_file.html> [--meta-json '{"..."}'] [--render-check]
  python library_manager.py delete <id> --confirm
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS.parent
REG_PATH = SKILL_ROOT / "config" / "animations.json"
ANIM_DIR = SKILL_ROOT / "assets" / "animations"
DRAFTS_DIR = ANIM_DIR / "drafts"
ARCHIVE_DIR = ANIM_DIR / "archive"
BUILTIN_IDS = {"numero", "perfil", "orbita", "ranking", "comentario", "subtitulos"}
RESERVED_KEYS = {"_comment", "canvas"}


def load_registry() -> dict:
    return json.loads(REG_PATH.read_text(encoding="utf-8"))


def save_registry(reg: dict) -> None:
    REG_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def anim_entries(reg: dict) -> dict[str, dict]:
    return {k: v for k, v in reg.items() if k not in RESERVED_KEYS and isinstance(v, dict) and "template" in v}


def run_qc(html_path: Path, test_params: str = "", expect_alpha: bool = False, render_check: bool = False) -> dict:
    cmd = ["node", str(SCRIPTS / "dev" / "qc_template.mjs"), str(html_path.resolve())]
    if test_params:
        cmd += ["--test-params", test_params]
    if expect_alpha:
        cmd.append("--expect-alpha")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        res = json.loads(r.stdout.strip())
    except Exception:
        res = {"status": "error", "passed": False, "issues": [(r.stderr or r.stdout or "qc_template failed")[-400:]]}
    if res.get("passed") and render_check:
        tmp_out = SKILL_ROOT / "tests" / "_out" / "_qc_render"
        tmp_out.mkdir(parents=True, exist_ok=True)
        rr = subprocess.run(
            ["node", str(SCRIPTS / "render.mjs"), str(html_path.resolve()), test_params,
             "--out-dir", str(tmp_out), "--name", f"qc_{html_path.stem}", "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if rr.returncode != 0:
            res["passed"] = False
            res["status"] = "failed"
            res.setdefault("issues", []).append(f"render.mjs failed: {(rr.stderr or rr.stdout)[-300:]}")
        else:
            res.setdefault("checks", {})["render_smoke"] = json.loads(rr.stdout.strip().splitlines()[-1])
        shutil.rmtree(tmp_out, ignore_errors=True)
    return res


def cmd_list(args) -> int:
    reg = load_registry()
    entries = anim_entries(reg)
    rows = []
    for aid, spec in entries.items():
        rows.append({
            "id": aid,
            "name": spec.get("name", aid),
            "template": spec.get("template"),
            "duration": spec.get("duration"),
            "category": spec.get("category", "builtin"),
            "layer": spec.get("layer", "overlay"),
            "enabled": spec.get("enabled", True),
            "draft": spec.get("draft", False),
            "priority": spec.get("priority", 1.0),
            "source": spec.get("source", "banco-sam-villaz" if aid in BUILTIN_IDS else "learned-reference"),
            "parameters": spec.get("parameters", []),
        })
    if args.json:
        print(json.dumps({"count": len(rows), "animations": rows}, ensure_ascii=False, indent=2))
    else:
        print(f"EditBro Animation Library ({len(rows)} animations)\n")
        print(f"{'ID':<24} {'STATUS':<10} {'PRIO':<5} {'DUR':<7} {'CATEGORY':<14} {'SOURCE':<18} NAME")
        print("-" * 100)
        for r in rows:
            st = "DRAFT" if r["draft"] else ("ENABLED" if r["enabled"] else "DISABLED")
            dur = f"{r['duration']}s" if isinstance(r["duration"], (int, float)) else "dyn"
            print(f"{r['id']:<24} {st:<10} {r['priority']:<5.1f} {dur:<7} {r['category']:<14} {r['source']:<18} {r['name']}")
    return 0


def cmd_validate(args) -> int:
    p = Path(args.html)
    if not p.exists():
        print(f"Error: template not found: {p}", file=sys.stderr)
        return 2
    res = run_qc(p, args.test_params, args.expect_alpha, args.render_check)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("passed") else 1


def _csv(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def cmd_register(args) -> int:
    aid = re.sub(r"[^a-z0-9_]+", "_", args.id.strip().lower()).strip("_")
    if not aid or aid in RESERVED_KEYS:
        print(f"Error: invalid animation id '{args.id}'", file=sys.stderr)
        return 2
    src_html = Path(args.html).resolve()
    if not src_html.exists():
        print(f"Error: template file not found: {src_html}", file=sys.stderr)
        return 2

    reg = load_registry()
    if aid in reg and not args.overwrite:
        print(f"Error: animation '{aid}' already exists (use 'update' or pass --overwrite to replace).", file=sys.stderr)
        return 3

    expect_alpha = args.layer.startswith("overlay") or args.expect_alpha
    qc = run_qc(src_html, args.test_params, expect_alpha=expect_alpha, render_check=args.render_check)
    if not qc.get("passed"):
        # Keep unsuccessful recreations in draft state — NEVER activate a broken animation
        DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        draft_file = DRAFTS_DIR / f"{aid}.html"
        shutil.copyfile(src_html, draft_file)
        print(json.dumps({"status": "draft_saved", "id": aid, "draft_path": str(draft_file),
                          "qc": qc, "message": "QC failed; saved to drafts/ and NOT registered as active."}, indent=2))
        return 1

    # QC passed -> copy into permanent assets/animations/ and register in config/animations.json
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    tpl_name = f"{aid}.html"
    dst_html = ANIM_DIR / tpl_name
    if src_html != dst_html.resolve():
        shutil.copyfile(src_html, dst_html)

    meta = json.loads(Path(args.meta_file).read_text(encoding="utf-8")) if args.meta_file else {}
    dur = float(args.duration) if args.duration is not None else float(meta.get("duration") or qc.get("checks", {}).get("interface", {}).get("dur", 3.0))
    defaults = meta.get("defaults") or (json.loads(args.defaults) if args.defaults else {})
    limits = meta.get("limits") or (json.loads(args.limits) if args.limits else {})
    params = meta.get("parameters") or _csv(args.params) or ["texto", "color", "fondo", "fuente", "archivo_fuente"]
    required = meta.get("required") if "required" in meta else _csv(args.required)
    entry = {
        "id": aid,
        "name": args.name or meta.get("name") or aid.replace("_", " ").title(),
        "template": tpl_name,
        "duration": round(dur, 3),
        "category": args.category or meta.get("category") or "motion_graphic",
        "layer": args.layer or meta.get("layer") or "overlay_center",
        "background_default": "transparente" if (args.layer or meta.get("layer", "")).startswith("overlay") else "blanco",
        "aspect_ratios": meta.get("aspect_ratios") or _csv(args.aspect_ratios) or ["9:16"],
        "keywords": meta.get("keywords") or _csv(args.keywords),
        "semantic_triggers": meta.get("semantic_triggers") or _csv(args.triggers),
        "contexts": meta.get("contexts") or _csv(args.contexts),
        "parameters": params,
        "required": required,
        "defaults": defaults,
        "limits": limits,
        "limitations": args.limitations or meta.get("limitations") or "",
        "enabled": True,
        "draft": False,
        "priority": float(args.priority),
        "source": "learned-reference",
        "reference": args.reference or meta.get("reference") or "",
        "registered_at": datetime.now().isoformat(timespec="seconds"),
    }
    reg[aid] = entry
    save_registry(reg)
    print(json.dumps({"status": "ok", "id": aid, "template": str(dst_html), "registry": str(REG_PATH), "qc": qc}, indent=2))
    return 0


def cmd_toggle(args, enabled: bool) -> int:
    reg = load_registry()
    if args.id not in anim_entries(reg):
        print(f"Error: animation '{args.id}' not found.", file=sys.stderr)
        return 2
    reg[args.id]["enabled"] = enabled
    save_registry(reg)
    print(json.dumps({"status": "ok", "id": args.id, "enabled": enabled}))
    return 0


def cmd_priority(args) -> int:
    reg = load_registry()
    if args.id not in anim_entries(reg):
        print(f"Error: animation '{args.id}' not found.", file=sys.stderr)
        return 2
    val = max(0.1, min(3.0, float(args.priority)))
    reg[args.id]["priority"] = round(val, 2)
    save_registry(reg)
    print(json.dumps({"status": "ok", "id": args.id, "priority": reg[args.id]["priority"]}))
    return 0


def cmd_update(args) -> int:
    reg = load_registry()
    if args.id not in anim_entries(reg):
        print(f"Error: animation '{args.id}' not found.", file=sys.stderr)
        return 2
    spec = reg[args.id]
    if args.html:
        new_html = Path(args.html).resolve()
        if not new_html.exists():
            print(f"Error: new HTML not found: {new_html}", file=sys.stderr)
            return 2
        qc = run_qc(new_html, args.test_params, expect_alpha=spec.get("layer", "").startswith("overlay"), render_check=args.render_check)
        if not qc.get("passed"):
            print(json.dumps({"status": "rejected", "id": args.id, "qc": qc, "message": "New version failed QC; previous version kept."}, indent=2))
            return 1
        cur_html = ANIM_DIR / spec["template"]
        if cur_html.exists():
            ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copyfile(cur_html, ARCHIVE_DIR / f"{args.id}_{stamp}.html")
        shutil.copyfile(new_html, cur_html)
        dur = qc.get("checks", {}).get("interface", {}).get("dur")
        if dur:
            spec["duration"] = round(float(dur), 3)
    if args.meta_json:
        updates = json.loads(args.meta_json)
        for k, v in updates.items():
            if k not in ("id", "template"):
                spec[k] = v
    spec["updated_at"] = datetime.now().isoformat(timespec="seconds")
    save_registry(reg)
    print(json.dumps({"status": "ok", "id": args.id, "updated": True}))
    return 0


def cmd_delete(args) -> int:
    if not args.confirm:
        print("Error: deletion requires --confirm (use 'disable' to remove from automatic selection without deleting files).", file=sys.stderr)
        return 2
    reg = load_registry()
    if args.id not in anim_entries(reg):
        print(f"Error: animation '{args.id}' not found.", file=sys.stderr)
        return 2
    if args.id in BUILTIN_IDS and not args.force:
        print(f"Error: '{args.id}' is a built-in Banco Sam Villaz animation. Use 'disable' instead (or --force).", file=sys.stderr)
        return 3
    tpl = ANIM_DIR / reg[args.id]["template"]
    if tpl.exists():
        ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tpl), str(ARCHIVE_DIR / f"{args.id}_deleted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"))
    del reg[args.id]
    save_registry(reg)
    print(json.dumps({"status": "ok", "id": args.id, "deleted": True}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Manage EditBro permanent animation library")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list")
    p_list.add_argument("--json", action="store_true")

    p_val = sub.add_parser("validate")
    p_val.add_argument("html")
    p_val.add_argument("--test-params", default="")
    p_val.add_argument("--expect-alpha", action="store_true")
    p_val.add_argument("--render-check", action="store_true")

    p_reg = sub.add_parser("register")
    p_reg.add_argument("--id", required=True)
    p_reg.add_argument("--html", required=True)
    p_reg.add_argument("--name", default="")
    p_reg.add_argument("--category", default="typography")
    p_reg.add_argument("--duration", type=float)
    p_reg.add_argument("--layer", default="overlay_center", choices=["fullscreen_card", "overlay_top", "overlay_center", "overlay_bottom"])
    p_reg.add_argument("--params", default="texto,color,fondo,fuente,archivo_fuente")
    p_reg.add_argument("--required", default="texto")
    p_reg.add_argument("--keywords", default="")
    p_reg.add_argument("--triggers", default="")
    p_reg.add_argument("--contexts", default="")
    p_reg.add_argument("--aspect-ratios", default="9:16")
    p_reg.add_argument("--defaults", default="{}")
    p_reg.add_argument("--limits", default="{}")
    p_reg.add_argument("--limitations", default="")
    p_reg.add_argument("--reference", default="")
    p_reg.add_argument("--priority", type=float, default=1.0)
    p_reg.add_argument("--test-params", default="")
    p_reg.add_argument("--expect-alpha", action="store_true")
    p_reg.add_argument("--render-check", action="store_true")
    p_reg.add_argument("--overwrite", action="store_true")
    p_reg.add_argument("--meta-file", help="JSON file with defaults/limits/keywords/triggers/contexts")

    for name in ("enable", "disable"):
        p_t = sub.add_parser(name)
        p_t.add_argument("id")

    p_pr = sub.add_parser("set-priority")
    p_pr.add_argument("id")
    p_pr.add_argument("priority", type=float)

    p_up = sub.add_parser("update")
    p_up.add_argument("id")
    p_up.add_argument("--html")
    p_up.add_argument("--meta-json")
    p_up.add_argument("--test-params", default="")
    p_up.add_argument("--render-check", action="store_true")

    p_del = sub.add_parser("delete")
    p_del.add_argument("id")
    p_del.add_argument("--confirm", action="store_true")
    p_del.add_argument("--force", action="store_true")

    args = ap.parse_args()
    if args.cmd == "list":
        return cmd_list(args)
    if args.cmd == "validate":
        return cmd_validate(args)
    if args.cmd == "register":
        return cmd_register(args)
    if args.cmd == "enable":
        return cmd_toggle(args, True)
    if args.cmd == "disable":
        return cmd_toggle(args, False)
    if args.cmd == "set-priority":
        return cmd_priority(args)
    if args.cmd == "update":
        return cmd_update(args)
    if args.cmd == "delete":
        return cmd_delete(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
